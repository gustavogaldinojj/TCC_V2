from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import RelatorioGerado, RegiaoGeografica
from app.schemas.schemas import RelatorioOut
from app.bots.base_bot import AnaliseBotResultado
from app.bots.bot_analitico import BotAnalitico
from app.services.relatorio_pdf import gerar_pdf

router = APIRouter()

TITULOS_SECAO = {
    "queimadas": "Queimadas",
    "hidrologia": "Hidrologia (risco de cheia)",
    "desmatamento": "Desmatamento",
    "clima": "Clima (chuva, vento e temperatura)",
}

# Séries dos gráficos: úteis na tela de cada categoria, mas pesadas e sem
# uso no relatório — ficam fora do JSON devolvido e do que é gravado no banco.
CHAVES_SERIES = {"series_vazao", "series_concentracao", "serie_diaria"}


def _sem_series(detalhes: dict) -> dict:
    return {k: v for k, v in detalhes.items() if k not in CHAVES_SERIES}


def _formatar_periodo(periodo: str) -> str:
    """'2026-10-15T...+00:00 a 2026-11-14T...' -> '15/10/2026 a 14/11/2026'."""
    try:
        inicio, fim = periodo.split(" a ")
        return " a ".join(
            datetime.fromisoformat(p.strip()).strftime("%d/%m/%Y") for p in (inicio, fim)
        )
    except ValueError:
        return periodo


def _pct(v) -> str:
    return f"{v:+.0f}% vs. média anterior" if v is not None else "sem base histórica"


def _destaques(categoria: str, d: dict) -> list[dict]:
    """Números principais de cada categoria, já como texto para a folha/PDF."""
    if categoria == "queimadas":
        return [
            {"rotulo": "Focos de calor (últimas 24h)", "valor": str(d.get("total_focos", 0))},
            {"rotulo": "Maior concentração (raio 5 km)", "valor": f"{d.get('maior_cluster_espacial', 0)} focos"},
            {"rotulo": "Estado com mais focos", "valor": d.get("estado_mais_afetado") or "—"},
            {"rotulo": "Comparação com o histórico", "valor": _pct(d.get("variacao_pct_vs_historico"))},
        ]
    if categoria == "hidrologia":
        return [
            {"rotulo": "Pontos monitorados", "valor": str(d.get("total_pontos_monitorados", 0))},
            {"rotulo": "Pontos em alerta agora", "valor": str(len(d.get("pontos_com_alerta") or []))},
            {"rotulo": "Pontos em alerta na previsão", "valor": str(len(d.get("pontos_com_alerta_previsao") or []))},
            {"rotulo": "Pontos sem histórico suficiente", "valor": str(d.get("pontos_indeterminados", 0))},
        ]
    if categoria == "desmatamento":
        return [
            {"rotulo": "Alertas de perda florestal", "valor": str(d.get("total_alertas", 0))},
            {"rotulo": "Maior concentração (raio 1 km)", "valor": f"{d.get('maior_cluster_espacial', 0)} alertas"},
            {"rotulo": "Estado com mais alertas", "valor": d.get("estado_mais_afetado") or "—"},
            {"rotulo": "Comparação com o histórico", "valor": _pct(d.get("variacao_pct_vs_historico"))},
        ]
    eventos = d.get("eventos") or []
    return [
        {"rotulo": "Capitais avaliadas", "valor": str(d.get("pontos_avaliados", 0))},
        {"rotulo": "Eventos fora do normal", "valor": str(len(eventos))},
        {"rotulo": "Evento mais grave", "valor": eventos[0]["descricao"] if eventos else "nenhum"},
    ]


def _secao(categoria: str, r: AnaliseBotResultado) -> dict:
    return {
        "categoria": categoria,
        "titulo": TITULOS_SECAO[categoria],
        "nivel_risco": r.nivel_risco or "indeterminado",
        "resumo": r.resumo,
        "periodo": _formatar_periodo(r.periodo_analisado),
        "destaques": _destaques(categoria, r.detalhes),
        "limitacoes": r.limitacoes,
    }


def montar_relatorio(db: Session, dias: int, estado: Optional[str]) -> dict:
    """Relatório consolidado (seção 11.7), no mesmo formato para a folha da
    tela e para o PDF. Sempre inclui metodologia, fontes, período e
    limitações — nunca apenas os números."""
    uf = estado.strip().upper() if estado and estado.strip() else None
    estado_nome = "Brasil"
    if uf:
        registro_uf = db.query(RegiaoGeografica).filter_by(codigo=uf, tipo="estado").first()
        if registro_uf is None:
            raise HTTPException(status_code=400, detail=f"Estado (UF) desconhecido: {uf}")
        estado_nome = f"{uf} — {registro_uf.nome}"

    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(days=dias)

    bot = BotAnalitico()
    resultados = bot.analisar_categorias(db, regiao=uf, janela_dias=dias)
    consolidado = bot.consolidar(resultados)

    return {
        "titulo": f"Relatório Ambiental EcoSmart Monitor — últimos {dias} dias",
        "estado_nome": estado_nome,
        "gerado_em": agora.isoformat(),
        "periodo_inicio": inicio.isoformat(),
        "periodo_fim": agora.isoformat(),
        "filtros": {"estado": uf, "categoria": None},
        "secoes": [_secao(cat, r) for cat, r in resultados.items()],
        "resumo_consolidado": consolidado.resumo,
        "detalhes": {cat: _sem_series(d) for cat, d in consolidado.detalhes.items()},
        "metodologia": (
            "Classificações de risco seguem regras documentadas em "
            "docs/risk-methodology.md, todas marcadas como experimentais "
            "até validação por especialista de domínio. Cada categoria é "
            "avaliada separadamente: os indicadores não são somados entre si."
        ),
        "fontes": [
            "NASA FIRMS (https://firms.modaps.eosdis.nasa.gov/api/)",
            "Open-Meteo Flood API (https://open-meteo.com/en/docs/flood-api)",
            "Open-Meteo Forecast API (https://open-meteo.com/en/docs)",
            "Global Forest Watch (https://data.globalforestwatch.org/api/search/definition/)",
        ],
        "limitacoes": consolidado.limitacoes,
        "aviso": "Este relatório não substitui alertas oficiais de emergência (Defesa Civil, INMET, ANA).",
    }


@router.get("/relatorios", response_model=RelatorioOut)
def gerar_relatorio(
    dias: int = Query(30, ge=1, le=365),
    estado: Optional[str] = None,
    db: Session = Depends(get_db),
):
    relatorio = montar_relatorio(db, dias, estado)

    db.add(RelatorioGerado(
        titulo=relatorio["titulo"],
        periodo_inicio=datetime.fromisoformat(relatorio["periodo_inicio"]),
        periodo_fim=datetime.fromisoformat(relatorio["periodo_fim"]),
        categoria_ambiental=None,
        estado_filtro=relatorio["filtros"]["estado"],
        conteudo_json=relatorio,
    ))
    db.commit()

    return relatorio


@router.get("/relatorios/pdf")
def baixar_relatorio_pdf(
    dias: int = Query(30, ge=1, le=365),
    estado: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Mesmo conteúdo de GET /relatorios, como arquivo PDF (A4) para download."""
    relatorio = montar_relatorio(db, dias, estado)
    sufixo = relatorio["filtros"]["estado"] or "brasil"
    nome = f"relatorio-ecosmart-{sufixo}-{datetime.now(timezone.utc):%Y-%m-%d}.pdf"
    return Response(
        content=gerar_pdf(relatorio),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )
