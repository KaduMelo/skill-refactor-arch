"""Composition root.

A única responsabilidade deste módulo é montar o grafo de objetos:
config → banco → repositórios → serviços → controllers → rotas → middlewares.
Nenhuma rota, nenhuma regra de negócio e nenhum SQL moram aqui.
"""
from flask import Flask
from flask_cors import CORS

from .config.settings import Settings, load_settings
from .controllers.pedido_controller import PedidoController, RelatorioController
from .controllers.produto_controller import ProdutoController
from .controllers.system_controller import SystemController
from .controllers.usuario_controller import UsuarioController
from .infrastructure.database import Database
from .infrastructure.logging import configure_logging
from .infrastructure.schema import migrate, seed
from .middlewares.error_handler import register_error_handlers
from .models.pedido_repository import PedidoRepository
from .models.produto_repository import ProdutoRepository
from .models.usuario_repository import UsuarioRepository
from .services.notification_service import NotificationService
from .services.pedido_service import PedidoService
from .services.produto_service import ProdutoService
from .services.relatorio_service import HealthService, RelatorioService
from .services.usuario_service import UsuarioService
from .views.pedido_routes import build_pedido_blueprint
from .views.produto_routes import build_produto_blueprint
from .views.system_routes import build_system_blueprint
from .views.usuario_routes import build_usuario_blueprint


def create_app(settings: Settings | None = None, database: Database | None = None) -> Flask:
    settings = settings or load_settings()
    logger = configure_logging(settings.log_level)

    app = Flask(__name__)
    app.config["SECRET_KEY"] = settings.secret_key
    app.config["DEBUG"] = settings.debug
    app.config["SETTINGS"] = settings
    CORS(app, origins=list(settings.cors_origins))

    # Infraestrutura — injetável para permitir um banco de testes.
    database = database or Database(settings.database_path)
    migrate(database)
    seed(database)

    # Repositórios
    produto_repository = ProdutoRepository()
    usuario_repository = UsuarioRepository()
    pedido_repository = PedidoRepository()

    # Serviços
    notifications = NotificationService(logger)
    produto_service = ProdutoService(database, produto_repository, settings.default_page_size)
    usuario_service = UsuarioService(database, usuario_repository, settings.default_page_size)
    pedido_service = PedidoService(
        database, pedido_repository, produto_repository, notifications
    )
    relatorio_service = RelatorioService(database, pedido_repository)
    health_service = HealthService(
        database, produto_repository, usuario_repository, pedido_repository
    )

    # Controllers
    produto_controller = ProdutoController(produto_service)
    usuario_controller = UsuarioController(usuario_service)
    pedido_controller = PedidoController(pedido_service)
    relatorio_controller = RelatorioController(relatorio_service)
    system_controller = SystemController(health_service)

    # Rotas
    app.register_blueprint(build_produto_blueprint(produto_controller))
    app.register_blueprint(build_usuario_blueprint(usuario_controller))
    app.register_blueprint(build_pedido_blueprint(pedido_controller, relatorio_controller))
    app.register_blueprint(build_system_blueprint(system_controller))

    # Middlewares — o handler de erro precisa ser registrado por último.
    register_error_handlers(app, logger)

    logger.info("aplicação inicializada", extra={"env": settings.env})
    return app
