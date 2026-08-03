"""Validação declarativa de payload.

Antes cada handler validava com uma sequência de `if`, e create/update
repetiam as mesmas regras em implementações separadas — que já haviam
divergido: `POST /tasks` validava a prioridade convertendo para int e
`PUT /tasks/<id>` comparava direto, então `{"priority": "abc"}` no PUT lançava
TypeError e virava 500.

Um schema por recurso, reutilizado nos dois verbos via `partial=True`.
"""
import re

from marshmallow import Schema, ValidationError as MarshmallowError, fields, validate

from errors import ValidationError
from models.constants import (
    DATE_FORMAT,
    DEFAULT_COLOR,
    DEFAULT_PRIORITY,
    DEFAULT_ROLE,
    DEFAULT_STATUS,
    EMAIL_PATTERN,
    MAX_PRIORITY,
    MAX_TITLE_LENGTH,
    MIN_PASSWORD_LENGTH,
    MIN_PRIORITY,
    MIN_TITLE_LENGTH,
    VALID_ROLES,
    VALID_STATUSES,
)

_EMAIL_RE = re.compile(EMAIL_PATTERN)


class TaskSchema(Schema):
    title = fields.Str(
        required=True,
        validate=validate.Length(
            min=MIN_TITLE_LENGTH,
            max=MAX_TITLE_LENGTH,
            error="Título deve ter entre 3 e 200 caracteres",
        ),
    )
    description = fields.Str(load_default="", allow_none=True)
    status = fields.Str(
        load_default=DEFAULT_STATUS,
        validate=validate.OneOf(VALID_STATUSES, error="Status inválido"),
    )
    priority = fields.Int(
        load_default=DEFAULT_PRIORITY,
        validate=validate.Range(
            min=MIN_PRIORITY, max=MAX_PRIORITY, error="Prioridade deve ser entre 1 e 5"
        ),
    )
    user_id = fields.Int(load_default=None, allow_none=True)
    category_id = fields.Int(load_default=None, allow_none=True)
    due_date = fields.DateTime(
        format=DATE_FORMAT,
        load_default=None,
        allow_none=True,
        error_messages={"invalid": "Formato de data inválido. Use YYYY-MM-DD"},
    )
    tags = fields.Raw(load_default=None, allow_none=True)


class UserSchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=1, error="Nome é obrigatório"))
    email = fields.Str(
        required=True, validate=validate.Regexp(_EMAIL_RE, error="Email inválido")
    )
    password = fields.Str(
        required=True,
        validate=validate.Length(
            min=MIN_PASSWORD_LENGTH, error="Senha deve ter no mínimo 4 caracteres"
        ),
    )
    role = fields.Str(
        load_default=DEFAULT_ROLE, validate=validate.OneOf(VALID_ROLES, error="Role inválido")
    )
    active = fields.Bool()


class LoginSchema(Schema):
    email = fields.Str(required=True)
    password = fields.Str(required=True)


class CategorySchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=1, error="Nome é obrigatório"))
    description = fields.Str(load_default="", allow_none=True)
    color = fields.Str(load_default=DEFAULT_COLOR)


task_schema = TaskSchema()
user_schema = UserSchema()
login_schema = LoginSchema()
category_schema = CategorySchema()


def load(schema: Schema, payload, partial: bool = False) -> dict:
    """Carrega e valida, traduzindo o erro do marshmallow para o erro de domínio."""
    if payload is None or not isinstance(payload, dict):
        raise ValidationError("Dados inválidos")
    if not payload and not partial:
        raise ValidationError("Dados inválidos")

    try:
        dados = schema.load(payload, partial=partial)
    except MarshmallowError as exc:
        raise ValidationError(_primeira_mensagem(exc.messages)) from exc

    if "tags" in dados:
        tags = dados["tags"]
        dados["tags"] = ",".join(tags) if isinstance(tags, list) else tags
    return dados


def _primeira_mensagem(messages) -> str:
    """Devolve a primeira mensagem de erro, preservando o texto do schema."""
    if isinstance(messages, dict):
        for valor in messages.values():
            return _primeira_mensagem(valor)
    if isinstance(messages, list) and messages:
        return _primeira_mensagem(messages[0])
    return str(messages)
