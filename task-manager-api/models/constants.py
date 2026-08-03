"""Constantes de domínio.

Estas constantes já existiam em `utils/helpers.py` — e nunca eram importadas.
As listas de status e de roles estavam escritas à mão em dez lugares diferentes
das rotas. Agora vivem aqui, junto dos models que as usam.
"""
from datetime import datetime, timezone

VALID_STATUSES: tuple[str, ...] = ("pending", "in_progress", "done", "cancelled")
TERMINAL_STATUSES: frozenset[str] = frozenset({"done", "cancelled"})
VALID_ROLES: tuple[str, ...] = ("user", "admin", "manager")

MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 200
MIN_PASSWORD_LENGTH = 4
MIN_PRIORITY = 1
MAX_PRIORITY = 5
DEFAULT_PRIORITY = 3
DEFAULT_STATUS = "pending"
DEFAULT_ROLE = "user"
DEFAULT_COLOR = "#000000"
RECENT_ACTIVITY_DAYS = 7
HIGH_PRIORITY_THRESHOLD = 2

EMAIL_PATTERN = r"^[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+$"
DATE_FORMAT = "%Y-%m-%d"


def now_utc() -> datetime:
    """Instante atual em UTC.

    Substitui `datetime.utcnow()`, deprecado no Python 3.12. As colunas
    `DateTime` do schema são *naive*, e todos os registros já gravados também —
    comparar com um datetime *aware* levantaria `TypeError`. Por isso o valor é
    convertido de volta para naive-UTC: a API deprecada some sem mudar a
    semântica nem o formato das datas nas respostas.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
