"""
Bot especializado em eventos meteorológicos extremos (Open-Meteo Forecast API):
chuva intensa, rajadas de vento, onda de calor e declínio de temperatura —
tanto já observados quanto PREVISTOS para os próximos dias.

Limiares inspirados nos critérios de severidade dos avisos do INMET
(regras "clima_*" em app/services/regras_risco_seed.py, experimentais).
"""
from __future__ import annotations
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import statistics

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado, classificar_por_limiares_3, pior_nivel, ORDEM_RISCO
from app.models.models import RegistroMeteorologico, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

FUSO = ZoneInfo("America/Sao_Paulo")

# Chuva acumulada no dia (mm) e rajada máxima (km/h): atenção / alto / crítico.
LIMIARES_CHUVA_MM = (30.0, 50.0, 100.0)
LIMIARES_RAJADA_KMH = (40.0, 60.0, 100.0)
# Desvio de temperatura frente à média dos últimos 30 dias observados do ponto.
DESVIO_TEMPERATURA_C = 5.0
# Dias seguidos de calor anômalo: >=2 atenção, >=3 alto, >5 crítico.
DIAS_CALOR_ATENCAO, DIAS_CALOR_ALTO, DIAS_CALOR_CRITICO = 2, 3, 6
# Dias seguidos de frio anômalo: >=1 atenção, >=2 alto.
DIAS_FRIO_ALTO = 2
MIN_DIAS_LINHA_BASE = 7
# Quantos dias observados recentes entram na sequência de calor/frio
# (uma onda de calor pode ter começado antes de hoje).
DIAS_OBSERVADOS_SEQUENCIA = 5


def _maior_sequencia(dias: list, condicao) -> tuple[int, date | None]:
    """Maior número de dias consecutivos que satisfazem `condicao` e a data em que começa."""
    maior, inicio_maior = 0, None
    atual, inicio_atual = 0, None
    for r in dias:
        if condicao(r):
            if atual == 0:
                inicio_atual = r.data_referencia.date()
            atual += 1
            if atual > maior:
                maior, inicio_maior = atual, inicio_atual
        else:
            atual = 0
    return maior, inicio_maior


def _fmt(d: date) -> str:
    return d.strftime("%d/%m")


def avaliar_ponto(registros: list, hoje: date, dias_previsao: int = 3) -> list[dict]:
    """Avalia os registros de UM ponto e devolve a lista de eventos anômalos
    encontrados (vazia se nada fora do normal). Função pura, sem banco."""
    registros = sorted(registros, key=lambda r: r.data_referencia)
    observados = [r for r in registros if r.tipo_dado == "observado"]
    limite_previsao = hoje + timedelta(days=dias_previsao)
    previstos = [
        r for r in registros
        if r.tipo_dado == "previsao" and hoje <= r.data_referencia.date() <= limite_previsao
    ]
    janela = observados[-1:] + previstos  # último dia observado + próximos dias
    eventos: list[dict] = []
    if not registros:
        return eventos
    nome, estado = registros[0].nome_ponto, registros[0].estado

    def evento(tipo, r_ou_data, nivel, descricao, previsto):
        eventos.append({
            "tipo": tipo, "ponto": nome, "estado": estado,
            "data": r_ou_data.isoformat(), "nivel_risco": nivel.value,
            "previsto": previsto, "descricao": descricao,
        })

    for r in janela:
        previsto = r.tipo_dado == "previsao"
        quando = "previsto para" if previsto else "registrado em"
        d = r.data_referencia.date()
        if r.precipitacao_mm is not None:
            nivel = classificar_por_limiares_3(r.precipitacao_mm, *LIMIARES_CHUVA_MM)
            if nivel != RiskLevel.NORMAL:
                evento("chuva_intensa", d, nivel,
                       f"Chuva de {r.precipitacao_mm:.0f} mm {quando} {_fmt(d)} em {nome}", previsto)
        if r.rajada_vento_kmh is not None:
            nivel = classificar_por_limiares_3(r.rajada_vento_kmh, *LIMIARES_RAJADA_KMH)
            if nivel != RiskLevel.NORMAL:
                evento("vento_forte", d, nivel,
                       f"Rajadas de {r.rajada_vento_kmh:.0f} km/h {quando} {_fmt(d)} em {nome}", previsto)

    # Calor/frio só com linha de base suficiente — senão não classifica.
    tmax_base = [r.temp_max_c for r in observados if r.temp_max_c is not None]
    tmin_base = [r.temp_min_c for r in observados if r.temp_min_c is not None]
    sequencia = observados[-DIAS_OBSERVADOS_SEQUENCIA:] + previstos

    if len(tmax_base) >= MIN_DIAS_LINHA_BASE:
        media_max = statistics.mean(tmax_base)
        dias, inicio = _maior_sequencia(
            sequencia, lambda r: r.temp_max_c is not None and r.temp_max_c >= media_max + DESVIO_TEMPERATURA_C
        )
        if dias >= DIAS_CALOR_ATENCAO:
            nivel = (
                RiskLevel.CRITICO if dias >= DIAS_CALOR_CRITICO
                else RiskLevel.ALTO if dias >= DIAS_CALOR_ALTO
                else RiskLevel.ATENCAO
            )
            evento("onda_calor", inicio, nivel,
                   f"Onda de calor em {nome}: {dias} dias seguidos com máxima ≥ "
                   f"{media_max + DESVIO_TEMPERATURA_C:.0f} °C (média recente {media_max:.0f} °C) a partir de {_fmt(inicio)}",
                   inicio >= hoje)

    if len(tmin_base) >= MIN_DIAS_LINHA_BASE:
        media_min = statistics.mean(tmin_base)
        dias, inicio = _maior_sequencia(
            sequencia, lambda r: r.temp_min_c is not None and r.temp_min_c <= media_min - DESVIO_TEMPERATURA_C
        )
        if dias >= 1:
            nivel = RiskLevel.ALTO if dias >= DIAS_FRIO_ALTO else RiskLevel.ATENCAO
            evento("declinio_temperatura", inicio, nivel,
                   f"Declínio de temperatura em {nome}: {dias} dia(s) com mínima ≤ "
                   f"{media_min - DESVIO_TEMPERATURA_C:.0f} °C (média recente {media_min:.0f} °C) a partir de {_fmt(inicio)}",
                   inicio >= hoje)

    return eventos


