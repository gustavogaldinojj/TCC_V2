"""
Retenção de dados: o banco guarda só o que o sistema usa, pelo tempo que
usa. Sem isso, as coletas (sobretudo a GFW, dezenas de milhares de alertas
por coleta) acumulam para sempre e estouram o plano grátis do Neon (0,5 GB),
embora os bots só leiam as últimas semanas.

Tabelas de usuário (contas, sensores e as leituras deles, alertas enviados,
relatórios, regras) NUNCA são tocadas aqui.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine
from app.utils.brazil_boundary import validate_point_in_brazil

logger = logging.getLogger(__name__)

# Apaga em lotes: um DELETE gigante seguraria a tabela e geraria um pico de
# WAL (o Neon conta histórico de escrita no armazenamento).
TAMANHO_LOTE = 20000


def regras_retencao() -> list[tuple[str, str, int]]:
    """(tabela, coluna de data, dias mantidos). Lista fixa: os nomes vão
    direto no SQL, então nunca vêm de entrada do usuário."""
    return [
        # O bot de desmatamento usa 60 dias (30 de janela + 30 de comparação).
        ("alertas_desmatamento", "data_alerta", settings.RETENCAO_DIAS_DESMATAMENTO),
        # Queimadas: gráfico de 30 dias; classificação usa 24h + 14 dias.
        ("focos_calor", "data_hora_deteccao", settings.RETENCAO_DIAS_QUEIMADAS),
        ("registros_hidrologicos", "data_referencia", settings.RETENCAO_DIAS_HIDRO_CLIMA),
        ("registros_meteorologicos", "data_referencia", settings.RETENCAO_DIAS_HIDRO_CLIMA),
        # Logs técnicos de execução.
        ("coleta_execucoes", "iniciado_em", settings.RETENCAO_DIAS_COLETAS),
        ("execucoes_bot", "iniciado_em", settings.RETENCAO_DIAS_COLETAS),
    ]


def _apagar_em_lotes(db: Session, tabela: str, coluna: str, limite: datetime) -> int:
    sql = text(
        f"DELETE FROM {tabela} WHERE id IN "
        f"(SELECT id FROM {tabela} WHERE {coluna} < :limite LIMIT :lote)"
    )
    total = 0
    while True:
        apagadas = db.execute(sql, {"limite": limite, "lote": TAMANHO_LOTE}).rowcount or 0
        db.commit()
        total += apagadas
        if apagadas < TAMANHO_LOTE:
            return total


def limpar_dados_antigos(db: Session) -> dict[str, int]:
    """Apaga, tabela a tabela, o que passou do prazo de retenção.
    Devolve {tabela: linhas apagadas}."""
    agora = datetime.now(timezone.utc)
    resultado = {}
    for tabela, coluna, dias in regras_retencao():
        resultado[tabela] = _apagar_em_lotes(db, tabela, coluna, agora - timedelta(days=dias))
    removidas = {t: n for t, n in resultado.items() if n}
    logger.info("Retenção de dados: %s", removidas or "nada a remover")
    return resultado


def remover_fora_do_brasil(db: Session) -> dict[str, int]:
    """Remove alertas e focos gravados quando a validação era só pelo
    retângulo do Brasil (sem o contorno oficial), que deixava passar pontos
    de países vizinhos. Só roda pela manutenção manual (pesado: lê as
    coordenadas de todas as linhas `bbox_only`)."""
    resultado = {}
    for tabela in ("alertas_desmatamento", "focos_calor"):
        linhas = db.execute(text(
            f"SELECT id, latitude, longitude FROM {tabela} WHERE geo_validation_method = 'bbox_only'"
        )).all()
        fora, validos = [], []
        for i, lat, lon in linhas:
            (validos if validate_point_in_brazil(lat, lon)["is_valid"] else fora).append(i)
        for k in range(0, len(fora), TAMANHO_LOTE):
            db.execute(text(f"DELETE FROM {tabela} WHERE id = ANY(:ids)"), {"ids": fora[k:k + TAMANHO_LOTE]})
            db.commit()
        # Os que ficaram passaram pelo contorno oficial: registra isso.
        for k in range(0, len(validos), TAMANHO_LOTE):
            db.execute(
                text(f"UPDATE {tabela} SET geo_validation_method = 'official_polygon' WHERE id = ANY(:ids)"),
                {"ids": validos[k:k + TAMANHO_LOTE]},
            )
            db.commit()
        resultado[tabela] = len(fora)
    logger.info("Pontos fora do Brasil removidos: %s", resultado)
    return resultado


def enxugar_json_desmatamento(db: Session) -> int:
    """Linhas gravadas antes da mudança guardam a linha bruta inteira da GFW;
    deixa só a confiança (mesmo formato das coletas novas). Em lotes, e só
    depois de apagar o que sobra, para reaproveitar o espaço liberado."""
    sql = text(
        "UPDATE alertas_desmatamento "
        "SET dados_brutos = jsonb_build_object('confianca', dados_brutos->>'gfw_integrated_alerts__confidence') "
        "WHERE id IN (SELECT id FROM alertas_desmatamento "
        "WHERE dados_brutos ? 'gfw_integrated_alerts__confidence' LIMIT :lote)"
    )
    total = 0
    while True:
        alteradas = db.execute(sql, {"lote": TAMANHO_LOTE}).rowcount or 0
        db.commit()
        total += alteradas
        if alteradas < TAMANHO_LOTE:
            return total


def vacuum_simples(tabelas: tuple[str, ...] = ("alertas_desmatamento", "focos_calor")) -> None:
    """VACUUM comum: marca o espaço das linhas apagadas como reutilizável
    (sem travar a tabela nem precisar de espaço extra)."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for tabela in tabelas:
            conn.execute(text(f"VACUUM (ANALYZE) {tabela}"))


def compactar_tabelas(tabelas: tuple[str, ...] = ("alertas_desmatamento", "focos_calor")) -> None:
    """VACUUM FULL: apagar linhas só marca o espaço como reutilizável; é
    isto que devolve o espaço e faz o tamanho do banco (e do Neon) cair.
    Trava a tabela enquanto roda — só pela manutenção manual."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for tabela in tabelas:
            conn.execute(text(f"VACUUM (FULL, ANALYZE) {tabela}"))


def tamanhos(db: Session) -> dict:
    linhas = db.execute(text(
        "SELECT relname, pg_total_relation_size(relid) FROM pg_stat_user_tables "
        "ORDER BY pg_total_relation_size(relid) DESC LIMIT 8"
    )).all()
    total = db.execute(text("SELECT pg_database_size(current_database())")).scalar()
    mb = lambda b: round(b / 1024 / 1024, 1)  # noqa: E731
    return {"banco_mb": mb(total), "tabelas_mb": {nome: mb(b) for nome, b in linhas}}
