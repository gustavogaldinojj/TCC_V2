from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.schemas import ColetaManualOut
from app.services.coleta_service import executar_coleta, INTEGRATIONS

router = APIRouter()


def verificar_token_admin(x_admin_token: str = Header(...)):
    if x_admin_token != settings.API_ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Token administrativo inválido.")


@router.post("/admin/coletas/{fonte}", response_model=ColetaManualOut)
async def disparar_coleta_manual(
    fonte: str,
    db: Session = Depends(get_db),
    _=Depends(verificar_token_admin),
):
    """
    Dispara uma coleta manual para a fonte informada.
    Protegido por token administrativo (header X-Admin-Token), conforme
    requisito de segurança da seção 15 (proteger endpoints administrativos).
    """
    if fonte not in INTEGRATIONS:
        raise HTTPException(
            status_code=404,
            detail=f"Fonte desconhecida. Opções válidas: {list(INTEGRATIONS.keys())}",
        )

    execucao = await executar_coleta(db, fonte, manual=True)
    return {
        "fonte": fonte,
        "sucesso": execucao.sucesso,
        "registros_coletados": execucao.registros_coletados,
        "registros_novos": execucao.registros_novos,
        "registros_duplicados": execucao.registros_duplicados,
        "erro": execucao.mensagem_erro,
    }
