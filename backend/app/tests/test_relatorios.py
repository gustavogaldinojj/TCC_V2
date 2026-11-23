from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.api.v1 import relatorios
from app.bots.base_bot import AnaliseBotResultado
from app.services.relatorio_pdf import gerar_pdf

PERIODO = "2026-10-15T12:00:00+00:00 a 2026-11-14T12:00:00+00:00"


def _resultado(nivel, detalhes):
    return AnaliseBotResultado(
        sucesso=True, resumo=f"Resumo {nivel} — São Paulo", periodo_analisado=PERIODO,
        fonte_dados="x", detalhes=detalhes, limitacoes="Limitação", nivel_risco=nivel,
    )


RESULTADOS = {
    "queimadas": _resultado("alto", {"total_focos": 40, "maior_cluster_espacial": 31,
                                     "estado_mais_afetado": "SP", "variacao_pct_vs_historico": 25.0,
                                     "series_concentracao": [{"serie": list(range(30))}]}),
    "hidrologia": _resultado("atencao", {"total_pontos_monitorados": 2, "pontos_com_alerta": [],
                                         "pontos_com_alerta_previsao": [{"ponto": "Rio"}],
                                         "pontos_indeterminados": 0, "series_vazao": [1, 2, 3]}),
    "desmatamento": _resultado("normal", {"total_alertas": 5, "maior_cluster_espacial": 2,
                                          "estado_mais_afetado": "SP", "variacao_pct_vs_historico": None}),
    "clima": _resultado("critico", {"pontos_avaliados": 1, "eventos": [
        {"descricao": "Chuva de 120 mm previsto para 15/11 em São Paulo; máxima ≥ 35 °C"}]}),
}


def _db_com_uf(existe=True):
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = (
        SimpleNamespace(nome="São Paulo") if existe else None
    )
    return db


@pytest.fixture
def bot():
    with patch.object(relatorios, "BotAnalitico") as cls:
        instancia = cls.return_value
        instancia.analisar_categorias.return_value = RESULTADOS
        instancia.consolidar.return_value = AnaliseBotResultado(
            sucesso=True, resumo="consolidado", periodo_analisado="", fonte_dados="",
            detalhes={k: r.detalhes for k, r in RESULTADOS.items()}, limitacoes="não somados",
        )
        yield instancia


def test_filtro_de_estado_e_periodo_chegam_aos_bots(bot):
    rel = relatorios.montar_relatorio(_db_com_uf(), dias=15, estado="sp")
    assert bot.analisar_categorias.call_args.kwargs == {"regiao": "SP", "janela_dias": 15}
    assert rel["estado_nome"] == "SP — São Paulo"
    assert rel["filtros"]["estado"] == "SP"


def test_sem_estado_e_brasil(bot):
    rel = relatorios.montar_relatorio(MagicMock(), dias=30, estado=None)
    assert rel["estado_nome"] == "Brasil"
    assert bot.analisar_categorias.call_args.kwargs["regiao"] is None


def test_uf_invalida_400(bot):
    with pytest.raises(HTTPException) as exc:
        relatorios.montar_relatorio(_db_com_uf(existe=False), dias=30, estado="XX")
    assert exc.value.status_code == 400


def test_quatro_secoes_com_nivel_destaques_e_periodo_formatado(bot):
    rel = relatorios.montar_relatorio(_db_com_uf(), dias=30, estado="SP")
    assert [s["categoria"] for s in rel["secoes"]] == ["queimadas", "hidrologia", "desmatamento", "clima"]
    queimadas = rel["secoes"][0]
    assert queimadas["nivel_risco"] == "alto"
    assert queimadas["periodo"] == "15/10/2026 a 14/11/2026"
    assert {"rotulo": "Maior concentração (raio 5 km)", "valor": "31 focos"} in queimadas["destaques"]
    assert {"rotulo": "Pontos em alerta na previsão", "valor": "1"} in rel["secoes"][1]["destaques"]


def test_series_dos_graficos_nao_vao_para_o_relatorio(bot):
    rel = relatorios.montar_relatorio(_db_com_uf(), dias=30, estado="SP")
    assert "series_concentracao" not in rel["detalhes"]["queimadas"]
    assert "series_vazao" not in rel["detalhes"]["hidrologia"]


def test_pdf_gerado_com_acentos_e_simbolos(bot):
    rel = relatorios.montar_relatorio(_db_com_uf(), dias=30, estado="SP")
    pdf = gerar_pdf(rel)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_endpoint_pdf_devolve_arquivo_para_download(bot):
    resp = relatorios.baixar_relatorio_pdf(dias=30, estado="sp", db=_db_com_uf())
    assert resp.media_type == "application/pdf"
    disposicao = resp.headers["content-disposition"]
    assert disposicao.startswith('attachment; filename="relatorio-ecosmart-SP-')
    assert resp.body.startswith(b"%PDF")