class BotClima(BaseBot):
    nome_bot = "bot_clima"

    def analisar(
        self, db: Session, regiao: str | None = None, dias_previsao: int = 3, janela_dias: int = 30,
    ) -> AnaliseBotResultado:
        hoje = datetime.now(FUSO).date()
        inicio = datetime.combine(hoje - timedelta(days=janela_dias), datetime.min.time(), tzinfo=timezone.utc)
        fim = datetime.combine(hoje + timedelta(days=dias_previsao), datetime.min.time(), tzinfo=timezone.utc)

        query = db.query(RegistroMeteorologico).filter(
            RegistroMeteorologico.data_referencia >= inicio,
            RegistroMeteorologico.data_referencia <= fim,
        )
        # UF: filtra pela coluna `estado` (exata — cada ponto é uma capital);
        # macrorregião: pelo bbox, como os demais bots.
        if regiao and len(regiao) == 2:
            query = query.filter(RegistroMeteorologico.estado == regiao.upper())
        else:
            query = filtrar_por_regiao(query, RegistroMeteorologico, regiao)
        registros = query.all()

        return self.analisar_registros(registros, hoje, dias_previsao, inicio, fim)

    def analisar_registros(
        self, registros: list, hoje: date, dias_previsao: int, inicio: datetime, fim: datetime,
    ) -> AnaliseBotResultado:
        periodo = f"{inicio.isoformat()} a {fim.isoformat()}"
        limitacoes = (
            "Valores de modelo meteorológico em um único ponto por estado (capital), "
            "não cobrem todo o território. A linha de base de temperatura é a média "
            "dos últimos 30 dias observados, não a normal climatológica oficial. "
            "Limiares inspirados nos avisos do INMET, sem validação por especialista."
        )

        if not registros:
            return AnaliseBotResultado(
                sucesso=True,
                resumo="Nenhum dado meteorológico disponível para o período.",
                periodo_analisado=periodo,
                fonte_dados="open_meteo_clima",
                detalhes={"eventos": [], "pontos_avaliados": 0},
                limitacoes=limitacoes,
                nivel_risco=RiskLevel.INDETERMINADO.value,
            )

        por_ponto: dict[str, list] = {}
        for r in registros:
            por_ponto.setdefault(r.nome_ponto or "desconhecido", []).append(r)

        eventos = []
        for regs in por_ponto.values():
            eventos.extend(avaliar_ponto(regs, hoje, dias_previsao))
        eventos.sort(key=lambda e: ORDEM_RISCO[RiskLevel(e["nivel_risco"])], reverse=True)

        nivel_risco = pior_nivel(e["nivel_risco"] for e in eventos)

        if eventos:
            principais = "; ".join(
                f"{e['descricao']} ({e['nivel_risco'].upper()})" for e in eventos[:5]
            )
            extra = f" e mais {len(eventos) - 5} evento(s)" if len(eventos) > 5 else ""
            resumo = f"{len(eventos)} evento(s) meteorológico(s) fora do normal: {principais}{extra}."
        else:
            resumo = (
                f"Nenhum evento meteorológico fora do normal observado ou previsto "
                f"para os próximos {dias_previsao} dias."
            )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=periodo,
            fonte_dados="open_meteo_clima",
            detalhes={"eventos": eventos, "pontos_avaliados": len(por_ponto)},
            limitacoes=limitacoes,
            nivel_risco=nivel_risco.value,
        )
