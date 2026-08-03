"""Script para popular o banco com dados iniciais."""
from datetime import timedelta

from sqlalchemy import func

from app import create_app
from database import db
from models.category import Category
from models.constants import now_utc
from models.task import Task
from models.user import User

USERS = (
    ('João Silva', 'joao@email.com', '1234', 'admin'),
    ('Maria Santos', 'maria@email.com', 'abcd', 'user'),
    ('Pedro Oliveira', 'pedro@email.com', 'pass', 'manager'),
)

CATEGORIES = (
    ('Backend', 'Tarefas de backend', '#3498db'),
    ('Frontend', 'Tarefas de frontend', '#2ecc71'),
    ('DevOps', 'Tarefas de infraestrutura', '#e74c3c'),
    ('Bug', 'Correção de bugs', '#e67e22'),
)


def _tasks(users, categories):
    agora = now_utc()
    u1, u2, u3 = users
    backend, frontend, devops, bug = categories
    return (
        {'title': 'Implementar autenticação JWT', 'description': 'Adicionar autenticação real com JWT', 'status': 'pending', 'priority': 1, 'user_id': u1.id, 'category_id': backend.id, 'due_date': agora - timedelta(days=3)},
        {'title': 'Criar tela de login', 'description': 'Tela de login responsiva', 'status': 'in_progress', 'priority': 2, 'user_id': u2.id, 'category_id': frontend.id, 'due_date': agora + timedelta(days=5)},
        {'title': 'Configurar CI/CD', 'description': 'Pipeline com GitHub Actions', 'status': 'done', 'priority': 2, 'user_id': u3.id, 'category_id': devops.id, 'tags': 'devops,ci,github'},
        {'title': 'Corrigir bug no filtro de busca', 'description': 'Filtro não funciona com caracteres especiais', 'status': 'pending', 'priority': 1, 'user_id': u1.id, 'category_id': bug.id, 'due_date': agora - timedelta(days=1)},
        {'title': 'Adicionar paginação na API', 'description': 'Endpoints retornam todos os registros', 'status': 'pending', 'priority': 3, 'user_id': u1.id, 'category_id': backend.id, 'due_date': agora + timedelta(days=10)},
        {'title': 'Escrever testes unitários', 'description': 'Cobertura mínima de 80%', 'status': 'pending', 'priority': 2, 'user_id': u2.id, 'category_id': backend.id},
        {'title': 'Documentar API com Swagger', 'description': 'Gerar documentação automática', 'status': 'cancelled', 'priority': 4, 'user_id': u3.id, 'category_id': backend.id},
        {'title': 'Refatorar models', 'description': 'Melhorar organização dos models', 'status': 'in_progress', 'priority': 3, 'user_id': u2.id, 'category_id': backend.id, 'tags': 'refactor,tech-debt'},
        {'title': 'Configurar monitoramento', 'description': 'Prometheus + Grafana', 'status': 'pending', 'priority': 4, 'user_id': u3.id, 'category_id': devops.id, 'due_date': agora + timedelta(days=20)},
        {'title': 'Melhorar validações de input', 'description': 'Usar marshmallow ou pydantic', 'status': 'pending', 'priority': 3, 'user_id': u1.id, 'category_id': backend.id, 'tags': 'improvement,validation'},
    )


def seed_data() -> None:
    app = create_app()
    with app.app_context():
        # API 2.0 do SQLAlchemy — `Model.query` é legado.
        for model in (Task, User, Category):
            db.session.execute(db.delete(model))
        db.session.commit()

        users = []
        for name, email, password, role in USERS:
            user = User()
            user.name = name
            user.email = email
            user.set_password(password)   # scrypt + salt, não mais MD5
            user.role = role
            db.session.add(user)
            users.append(user)

        categories = []
        for name, description, color in CATEGORIES:
            category = Category()
            category.name = name
            category.description = description
            category.color = color
            db.session.add(category)
            categories.append(category)

        db.session.commit()

        for dados in _tasks(users, categories):
            task = Task()
            for campo, valor in dados.items():
                setattr(task, campo, valor)
            db.session.add(task)

        db.session.commit()

        def total(model):
            return db.session.scalar(db.select(func.count()).select_from(model))

        print("Seed concluído com sucesso!")
        print(f"  {total(User)} usuários")
        print(f"  {total(Category)} categorias")
        print(f"  {total(Task)} tasks")


if __name__ == '__main__':
    seed_data()
