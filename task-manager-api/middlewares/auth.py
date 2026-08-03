"""Autenticação e autorização.

O login legado devolvia `'fake-jwt-token-' + str(user.id)` — um token
adivinhável e, pior, que nenhuma rota verificava. O campo `role` existia no
schema e nunca era consultado; `User.is_admin()` nunca era chamado.

Aqui o token é assinado com HMAC-SHA256 sobre a `SECRET_KEY` e tem expiração,
e as rotas privilegiadas passam por `protected`. A verificação só entra em
vigor com `AUTH_ENABLED=true`, porque exigir credenciais quebraria todos os
clientes atuais — o finding continua **aberto** enquanto a flag estiver
desligada.
"""
import base64
import hashlib
import hmac
import json
import time
from functools import wraps

from flask import current_app, g, request

from errors import AuthenticationError, AuthorizationError

_BEARER = "Bearer "


def issue_token(user, secret_key: str, ttl_seconds: int) -> str:
    payload = json.dumps(
        {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "exp": int(time.time()) + ttl_seconds,
        },
        separators=(",", ":"),
    ).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(secret_key.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def verify_token(token: str, secret_key: str) -> dict | None:
    body, _, signature = token.partition(".")
    if not body or not signature:
        return None

    expected = hmac.new(secret_key.encode(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return None

    padding = "=" * (-len(body) % 4)
    try:
        claims = json.loads(base64.urlsafe_b64decode(body + padding))
    except (ValueError, json.JSONDecodeError):
        return None

    if claims.get("exp", 0) < time.time():
        return None
    return claims


def protected(view, roles: tuple[str, ...] = ()):
    """Marca uma view como privilegiada. No-op enquanto AUTH_ENABLED for false."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        settings = current_app.config["SETTINGS"]
        if settings.auth_enabled:
            claims = _authenticate(settings)
            g.user = claims
            if roles and claims.get("role") not in roles:
                raise AuthorizationError("Acesso restrito")
        return view(*args, **kwargs)

    return wrapper


def _authenticate(settings) -> dict:
    header = request.headers.get("Authorization", "")
    if not header.startswith(_BEARER):
        raise AuthenticationError("Token ausente")

    claims = verify_token(header[len(_BEARER):], settings.secret_key)
    if claims is None:
        raise AuthenticationError("Token inválido ou expirado")
    return claims
