from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import hash_senha, verificar_senha, criar_token_jwt, decodificar_token_jwt
from app.models.models import Usuario
from app.schemas.schemas import UsuarioRegistrarIn, UsuarioLoginIn, TokenOut, UsuarioOut

router = APIRouter()


def get_usuario_atual(
    authorization: str = Header(...),
    db: Session = Depends(get_db),
) -> Usuario:
    """Decodifica o token `Authorization: Bearer <token>` e retorna o
    usuário correspondente. Não concede nenhum privilégio por si só —
    rotas administrativas checam `is_admin` separadamente."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token de autenticação ausente ou inválido.")
    token = authorization.removeprefix("Bearer ").strip()
    usuario_id = decodificar_token_jwt(token)
    if usuario_id is None:
        raise HTTPException(status_code=401, detail="Token inválido ou expirado.")
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or not usuario.ativo:
        raise HTTPException(status_code=401, detail="Usuário não encontrado ou inativo.")
    return usuario


def get_usuario_opcional(
    authorization: str | None = Header(None),
    db: Session = Depends(get_db),
) -> Usuario | None:
    """Para rotas públicas que mostram mais a quem está logado (ex.: chat
    com os dados dos próprios sensores): sem token, ou token inválido ou
    expirado, devolve None em vez de recusar a requisição."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    usuario_id = decodificar_token_jwt(authorization.removeprefix("Bearer ").strip())
    if usuario_id is None:
        return None
    usuario = db.get(Usuario, usuario_id)
    return usuario if usuario is not None and usuario.ativo else None


def get_usuario_admin(usuario: Usuario = Depends(get_usuario_atual)) -> Usuario:
    if not usuario.is_admin:
        raise HTTPException(status_code=403, detail="Essa ação exige uma conta administradora.")
    return usuario


@router.post("/auth/registrar", response_model=TokenOut)
def registrar(payload: UsuarioRegistrarIn, db: Session = Depends(get_db)):
    """Cadastro aberto — qualquer um pode criar conta. O dashboard
    continua acessível sem login; uma conta só importa para quem for
    designado responsável por um estado (ou virar admin)."""
    if db.query(Usuario).filter_by(email=payload.email).first():
        raise HTTPException(status_code=409, detail="Já existe uma conta com esse e-mail.")

    # Mesma regra de `_promover_admin_inicial` (main.py), que só roda na
    # subida do backend: sem isso, quem se cadastra com ADMIN_EMAIL_INICIAL
    # depois do startup só viraria admin no próximo restart.
    admin_inicial = (settings.ADMIN_EMAIL_INICIAL or "").strip().lower()
    usuario = Usuario(
        nome=payload.nome,
        email=payload.email,
        senha_hash=hash_senha(payload.senha),
        is_admin=bool(admin_inicial) and payload.email.strip().lower() == admin_inicial,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return TokenOut(access_token=criar_token_jwt(usuario.id))


@router.post("/auth/login", response_model=TokenOut)
def login(payload: UsuarioLoginIn, db: Session = Depends(get_db)):
    usuario = db.query(Usuario).filter_by(email=payload.email).first()
    if usuario is None or not verificar_senha(payload.senha, usuario.senha_hash):
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")
    if not usuario.ativo:
        raise HTTPException(status_code=403, detail="Esta conta está desativada.")
    return TokenOut(access_token=criar_token_jwt(usuario.id))


@router.get("/auth/me", response_model=UsuarioOut)
def me(usuario: Usuario = Depends(get_usuario_atual)):
    return usuario
