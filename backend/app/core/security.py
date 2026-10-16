"""
Autenticação de usuários (hash de senha + JWT).

Cadastro é aberto — qualquer um pode criar conta. O JWT aqui só prova
"quem é esse usuário", nunca concede privilégio nenhum por si só; rotas
administrativas checam explicitamente `Usuario.is_admin` depois de
decodificar o token (ver `get_usuario_admin` em `app/api/v1/auth.py`).
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext

from app.core.config import settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITMO_JWT = "HS256"


def hash_senha(senha: str) -> str:
    return _pwd_context.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    return _pwd_context.verify(senha, senha_hash)


def criar_token_jwt(usuario_id: str) -> str:
    expira_em = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRA_MINUTOS)
    payload = {"sub": usuario_id, "exp": expira_em}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=ALGORITMO_JWT)


def decodificar_token_jwt(token: str) -> str | None:
    """Retorna o `usuario_id` do token, ou None se inválido/expirado."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITMO_JWT])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None
