from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.schemas import ColetaManualOut
from app.services.coleta_service import executar_coleta, INTEGRATIONS
from app.services.retencao_service import (
    compactar_tabelas, enxugar_json_desmatamento, limpar_dados_antigos, remover_fora_do_brasil,
    tamanhos, vacuum_simples,
)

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


@router.post("/admin/manutencao/limpeza")
def limpeza_do_banco(
    compactar: bool = True,
    db: Session = Depends(get_db),
    _=Depends(verificar_token_admin),
):
    """
    Libera espaço no banco (pensado para rodar uma vez no Neon): aplica a
    retenção, remove alertas/focos fora do Brasil gravados antes do contorno
    oficial e, com `compactar=true`, roda VACUUM FULL para devolver o espaço.
    Pode levar alguns minutos e trava as tabelas compactadas enquanto roda.
    """
    antes = tamanhos(db)
    # Ordem importa num banco perto do limite: primeiro apagar, depois liberar
    # o espaço para reuso, só então reescrever linhas (que reaproveitam esse
    # espaço em vez de crescer o arquivo) e, por fim, compactar.
    removidas_retencao = limpar_dados_antigos(db)
    removidas_fora = remover_fora_do_brasil(db)
    vacuum_simples()
    json_enxugado = enxugar_json_desmatamento(db)
    if compactar:
        compactar_tabelas()
    return {
        "antes": antes,
        "depois": tamanhos(db),
        "linhas_removidas_por_retencao": removidas_retencao,
        "linhas_removidas_fora_do_brasil": removidas_fora,
        "linhas_com_json_enxugado": json_enxugado,
        "compactado": compactar,
    }
