"""
Geração do PDF (A4) do relatório ambiental, com ReportLab — mesmo conteúdo
e mesma ordem da folha mostrada na tela (`montar_relatorio` em
api/v1/relatorios.py), para o arquivo baixado bater com a pré-visualização.
"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.email_service import CORES_NIVEL

FUSO_BR = ZoneInfo("America/Sao_Paulo")
VERDE = colors.HexColor("#15803d")
CINZA_TEXTO = colors.HexColor("#475569")
CINZA_CLARO = colors.HexColor("#e2e8f0")

ROTULOS_NIVEL = {
    "normal": "NORMAL", "atencao": "ATENÇÃO", "moderado": "MODERADO",
    "alto": "ALTO", "critico": "CRÍTICO", "indeterminado": "SEM DADOS SUFICIENTES",
}
CORES_PDF = {**CORES_NIVEL, "normal": "#15803d", "indeterminado": "#64748b"}

# A Helvetica padrão do PDF usa a codificação WinAnsi: símbolos fora dela
# (≥, ≤, −) sairiam como quadrados.
_TROCAS = {"≥": ">=", "≤": "<=", "−": "-", "→": "->", " ": " "}


def _texto(valor) -> str:
    s = str(valor)
    for de, para in _TROCAS.items():
        s = s.replace(de, para)
    return escape(s.encode("cp1252", errors="replace").decode("cp1252"))


def _data_br(iso: str, com_hora: bool = False) -> str:
    d = datetime.fromisoformat(iso).astimezone(FUSO_BR)
    return d.strftime("%d/%m/%Y às %H:%M" if com_hora else "%d/%m/%Y")


def _estilos() -> dict:
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("titulo", parent=base["Title"], fontSize=16, leading=20,
                                 alignment=TA_LEFT, spaceAfter=4),
        "meta": ParagraphStyle("meta", parent=base["Normal"], fontSize=9, textColor=CINZA_TEXTO, leading=12),
        "secao": ParagraphStyle("secao", parent=base["Heading2"], fontSize=12.5, leading=15,
                                spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#0f172a")),
        "corpo": ParagraphStyle("corpo", parent=base["Normal"], fontSize=9.5, leading=13.5),
        "pequeno": ParagraphStyle("pequeno", parent=base["Normal"], fontSize=8, leading=11, textColor=CINZA_TEXTO),
        "nivel": ParagraphStyle("nivel", parent=base["Normal"], fontSize=8, leading=10,
                                textColor=colors.white, fontName="Helvetica-Bold"),
        "aviso": ParagraphStyle("aviso", parent=base["Normal"], fontSize=8.5, leading=12,
                                textColor=colors.HexColor("#92400e")),
    }


class _CanvasNumerado(rl_canvas.Canvas):
    """Canvas em duas passadas: só no final se sabe o total de páginas,
    para escrever "Página X de Y" no rodapé de todas."""

    def __init__(self, *args, rodape: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []
        self._rodape = rodape

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._desenhar_moldura(total)
            super().showPage()
        super().save()

    def _desenhar_moldura(self, total: int):
        largura, altura = A4
        # Faixa verde do topo
        self.setFillColor(VERDE)
        self.rect(0, altura - 12 * mm, largura, 12 * mm, stroke=0, fill=1)
        self.setFillColor(colors.white)
        self.setFont("Helvetica-Bold", 11)
        self.drawString(18 * mm, altura - 8 * mm, "EcoSmart Monitor")
        self.setFont("Helvetica", 8)
        self.drawRightString(largura - 18 * mm, altura - 8 * mm, "Monitoramento ambiental do Brasil")
        # Rodapé
        self.setStrokeColor(CINZA_CLARO)
        self.line(18 * mm, 14 * mm, largura - 18 * mm, 14 * mm)
        self.setFillColor(CINZA_TEXTO)
        self.setFont("Helvetica", 7.5)
        self.drawString(18 * mm, 10 * mm, self._rodape)
        self.drawRightString(largura - 18 * mm, 10 * mm, f"Página {self._pageNumber} de {total}")


def _etiqueta_nivel(nivel: str, estilos: dict) -> Table:
    rotulo = ROTULOS_NIVEL.get(nivel, nivel.upper())
    # Largura do próprio texto (+ respiro), em vez de ocupar a linha inteira.
    largura = stringWidth(_rodape_seguro(rotulo), "Helvetica-Bold", 8) + 14
    t = Table([[Paragraph(_texto(rotulo), estilos["nivel"])]], colWidths=[largura])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(CORES_PDF.get(nivel, "#64748b"))),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    t.hAlign = "LEFT"
    return t


def _tabela_destaques(destaques: list[dict], estilos: dict, largura: float) -> Table:
    linhas = [
        [Paragraph(_texto(d["rotulo"]), estilos["pequeno"]), Paragraph(f"<b>{_texto(d['valor'])}</b>", estilos["corpo"])]
        for d in destaques
    ]
    t = Table(linhas, colWidths=[largura * 0.42, largura * 0.58])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, CINZA_CLARO),
        ("BOX", (0, 0), (-1, -1), 0.5, CINZA_CLARO),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def gerar_pdf(relatorio: dict) -> bytes:
    estilos = _estilos()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        title=relatorio["titulo"], author="EcoSmart Monitor",
    )
    largura = doc.width
    gerado = _data_br(relatorio["gerado_em"], com_hora=True)

    historia = [
        Paragraph(_texto(relatorio["titulo"]), estilos["titulo"]),
        Paragraph(f"<b>Local:</b> {_texto(relatorio['estado_nome'])}", estilos["meta"]),
        Paragraph(
            f"<b>Período:</b> {_data_br(relatorio['periodo_inicio'])} a {_data_br(relatorio['periodo_fim'])}"
            f" &nbsp;·&nbsp; <b>Gerado em:</b> {gerado}",
            estilos["meta"],
        ),
        Spacer(1, 6),
    ]

    for secao in relatorio["secoes"]:
        bloco = [
            Paragraph(_texto(secao["titulo"]), estilos["secao"]),
            _etiqueta_nivel(secao["nivel_risco"], estilos),
            Spacer(1, 4),
            Paragraph(_texto(secao["resumo"]), estilos["corpo"]),
            Spacer(1, 4),
            Paragraph(f"Período analisado: {_texto(secao['periodo'])}", estilos["pequeno"]),
            Spacer(1, 4),
            _tabela_destaques(secao["destaques"], estilos, largura),
        ]
        if secao.get("limitacoes"):
            bloco += [Spacer(1, 3), Paragraph(f"<i>Limitações:</i> {_texto(secao['limitacoes'])}", estilos["pequeno"])]
        historia.append(KeepTogether(bloco))

    historia += [
        Paragraph("Metodologia", estilos["secao"]),
        Paragraph(_texto(relatorio["metodologia"]), estilos["corpo"]),
        Paragraph(_texto(relatorio["limitacoes"]), estilos["pequeno"]),
        Paragraph("Fontes de dados", estilos["secao"]),
        *[Paragraph(f"• {_texto(f)}", estilos["corpo"]) for f in relatorio["fontes"]],
        Spacer(1, 10),
        Paragraph(f"<b>Aviso:</b> {_texto(relatorio['aviso'])}", estilos["aviso"]),
    ]

    rodape = f"{relatorio['estado_nome']} · gerado em {gerado}"
    doc.build(historia, canvasmaker=lambda *a, **k: _CanvasNumerado(*a, rodape=_rodape_seguro(rodape), **k))
    return buffer.getvalue()


def _rodape_seguro(texto: str) -> str:
    for de, para in _TROCAS.items():
        texto = texto.replace(de, para)
    return texto.encode("cp1252", errors="replace").decode("cp1252")
