"""Erros de domínio.

Os serviços levantam; os controllers não capturam; o middleware traduz para
HTTP. Substitui os 12 blocos `except:` nus que devolviam 'Erro interno' sem
registrar nada.
"""


class AppError(Exception):
    status = 500
    default_message = "Erro interno"

    def __init__(self, message: str | None = None):
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationError(AppError):
    status = 400
    default_message = "Dados inválidos"


class AuthenticationError(AppError):
    status = 401
    default_message = "Credenciais inválidas"


class AuthorizationError(AppError):
    status = 403
    default_message = "Acesso negado"


class NotFoundError(AppError):
    status = 404
    default_message = "Recurso não encontrado"


class ConflictError(AppError):
    status = 409
    default_message = "Conflito de estado"
