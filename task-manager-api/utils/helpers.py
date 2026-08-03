"""Utilitários genuinamente compartilhados.

O arquivo anterior tinha 116 linhas e **nenhuma função em uso**: `format_date` e
`calculate_percentage` eram importadas em `report_routes.py` e nunca chamadas;
`validate_email`, `sanitize_string`, `generate_id`, `log_action`,
`is_valid_color`, `parse_date` e `process_task_data` não eram nem importadas.

As regras que estavam aqui foram para onde pertencem:
- validação → `routes/schemas.py`
- constantes de domínio → `models/constants.py`
- cálculo de taxa de conclusão → `services/report_service.py`
- log → `logging` configurado no composition root

O que sobrou é o que de fato é usado por mais de uma camada.
"""
from models.constants import DATE_FORMAT, now_utc


def format_date(date_obj) -> str | None:
    """Formatação de data usada nas respostas da API."""
    return str(date_obj) if date_obj else None


__all__ = ["format_date", "now_utc", "DATE_FORMAT"]
