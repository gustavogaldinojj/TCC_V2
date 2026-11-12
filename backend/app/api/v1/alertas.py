from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.auth import get_usuario_atual, get_usuario_admin
from app.models.models import AlertaEnviado, Usuario
from app.schemas.schemas import EmailStatusOut, EmailTesteOut, AlertaEnviadoOut
from app.services.email_service import (
    provedor_ativo, enviar_email, montar_email_alerta,
)

router = APIRouter()


@router.get("/alertas/status-email", response_model=EmailStatusOut)
def status_email(_admin: Usuario = Depends(get_usuario_admin)):
    """Qual provedor de e-mail está ativo — nunca expõe credenciais."""
    provedor = provedor_ativo()
    return {"configurado": provedor is not None, "provedor": provedor}


@router.post("/alertas/teste", response_model=EmailTesteOut)
async def enviar_email_teste(admin: Usuario = Depends(get_usuario_admin)):
    """Envia um alerta de exemplo para o próprio admin logado, para validar
    a configuração de SMTP/Resend sem esperar um evento real."""
    provedor = provedor_ativo()
    if provedor is None:
        raise HTTPException(
            status_code=400,
            detail="Nenhum provedor de e-mail configurado. Defina SMTP_HOST (e credenciais) ou RESEND_API_KEY no .env.",
        )
    assunto, texto, html = montar_email_alerta(
        estado="--",
        categoria="clima",
        nivel_risco="alto",
        resumo="Este é um e-mail de TESTE do EcoSmart Monitor. Se você o recebeu, os alertas por e-mail estão funcionando.",
    )
    enviado = await enviar_email(admin.email, f"[TESTE] {assunto}", texto, html)
    if not enviado:
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao enviar pelo provedor '{provedor}'. Veja os logs do backend para o erro detalhado.",
        )
    return {"enviado": True, "destinatario": admin.email, "provedor": provedor}


@router.get("/alertas/historico", response_model=list[AlertaEnviadoOut])
def historico_alertas(
    limite: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Admin vê todos os alertas enviados; demais usuários, só os próprios."""
    query = db.query(AlertaEnviado, Usuario.email).join(Usuario, AlertaEnviado.usuario_id == Usuario.id)
    if not usuario.is_admin:
        query = query.filter(AlertaEnviado.usuario_id == usuario.id)
    linhas = query.order_by(AlertaEnviado.enviado_em.desc()).limit(limite).all()
    return [
        {
            "id": alerta.id,
            "email_destinatario": email,
            "estado": alerta.estado,
            "categoria_ambiental": alerta.categoria_ambiental,
            "nivel_risco": alerta.nivel_risco.value,
            "resumo": alerta.resumo,
            "enviado_em": alerta.enviado_em,
        }
        for alerta, email in linhas
    ]
