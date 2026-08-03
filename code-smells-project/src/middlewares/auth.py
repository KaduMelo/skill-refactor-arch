"""Autenticação e autorização.

A API legada não tinha nenhuma verificação e o login não emitia token, então
exigir credenciais quebraria todos os clientes existentes. O middleware está
implementado e aplicado nas rotas privilegiadas, mas só entra em vigor com
`AUTH_ENABLED=true` — a migração dos clientes é decisão do time.

Enquanto a flag estiver desligada, o finding de autenticação continua **aberto**
no relatório: a proteção existe, mas não está ativa.
"""
from functools import wraps

from flask import current_app, g, request

from ..errors import AuthenticationError, AuthorizationError

_PREFIXO_BEARER = "Bearer "


def protected(view, roles: tuple[str, ...] = ()):
    """Marca uma view como privilegiada. No-op enquanto AUTH_ENABLED for false."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        settings = current_app.config["SETTINGS"]
        if settings.auth_enabled:
            claims = _autenticar(settings)
            g.usuario = claims
            if roles and claims.get("tipo") not in roles:
                raise AuthorizationError("Acesso restrito")
        return view(*args, **kwargs)

    return wrapper


def _autenticar(settings) -> dict:
    header = request.headers.get("Authorization", "")
    if not header.startswith(_PREFIXO_BEARER):
        raise AuthenticationError("Token ausente")

    token = header[len(_PREFIXO_BEARER):]
    claims = verificar_token(token, settings.secret_key)
    if claims is None:
        raise AuthenticationError("Token inválido")
    return claims


def emitir_token(usuario, secret_key: str) -> str:
    """Token assinado (HMAC) — substitui o `fake-jwt-token-<id>` do código legado."""
    import base64
    import hashlib
    import hmac
    import json

    payload = json.dumps(
        {"id": usuario.id, "email": usuario.email, "tipo": usuario.tipo},
        separators=(",", ":"),
    ).encode()
    corpo = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    assinatura = hmac.new(secret_key.encode(), corpo.encode(), hashlib.sha256).hexdigest()
    return f"{corpo}.{assinatura}"


def verificar_token(token: str, secret_key: str) -> dict | None:
    import base64
    import hashlib
    import hmac
    import json

    corpo, _, assinatura = token.partition(".")
    if not corpo or not assinatura:
        return None

    esperada = hmac.new(secret_key.encode(), corpo.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperada, assinatura):
        return None

    padding = "=" * (-len(corpo) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(corpo + padding))
    except (ValueError, json.JSONDecodeError):
        return None
