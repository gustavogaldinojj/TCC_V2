"""
Repositório responsável por persistir registros coletados, evitando
duplicidade via `INSERT ... ON CONFLICT DO NOTHING`, apoiado nas
UniqueConstraints definidas em cada modelo (seção 12/13).
"""
import logging
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def bulk_upsert_ignore_duplicates(db: Session, model, registros: list[dict]) -> tuple[int, int]:
    """
    Insere registros em lote, ignorando duplicados conforme a
    UniqueConstraint do modelo.

    Retorna (novos, duplicados).
    """
    if not registros:
        return 0, 0

    stmt = pg_insert(model).values(registros)
    stmt = stmt.on_conflict_do_nothing()
    result = db.execute(stmt)
    db.commit()

    novos = result.rowcount if result.rowcount is not None else 0
    duplicados = len(registros) - novos
    return novos, duplicados
