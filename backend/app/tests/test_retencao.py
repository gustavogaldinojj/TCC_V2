from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from app.integrations.global_forest_watch import GlobalForestWatchIntegration
from app.services import retencao_service
from app.utils.brazil_boundary import validate_point_in_brazil


def _db_com_rowcounts(*contagens):
    db = MagicMock()
    db.execute.side_effect = [MagicMock(rowcount=c) for c in contagens]
    return db


def test_apaga_em_lotes_ate_acabar():
    db = _db_com_rowcounts(20000, 20000, 5000)
    total = retencao_service._apagar_em_lotes(db, "focos_calor", "data_hora_deteccao", datetime.now(timezone.utc))
    assert total == 45000
    assert db.execute.call_count == 3  # parou no lote incompleto
    assert db.commit.call_count == 3


def test_limite_de_data_respeita_os_dias_configurados(monkeypatch):
    monkeypatch.setattr(retencao_service.settings, "RETENCAO_DIAS_DESMATAMENTO", 65)
    chamadas = {}
    monkeypatch.setattr(
        retencao_service, "_apagar_em_lotes",
        lambda db, tabela, coluna, limite: chamadas.setdefault(tabela, (coluna, limite)) and 0,
    )
    retencao_service.limpar_dados_antigos(MagicMock())

    coluna, limite = chamadas["alertas_desmatamento"]
    assert coluna == "data_alerta"
    esperado = datetime.now(timezone.utc) - timedelta(days=65)
    assert abs((limite - esperado).total_seconds()) < 5


def test_nunca_toca_em_dados_de_usuario():
    tabelas = {t for t, _, _ in retencao_service.regras_retencao()}
    for protegida in ("usuarios", "sensor_config", "leituras_nivel_agua", "alertas_enviados",
                      "relatorios_gerados", "responsabilidades_estado", "regras_risco"):
        assert protegida not in tabelas


def test_retencao_cobre_o_que_os_bots_usam():
    dias = {t: d for t, _, d in retencao_service.regras_retencao()}
    assert dias["alertas_desmatamento"] >= 60  # 30 de janela + 30 de comparação
    assert dias["focos_calor"] >= 30           # gráfico de 30 dias


def test_gfw_grava_so_a_confianca_no_json_bruto():
    linha = {"latitude": "-10.0", "longitude": "-55.0", "gfw_integrated_alerts__date": "2026-11-20",
             "gfw_integrated_alerts__confidence": "high"}
    registros = GlobalForestWatchIntegration()._parse_registros([linha])
    assert registros[0]["dados_brutos"] == {"confianca": "high"}


def test_contorno_oficial_rejeita_vizinhos_e_aceita_litoral():
    assert validate_point_in_brazil(1.89535, -73.50275) == {"is_valid": False, "method": "official_polygon"}  # Colômbia
    assert validate_point_in_brazil(-16.5, -68.15)["is_valid"] is False   # La Paz
    assert validate_point_in_brazil(-23.55, -46.63)["is_valid"] is True   # São Paulo
    assert validate_point_in_brazil(-27.59, -48.55)["is_valid"] is True   # Florianópolis (ilha)
    assert validate_point_in_brazil(-23.78, -45.36)["is_valid"] is True   # Ilhabela (costa)


def test_migracao_0010_nao_reescreve_linhas():
    # Um UPDATE em massa na migração duplicaria a tabela no Neon (perto do limite).
    import pathlib
    codigo = pathlib.Path(__file__).parents[2].joinpath("alembic/versions/0010_reduzir_armazenamento.py").read_text(encoding="utf-8")
    corpo = codigo[codigo.index("def upgrade"):codigo.index("def downgrade")]
    assert "op.execute" not in corpo


def test_enxugar_json_em_lotes():
    db = _db_com_rowcounts(20000, 1234)
    assert retencao_service.enxugar_json_desmatamento(db) == 21234
