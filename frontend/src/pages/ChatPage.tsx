import { useState, useRef, useEffect } from "react";
import { Send, Bot, User, AlertTriangle, RotateCcw } from "lucide-react";
import { enviarMensagemChat } from "../services/api";
import { useAuth } from "../hooks/useAuth";

interface Mensagem {
  autor: "user" | "assistant";
  conteudo: string;
  aviso?: string | null;
  fontes?: Record<string, any>;
}

// ---------------------------------------------------------------------------
// Conversa persistida no sessionStorage: sobrevive à troca de aba do menu
// (que desmonta esta página) e ao F5; some ao fechar a aba do navegador.
// O armazenamento é a fonte da verdade — assim uma resposta que chega
// enquanto o usuário está em outra página não se perde.
// ---------------------------------------------------------------------------
interface EstadoChat {
  mensagens: Mensagem[];
  sessaoId?: string;
  enviando: boolean;
}

const CHAVE_STORAGE = "ecosmart-chat";
const EVENTO_ATUALIZACAO = "ecosmart-chat-atualizado";
const ESTADO_INICIAL: EstadoChat = { mensagens: [], enviando: false };

function lerEstado(): EstadoChat {
  try {
    const bruto = sessionStorage.getItem(CHAVE_STORAGE);
    return bruto ? { ...ESTADO_INICIAL, ...JSON.parse(bruto) } : ESTADO_INICIAL;
  } catch {
    return ESTADO_INICIAL;
  }
}

function atualizarEstado(mudar: (atual: EstadoChat) => EstadoChat) {
  const novo = mudar(lerEstado());
  sessionStorage.setItem(CHAVE_STORAGE, JSON.stringify(novo));
  window.dispatchEvent(new Event(EVENTO_ATUALIZACAO));
}

// Fica em memória do módulo: continua `true` ao trocar de aba do menu (o
// módulo segue carregado), mas volta a `false` num F5. Se o storage diz
// "enviando" e não há requisição viva, ela se perdeu no reload — destrava.
let requisicaoEmAndamento = false;

const SUGESTOES = [
  "Quantos focos de calor foram registrados no Brasil nas últimas 24 horas?",
  "Quais estados apresentaram mais focos de calor?",
  "Quais regiões possuem indicadores hidrológicos que exigem atenção?",
  "Quais áreas apresentaram alertas recentes de perda florestal?",
  "Como está o nível da água do meu sensor?",
];

export default function ChatPage() {
  const { token } = useAuth();
  const [estado, setEstado] = useState<EstadoChat>(() => {
    const salvo = lerEstado();
    if (salvo.enviando && !requisicaoEmAndamento) {
      const destravado = { ...salvo, enviando: false };
      sessionStorage.setItem(CHAVE_STORAGE, JSON.stringify(destravado));
      return destravado;
    }
    return salvo;
  });
  const { mensagens, sessaoId, enviando } = estado;
  const [texto, setTexto] = useState("");
  const fimRef = useRef<HTMLDivElement>(null);

  // Acompanha mudanças no storage (ex.: resposta que chegou depois de o
  // usuário sair e voltar para esta página).
  useEffect(() => {
    const sincronizar = () => setEstado(lerEstado());
    window.addEventListener(EVENTO_ATUALIZACAO, sincronizar);
    return () => window.removeEventListener(EVENTO_ATUALIZACAO, sincronizar);
  }, []);

  useEffect(() => {
    fimRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensagens]);

  async function enviar(mensagem: string) {
    if (!mensagem.trim() || enviando) return;
    atualizarEstado((e) => ({
      ...e, enviando: true, mensagens: [...e.mensagens, { autor: "user", conteudo: mensagem }],
    }));
    setTexto("");
    requisicaoEmAndamento = true;
    try {
      const resposta = await enviarMensagemChat(mensagem, sessaoId, token);
      atualizarEstado((e) => ({
        ...e,
        sessaoId: resposta.sessao_id,
        mensagens: [
          ...e.mensagens,
          {
            autor: "assistant",
            conteudo: resposta.resposta,
            aviso: resposta.aviso,
            fontes: resposta.fontes_utilizadas,
          },
        ],
      }));
    } catch (err: any) {
      atualizarEstado((e) => ({
        ...e,
        mensagens: [...e.mensagens, { autor: "assistant", conteudo: `Erro ao consultar o EcoSmart AI: ${err.message}` }],
      }));
    } finally {
      requisicaoEmAndamento = false;
      atualizarEstado((e) => ({ ...e, enviando: false }));
    }
  }

  function novaConversa() {
    if (enviando) return;
    // Sem sessaoId, o backend abre uma conversa nova (sem o histórico anterior).
    atualizarEstado(() => ESTADO_INICIAL);
  }

  return (
    <div className="flex flex-col h-full px-4 sm:px-8 py-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between gap-2 mb-1">
        <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
          <Bot className="text-forest-600" /> EcoSmart AI
        </h1>
        {mensagens.length > 0 && (
          <button
            onClick={novaConversa}
            disabled={enviando}
            className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 hover:text-forest-600 dark:hover:text-forest-400 disabled:opacity-50 border border-slate-200 dark:border-slate-700 rounded-lg px-3 py-1.5"
          >
            <RotateCcw size={14} /> Nova conversa
          </button>
        )}
      </div>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-4">
        Converse com o assistente ambiental. As respostas usam apenas dados reais coletados no sistema.
      </p>

      {mensagens.length === 0 && (
        <div className="flex flex-wrap gap-2 mb-4">
          {SUGESTOES.map((s) => (
            <button
              key={s}
              onClick={() => enviar(s)}
              className="text-xs bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 rounded-full px-3 py-1.5 hover:bg-forest-50 dark:hover:bg-slate-700 hover:border-forest-300 transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-4 mb-4 pr-1">
        {mensagens.map((m, i) => (
          <div key={i} className={`flex gap-2 ${m.autor === "user" ? "justify-end" : "justify-start"}`}>
            {m.autor === "assistant" && <Bot className="text-forest-600 flex-shrink-0 mt-1" size={20} />}
            <div
              className={`rounded-xl px-4 py-2.5 max-w-[80%] text-sm whitespace-pre-wrap ${
                m.autor === "user"
                  ? "bg-forest-600 text-white"
                  : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200"
              }`}
            >
              {m.conteudo}
              {m.aviso && (
                <div className="mt-2 flex items-start gap-1 text-amber-600 dark:text-amber-400 text-xs">
                  <AlertTriangle size={14} className="flex-shrink-0 mt-0.5" />
                  {m.aviso}
                </div>
              )}
            </div>
            {m.autor === "user" && <User className="text-slate-400 dark:text-slate-500 flex-shrink-0 mt-1" size={20} />}
          </div>
        ))}
        {enviando && <p className="text-xs text-slate-400 dark:text-slate-500 ml-7">EcoSmart AI está processando...</p>}
        <div ref={fimRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          enviar(texto);
        }}
        className="flex gap-2"
      >
        <input
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="Pergunte sobre queimadas, hidrologia ou desmatamento no Brasil..."
          className="flex-1 border border-slate-300 dark:border-slate-600 rounded-lg px-4 py-2.5 text-sm bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-forest-500"
        />
        <button
          type="submit"
          disabled={enviando}
          aria-label="Enviar mensagem"
          className="bg-forest-600 hover:bg-forest-700 disabled:opacity-50 text-white rounded-lg px-4 py-2.5"
        >
          <Send size={18} />
        </button>
      </form>
    </div>
  );
}
