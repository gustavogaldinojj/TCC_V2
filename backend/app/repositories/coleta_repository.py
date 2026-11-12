"""
Repositório responsável por persistir registros coletados, evitando
duplicidade via `INSERT ... ON CONFLICT DO NOTHING`, apoiado nas
UniqueConstraints definidas em cada modelo (seção 12/13).
"""
import logging
from sqlalchemy import func, literal_column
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


def bulk_upsert_update(
    db: Session, model, registros: list[dict], constraint: str, campos_atualizar: list[str],
) -> tuple[int, int]:
    """
    Insere registros em lote e, em conflito com `constraint`, ATUALIZA
    `campos_atualizar` (+ `coletado_em`). Usado para dados de previsão,
    em que o valor de uma mesma data muda a cada nova coleta — com
    `ON CONFLICT DO NOTHING` a previsão ficaria congelada na primeira.

    Retorna (novos, atualizados). `xmax = 0` identifica, no Postgres, as
    linhas recém-inseridas (as atualizadas têm xmax preenchido).
    """
    if not registros:
        return 0, 0

    stmt = pg_insert(model).values(registros)
    set_ = {campo: stmt.excluded[campo] for campo in campos_atualizar}
    set_["coletado_em"] = func.now()
    stmt = stmt.on_conflict_do_update(constraint=constraint, set_=set_).returning(
        literal_column("(xmax = 0)").label("inserido")
    )
    linhas = db.execute(stmt).all()
    db.commit()

    novos = sum(1 for linha in linhas if linha.inserido)
    return novos, len(linhas) - novos
