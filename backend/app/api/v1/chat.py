import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.auth import get_usuario_opcional
from app.schemas.schemas import ChatRequest, ChatResponse
from app.bots.bot_gerenciador import BotGerenciador
from app.models.models import ConversaChat, MensagemChat, Usuario

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    usuario: Usuario | None = Depends(get_usuario_opcional),
):
    """
    Endpoint do EcoSmart AI. O modelo Gemini NUNCA recebe acesso direto ao
    banco: todo dado vem de consultas fixas feitas pelo bot gerenciador
    (seção 9, regra 9: não permitir SQL arbitrário via IA).

    Login opcional: com ele, perguntas sobre sensores usam os dados
    completos dos sensores da própria conta; sem ele, só o resumo público.
    """
    sessao_id = payload.sessao_id or str(uuid.uuid4())

    conversa = db.query(ConversaChat).filter_by(sessao_id=sessao_id).first()
    if conversa is None:
        conversa = ConversaChat(sessao_id=sessao_id)
        db.add(conversa)
        db.commit()
        db.refresh(conversa)

    # Últimas mensagens já trocadas nesta sessão (antes de inserir a atual),
    # para o bot poder responder perguntas de acompanhamento com memória.
    historico = list(reversed(
        db.query(MensagemChat)
        .filter_by(conversa_id=conversa.id)
        .order_by(MensagemChat.criado_em.desc())
        .limit(10)
        .all()
    ))

    db.add(MensagemChat(conversa_id=conversa.id, autor="user", conteudo=payload.mensagem))
    db.commit()

    resultado = BotGerenciador().responder(db, payload.mensagem, historico=historico, usuario=usuario)

    db.add(MensagemChat(
        conversa_id=conversa.id,
        autor="assistant",
        conteudo=resultado["resposta"],
        fontes_utilizadas=resultado["fontes_utilizadas"],
    ))
    db.commit()

    periodo = None
    if resultado["fontes_utilizadas"]:
        primeiro = next(iter(resultado["fontes_utilizadas"].values()))
        periodo = primeiro.get("periodo")

    return ChatResponse(
        resposta=resultado["resposta"],
        sessao_id=sessao_id,
        fontes_utilizadas=resultado["fontes_utilizadas"],
        periodo_consultado=periodo,
        aviso=resultado.get("aviso"),
    )
