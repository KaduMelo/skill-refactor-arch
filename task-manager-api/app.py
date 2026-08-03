"""Composition root.

O `app` era criado no escopo do módulo e `db.create_all()` rodava como efeito
colateral de `import app` — qualquer importação escrevia no disco, e não havia
como instanciar duas configurações no mesmo processo.

Agora `create_app()` é uma factory: monta config → banco → repositórios →
serviços → controllers → rotas → middlewares, e devolve a aplicação pronta.
Nenhuma rota, nenhuma regra de negócio e nenhum ORM moram aqui.
"""
import logging

from flask import Flask
from flask_cors import CORS

from config.settings import Settings, load_settings
from controllers.category_controller import CategoryController
from controllers.report_controller import ReportController, SystemController
from controllers.task_controller import TaskController
from controllers.user_controller import UserController, UserTaskController
from database import db
from middlewares.auth import issue_token
from middlewares.error_handler import register_error_handlers
from models.repositories.category_repository import CategoryRepository
from models.repositories.task_repository import TaskRepository
from models.repositories.user_repository import UserRepository
from routes.report_routes import build_report_blueprint, build_system_blueprint
from routes.task_routes import build_task_blueprint
from routes.user_routes import build_user_blueprint
from services.category_service import CategoryService
from services.report_service import ReportService
from services.task_service import TaskService
from services.user_service import UserService

# Importados para que o SQLAlchemy registre os mapeamentos antes do create_all.
from models import category as _category  # noqa: F401
from models import task as _task  # noqa: F401
from models import user as _user  # noqa: F401


def configure_logging(level: str) -> logging.Logger:
    """Substitui os 17 `print()` do código de aplicação."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    )
    return logging.getLogger("task-manager")


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()
    logger = configure_logging(settings.log_level)

    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = settings.database_uri
    app.config["SECRET_KEY"] = settings.secret_key
    app.config["SETTINGS"] = settings
    CORS(app, origins=list(settings.cors_origins))

    db.init_app(app)

    # Repositórios
    tasks = TaskRepository()
    users = UserRepository()
    categories = CategoryRepository()

    # Serviços
    task_service = TaskService(tasks, users, categories, settings.default_page_size, logger)
    user_service = UserService(
        users,
        tasks,
        settings.default_page_size,
        lambda user: issue_token(user, settings.secret_key, settings.token_ttl_seconds),
        logger,
    )
    category_service = CategoryService(categories, tasks, settings.default_page_size, logger)
    report_service = ReportService(tasks, users, categories, logger)

    # Controllers
    task_controller = TaskController(task_service)
    user_controller = UserController(user_service)
    user_task_controller = UserTaskController(task_service)
    category_controller = CategoryController(category_service)
    report_controller = ReportController(report_service)
    system_controller = SystemController()

    # Rotas
    app.register_blueprint(build_task_blueprint(task_controller))
    app.register_blueprint(build_user_blueprint(user_controller, user_task_controller))
    app.register_blueprint(build_report_blueprint(report_controller, category_controller))
    app.register_blueprint(build_system_blueprint(system_controller))

    # Middlewares — o handler de erro precisa ser registrado por último.
    register_error_handlers(app, logger)

    with app.app_context():
        db.create_all()

    logger.info("aplicação inicializada", extra={"env": settings.env})
    return app
