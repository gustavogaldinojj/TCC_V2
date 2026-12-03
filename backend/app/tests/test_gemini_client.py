"""Testes do cliente Gemini: lista de modelos, troca imediata e cache.
Usa mocks — não chama a API nem gasta cota."""
from unittest import mock

import pytest
from google.api_core.exceptions import (
    DeadlineExceeded, NotFound, ResourceExhausted, ServiceUnavailable,
)

from app.ai import gemini_client as gc
from app.core.config import Settings


@pytest.fixture(autouse=True)
def _config():
    gc._CACHE_RESPOSTAS.clear()
    with mock.patch.object(gc.settings, "GEMINI_API_KEY", "chave-teste"), \
         mock.patch.object(gc.settings, "GEMINI_MODEL", "m1"), \
         mock.patch.object(gc.settings, "GEMINI_MODEL_FALLBACK", "m2, m3"):
        yield
    gc._CACHE_RESPOSTAS.clear()


def _falso(respostas: dict):
    """`respostas[modelo]` = texto ou exceção a lançar. Registra as chamadas."""
    chamadas = []

    def gerar(genai, model_name, prompt, timeout):
        chamadas.append(model_name)
        r = respostas[model_name]
        if isinstance(r, Exception):
            raise r
        return r
    return gerar, chamadas


def test_lista_de_modelos_da_config():
    s = Settings(DATABASE_URL="x", GEMINI_MODEL="a", GEMINI_MODEL_FALLBACK=" b ,a,, c")
    assert s.modelos_gemini == ["a", "b", "c"]
    assert Settings(DATABASE_URL="x", GEMINI_MODEL="a", GEMINI_MODEL_FALLBACK=None).modelos_gemini == ["a"]


@pytest.mark.parametrize("erro", [
    ResourceExhausted("cota"), ServiceUnavailable("503"), DeadlineExceeded("504"), NotFound("404"),
])
def test_falha_no_primeiro_pula_direto_para_o_proximo(erro):
    gerar, chamadas = _falso({"m1": erro, "m2": "resposta do m2", "m3": "nao usado"})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        assert gc.gerar_resposta_chat("p", "c") == "resposta do m2"
    assert chamadas == ["m1", "m2"]  # sem repetir o m1


def test_todos_falhando_gera_erro_com_motivo():
    gerar, chamadas = _falso({"m1": ResourceExhausted("q"), "m2": ServiceUnavailable("s"), "m3": ResourceExhausted("q")})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        with pytest.raises(gc.GeminiIndisponivelError) as exc:
            gc.gerar_resposta_chat("p", "c")
    assert exc.value.motivo == "cota"
    assert chamadas == ["m1", "m2", "m3"]


def test_mesma_pergunta_usa_cache():
    gerar, chamadas = _falso({"m1": "ok"})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        assert gc.gerar_resposta_chat("Quantos focos?", "ctx") == "ok"
        # Variação só de caixa/espaços/pontuação final conta como a mesma pergunta.
        assert gc.gerar_resposta_chat("  quantos   FOCOS ", "ctx") == "ok"
    assert chamadas == ["m1"]


def test_contexto_que_muda_com_o_relogio_ainda_usa_cache():
    # A janela de 24h anda com o relógio: o contexto muda a cada minuto.
    gerar, chamadas = _falso({"m1": "ok"})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        gc.gerar_resposta_chat("p", "12001 focos")
        gc.gerar_resposta_chat("p", "11998 focos")
    assert chamadas == ["m1"]


def test_historico_ou_pergunta_diferente_nao_usa_cache():
    gerar, chamadas = _falso({"m1": "ok"})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        gc.gerar_resposta_chat("p", "ctx")
        gc.gerar_resposta_chat("p", "ctx", historico_texto="Usuário: e no Pará?")
        gc.gerar_resposta_chat("outra pergunta", "ctx")
    assert chamadas == ["m1", "m1", "m1"]


def test_cache_expira():
    gerar, chamadas = _falso({"m1": "ok"})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        gc.gerar_resposta_chat("p", "ctx")
        with mock.patch.object(gc.time, "monotonic", return_value=gc.time.monotonic() + gc.CACHE_VALIDADE_S + 1):
            gc.gerar_resposta_chat("p", "ctx")
    assert chamadas == ["m1", "m1"]


def test_falha_nao_vai_para_o_cache():
    gerar, _ = _falso({"m1": ServiceUnavailable("s"), "m2": ServiceUnavailable("s"), "m3": ServiceUnavailable("s")})
    with mock.patch.object(gc, "_gerar", side_effect=gerar):
        with pytest.raises(gc.GeminiIndisponivelError):
            gc.gerar_resposta_chat("p", "c")
    assert gc._CACHE_RESPOSTAS == {}
