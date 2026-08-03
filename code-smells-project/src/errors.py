"""Erros de domínio.

Os serviços levantam estes erros; os controllers não capturam nada; o
middleware de erro traduz cada um para o status HTTP correspondente.
"""


class AppError(Exception):
    status = 500
    default_message = "Erro interno do servidor"

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationError(AppError):
    status = 400
    default_message = "Dados inválidos"


class AuthenticationError(AppError):
    status = 401
    default_message = "Não autenticado"


class AuthorizationError(AppError):
    status = 403
    default_message = "Acesso negado"


class NotFoundError(AppError):
    status = 404
    default_message = "Recurso não encontrado"


class ConflictError(AppError):
    status = 409
    default_message = "Conflito de estado"


class BusinessRuleError(AppError):
    """Regra de negócio violada.

    Mantém 400 (e não 422) porque os endpoints legados de pedido já respondiam
    400 para estoque insuficiente e produto inexistente — o contrato existente
    é a restrição.
    """

    status = 400
    default_message = "Operação não permitida pelas regras de negócio"
