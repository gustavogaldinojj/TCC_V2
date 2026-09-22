from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import DataSource
from app.schemas.schemas import FonteStatusOut

router = APIRouter()


@router.get("/fontes/status", response_model=list[FonteStatusOut])
def status_fontes(db: Session = Depends(get_db)):
    """
    Retorna o status de cada integração externa: configurada, não
    configurada, ou com erro — sem nunca expor as chaves em si.
    """
    fontes = db.query(DataSource).all()
    return fontes
