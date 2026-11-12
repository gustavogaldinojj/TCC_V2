from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.auth import get_usuario_admin
from app.models.models import Usuario, ResponsabilidadeEstado
from app.schemas.schemas import (
    UsuarioComResponsabilidadesOut, ResponsabilidadesDefinirIn,
    UsuarioAtivoIn, UsuarioAdminIn,
)

router = APIRouter()


@router.get("/usuarios", response_model=list[UsuarioComResponsabilidadesOut])
def listar_usuarios(
    db: Session = Depends(get_db),
    _admin: Usuario = Depends(get_usuario_admin),
):
    return db.query(Usuario).order_by(Usuario.nome).all()


@router.put(
    "/usuarios/{usuario_id}/responsabilidades",
    response_model=UsuarioComResponsabilidadesOut,
)
def definir_responsabilidades(
    usuario_id: str,
    payload: ResponsabilidadesDefinirIn,
    db: Session = Depends(get_db),
    _admin: Usuario = Depends(get_usuario_admin),
):
    """Substitui por completo a lista de responsabilidades do usuário
    (mais simples e previsível do que um CRUD item-a-item para esta tela)."""
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    db.query(ResponsabilidadeEstado).filter_by(usuario_id=usuario_id).delete()
    for item in payload.responsabilidades:
        db.add(ResponsabilidadeEstado(
            usuario_id=usuario_id,
            estado=item.estado.upper(),
            categoria_ambiental=item.categoria_ambiental,
        ))
    db.commit()
    db.refresh(usuario)
    return usuario


@router.patch("/usuarios/{usuario_id}/ativo", response_model=UsuarioComResponsabilidadesOut)
def definir_ativo(
    usuario_id: str,
    payload: UsuarioAtivoIn,
    db: Session = Depends(get_db),
    _admin: Usuario = Depends(get_usuario_admin),
):
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    usuario.ativo = payload.ativo
    db.commit()
    db.refresh(usuario)
    return usuario


@router.patch("/usuarios/{usuario_id}/admin", response_model=UsuarioComResponsabilidadesOut)
def definir_admin(
    usuario_id: str,
    payload: UsuarioAdminIn,
    db: Session = Depends(get_db),
    admin: Usuario = Depends(get_usuario_admin),
):
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    if usuario.id == admin.id and not payload.is_admin:
        total_admins = db.query(Usuario).filter_by(is_admin=True).count()
        if total_admins <= 1:
            raise HTTPException(
                status_code=400,
                detail="Não é possível remover o último administrador do sistema.",
            )

    usuario.is_admin = payload.is_admin
    db.commit()
    db.refresh(usuario)
    return usuario
