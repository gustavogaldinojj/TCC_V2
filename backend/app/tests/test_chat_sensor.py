from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.api.v1 import auth
from app.bots import bot_gerenciador
from app.bots.base_bot import AnaliseBotResultado
from app.bots.bot_gerenciador import BotGerenciador, _identificar_categorias

DONO = SimpleNamespace(id="dono", is_admin=False, nome="Gustavo")


# ---------------- Detecção do assunto ----------------

def test_pergunta_sobre_sensor():
    assert "sensor" in _identificar_categorias("Como está o nível da água do meu sensor?")
    assert "sensor" in _identificar_categorias("A caixa d'água está transbordando?")


def test_nome_do_sensor_do_usuario_tambem_conta():
    assert "sensor" in _identificar_categorias("A Caixa d'agua subiu?", nomes_sensores=["Caixa d'agua"])
    assert "sensor" in _identificar_categorias("como esta o riacho do sitio?", nomes_sensores=["Riacho do Sítio"])


def test_rio_dentro_de_outra_palavra_nao_puxa_hidrologia():
    # Antes: "rio" era buscado como pedaço de palavra ("usuário", "relatório").
    assert "hidrologia" not in _identificar_categorias("gere um relatório do usuário sobre queimadas")
    assert "hidrologia" in _identificar_categorias("o nível dos rios está subindo?")


def test_pergunta_generica_so_inclui_sensor_para_quem_tem():
    assert "sensor" not in _identificar_categorias("como está o meio ambiente?")
    assert "sensor" in _identificar_categorias("como está o meio ambiente?", tem_sensores=True)


# ---------------- Contexto: privado x público ----------------

def _sensor(**kw):
    dados = dict(id=1, usuario_id="dono", usuario=None, nome="Caixa d'agua", latitude=-23.43, longitude=-46.78,
                 altura_instalacao_cm=15.0, limiar_alerta_cm=8.0)
    dados.update(kw)
    return SimpleNamespace(**dados)


LEITURA = SimpleNamespace(sensor_id=1, nivel_agua_cm=9.5, distancia_cm=5.5,
                          data_leitura=datetime(2026, 12, 2, 18, 0, tzinfo=timezone.utc))
ANALISE = AnaliseBotResultado(sucesso=True, resumo="Nível acima do limiar", periodo_analisado="x",
                              fonte_dados="sensor_nivel_agua", detalhes={"tendencia": "subindo", "total_leituras": 42})


def test_dono_recebe_dados_completos_do_proprio_sensor():
    db = MagicMock()
    db.query.return_value.filter.return_value.scalar.return_value = 11.2  # máximo 24h
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None  # sem e-mail
    with patch.object(bot_gerenciador, "ultimas_leituras", return_value={1: LEITURA}), \
         patch.object(bot_gerenciador.BotSensorNivelAgua, "analisar", return_value=ANALISE):
        texto, secao = bot_gerenciador._bloco_sensores(db, DONO, [_sensor()])

    assert "Caixa d'agua" in texto
    assert "9.5 cm" in texto            # nível atual
    assert "8.0 cm" in texto            # limite definido pelo dono
    assert "subindo" in texto           # tendência
    assert "11.2 cm" in texto           # máximo 24h
    assert "15:00" in texto             # horário de Brasília (18:00 UTC)
    assert secao.resumo.startswith("Caixa d'agua: alerta")


def test_visitante_ve_so_resumo_publico():
    db = MagicMock()
    db.query.return_value.order_by.return_value.limit.return_value.all.return_value = [_sensor()]
    with patch.object(bot_gerenciador, "ultimas_leituras", return_value={1: LEITURA}), \
         patch("app.services.sensor_service.resolver_estado_por_coordenada", return_value="SP"):
        texto, _ = bot_gerenciador._bloco_sensores(db, None, [])

    assert "resumo público" in texto
    assert "9.5 cm" in texto                      # último nível é público (igual ao mapa)
    assert "Limite de alerta" not in texto        # detalhe do dono
    assert "Tendência" not in texto
    assert "entrar na conta" in texto


def test_sem_nenhum_sensor_explica_como_cadastrar():
    db = MagicMock()
    db.query.return_value.order_by.return_value.limit.return_value.all.return_value = []
    texto, _ = bot_gerenciador._bloco_sensores(db, None, [])
    assert "nenhum sensor cadastrado" in texto
    assert "Meus sensores" in texto


# ---------------- Cache e login opcional ----------------

def _responder(pergunta, categorias):
    with patch.object(bot_gerenciador, "_sensores_do_usuario", return_value=[]), \
         patch.object(bot_gerenciador, "_identificar_categorias", return_value=categorias), \
         patch.object(bot_gerenciador, "montar_contexto", return_value=("contexto", {}, [])), \
         patch.object(bot_gerenciador, "gerar_resposta_chat", return_value="ok") as gerar:
        BotGerenciador().responder(MagicMock(), pergunta, usuario=DONO)
    return gerar.call_args.kwargs["usar_cache"]


def test_pergunta_de_sensor_nao_usa_cache():
    assert _responder("meu sensor?", ["sensor"]) is False


def test_outras_perguntas_continuam_com_cache():
    assert _responder("queimadas?", ["queimada"]) is True


def test_login_opcional_sem_token_ou_invalido_vira_visitante():
    db = MagicMock()
    assert auth.get_usuario_opcional(authorization=None, db=db) is None
    assert auth.get_usuario_opcional(authorization="Bearer token-invalido", db=db) is None
    assert auth.get_usuario_opcional(authorization="Basic abc", db=db) is None
