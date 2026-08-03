"""Limpeza do banco — substitui o endpoint POST /admin/reset-db.

Um endpoint HTTP sem autenticação que apaga todas as tabelas não tem forma
segura de existir. A operação continua disponível, mas como script de linha de
comando, com recusa explícita em produção.

Uso:
    python -m scripts.reset_db
"""
import sys

sys.path.insert(0, ".")

from src.config.settings import load_settings  # noqa: E402
from src.infrastructure.database import Database  # noqa: E402
from src.infrastructure.schema import migrate, seed  # noqa: E402

TABELAS = ("itens_pedido", "pedidos", "produtos", "usuarios")


def reset() -> None:
    settings = load_settings()
    if settings.is_production:
        raise SystemExit("recusando resetar um banco de produção")

    database = Database(settings.database_path)
    with database.connection() as conn:
        for tabela in TABELAS:
            conn.execute(f"DELETE FROM {tabela}")

    migrate(database)
    seed(database)
    print(f"banco {settings.database_path} resetado e populado novamente")


if __name__ == "__main__":
    reset()
