from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import RegiaoGeografica
from app.schemas.schemas import RegiaoOut

router = APIRouter()


@router.get("/regioes", response_model=list[RegiaoOut])
def listar_regioes(db: Session = Depends(get_db)):
    """Macrorregiões do Brasil disponíveis para filtro (fonte: regioes_geograficas)."""
    return (
        db.query(RegiaoGeografica)
        .filter_by(tipo="macrorregiao")
        .order_by(RegiaoGeografica.nome)
        .all()
    )


@router.get("/estados", response_model=list[RegiaoOut])
def listar_estados(db: Session = Depends(get_db)):
    """As 27 UFs do Brasil (fonte: regioes_geograficas) — usado no
    formulário de responsabilidades por estado."""
    return (
        db.query(RegiaoGeografica)
        .filter_by(tipo="estado")
        .order_by(RegiaoGeografica.nome)
        .all()
    )
