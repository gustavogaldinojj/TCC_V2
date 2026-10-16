from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import FocoCalor, RegistroHidrologico, AlertaDesmatamento, LeituraNivelAgua, SensorConfig
from app.schemas.schemas import MapaOcorrenciasOut
from app.utils.regioes_brasil import filtrar_por_regiao, ponto_na_regiao

router = APIRouter()


@router.get("/mapa/ocorrencias", response_model=MapaOcorrenciasOut)
def ocorrencias_mapa(
    categorias: str = Query(
        "queimada,hidrologia,desmatamento,sensor_nivel_agua",
        description="Lista separada por vírgula",
    ),
    dias: int = Query(7, ge=1, le=365),
    estado: Optional[str] = None,
    regiao: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Retorna ocorrências georreferenciadas das categorias, já filtradas
    por período/estado/região, no formato leve necessário para o mapa
    Leaflet (evita sobrecarga: o frontend deve aplicar clustering na
    renderização).
    """
    cats = [c.strip() for c in categorias.split(",")]
    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(days=dias)
    resultado = {"queimada": [], "hidrologia": [], "desmatamento": [], "sensor_nivel_agua": []}

    if "queimada" in cats:
        query = db.query(FocoCalor).filter(FocoCalor.data_hora_deteccao >= inicio)
        if estado:
            query = query.filter(FocoCalor.estado == estado.upper())
        query = filtrar_por_regiao(query, FocoCalor, regiao)
        resultado["queimada"] = [
            {
                "id": f.id, "lat": f.latitude, "lon": f.longitude,
                "data": f.data_hora_deteccao.isoformat(), "confianca": f.confianca,
                "fonte": f.fonte_codigo,
            }
            for f in query.limit(5000).all()
        ]

    if "hidrologia" in cats:
        query = db.query(RegistroHidrologico).filter(RegistroHidrologico.data_referencia >= inicio)
        if estado:
            query = query.filter(RegistroHidrologico.estado == estado.upper())
        query = filtrar_por_regiao(query, RegistroHidrologico, regiao)
        resultado["hidrologia"] = [
            {
                "id": r.id, "lat": r.latitude, "lon": r.longitude,
                "data": r.data_referencia.isoformat(), "tipo_dado": r.tipo_dado,
                "vazao_m3s": r.vazao_m3s, "nome": r.nome_ponto_monitoramento,
                "fonte": r.fonte_codigo,
            }
            for r in query.limit(5000).all()
        ]

    if "desmatamento" in cats:
        query = db.query(AlertaDesmatamento).filter(AlertaDesmatamento.data_alerta >= inicio)
        if estado:
            query = query.filter(AlertaDesmatamento.estado == estado.upper())
        query = filtrar_por_regiao(query, AlertaDesmatamento, regiao)
        resultado["desmatamento"] = [
            {
                "id": a.id, "lat": a.latitude, "lon": a.longitude,
                "data": a.data_alerta.isoformat(), "dataset": a.dataset,
                "fonte": a.fonte_codigo,
            }
            for a in query.limit(5000).all()
        ]

    if "sensor_nivel_agua" in cats:
        config = db.query(SensorConfig).first()
        if config and ponto_na_regiao(config.latitude, config.longitude, regiao):
            ultima = (
                db.query(LeituraNivelAgua)
                .filter(LeituraNivelAgua.data_leitura >= inicio)
                .order_by(LeituraNivelAgua.data_leitura.desc())
                .first()
            )
            if ultima:
                status = (
                    "alerta"
                    if config.limiar_alerta_cm and ultima.nivel_agua_cm >= config.limiar_alerta_cm
                    else "normal"
                )
                resultado["sensor_nivel_agua"] = [{
                    "id": config.id, "lat": config.latitude, "lon": config.longitude,
                    "data": ultima.data_leitura.isoformat(), "nivel_agua_cm": ultima.nivel_agua_cm,
                    "nome": config.nome, "status": status, "fonte": "sensor_nivel_agua",
                }]

    return resultado
