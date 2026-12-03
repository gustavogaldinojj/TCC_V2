import { ClipboardEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Gauge, Loader2, Plus, Copy, Check, RefreshCw, Trash2, LogIn, UserPlus } from "lucide-react";
import GraficoRisco from "../components/GraficoRisco";
import { diaHora, seriesDoSensor } from "../components/seriesRisco";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import { useAuth } from "../hooks/useAuth";
import {
  API_URL, AnaliseBotResponse, LeituraSensor, Sensor, SensorInput,
  atualizarSensor, criarSensor, excluirSensor, gerarNovoTokenSensor,
  getEstatisticasDoSensor, getLeiturasDoSensor, getMeusSensores,
} from "../services/api";

const INTERVALO_AO_VIVO_MS = 5000;

// Campos numéricos ficam como TEXTO enquanto o usuário digita: com
// type="number" + Number() a cada tecla, valores intermediários como "-",
// "-23." ou "-23,5" viravam 0 e eram apagados. A conversão acontece ao salvar.
type FormSensor = {
  nome: string;
  latitude: string;
  longitude: string;
  altura_instalacao_cm: string;
  limiar_alerta_cm: string;
};

const FORM_VAZIO: FormSensor = {
  nome: "", latitude: "", longitude: "", altura_instalacao_cm: "", limiar_alerta_cm: "",
};

/** Mantém só o que pode compor um número decimal (aceita vírgula ou ponto). */
function limparNumero(texto: string): string {
  return texto.replace(/[^\d.,-]/g, "");
}

/** "−23,55" / "-23.55" -> -23.55; vazio ou inválido -> null. */
function lerNumero(texto: string): number | null {
  const t = texto.trim().replace(",", ".");
  if (t === "" || t === "-") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}

/** Extrai um par "lat, lon" colado (ex.: do Google Maps: "-23.550520, -46.633308"). */
function lerParCoordenadas(texto: string): [string, string] | null {
  const numeros = texto.match(/-?\d+(?:[.,]\d+)?/g);
  return numeros && numeros.length === 2 ? [numeros[0], numeros[1]] : null;
}

function validarForm(f: FormSensor): { dados?: SensorInput; erro?: string } {
  const latitude = lerNumero(f.latitude);
  const longitude = lerNumero(f.longitude);
  const altura = lerNumero(f.altura_instalacao_cm);
  const limiar = f.limiar_alerta_cm.trim() === "" ? null : lerNumero(f.limiar_alerta_cm);

  if (latitude === null || latitude < -90 || latitude > 90) return { erro: "Latitude inválida (use um valor entre -90 e 90, ex.: -23.5505)." };
  if (longitude === null || longitude < -180 || longitude > 180) return { erro: "Longitude inválida (use um valor entre -180 e 180, ex.: -46.6333)." };
  if (altura === null || altura <= 0) return { erro: "Informe a altura de instalação em cm (maior que zero)." };
  if (f.limiar_alerta_cm.trim() !== "" && (limiar === null || limiar <= 0)) return { erro: "Limiar de alerta inválido." };

  return {
    dados: {
      nome: f.nome.trim(), latitude, longitude, altura_instalacao_cm: altura, limiar_alerta_cm: limiar,
    },
  };
}

const STATUS: Record<Sensor["status"], { rotulo: string; classes: string }> = {
  normal: { rotulo: "Normal", classes: "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-300" },
  alerta: { rotulo: "Alerta", classes: "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300" },
  sem_leituras: { rotulo: "Sem leituras", classes: "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300" },
};

function mensagemErro(e: any): string {
  return e?.response?.data?.detail ?? e?.message ?? "Erro desconhecido";
}

function formDoSensor(s: Sensor): FormSensor {
  return {
    nome: s.nome,
    latitude: String(s.latitude),
    longitude: String(s.longitude),
    altura_instalacao_cm: String(s.altura_instalacao_cm),
    limiar_alerta_cm: s.limiar_alerta_cm === null ? "" : String(s.limiar_alerta_cm),
  };
}

function ConviteLogin() {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-100 dark:border-slate-700 max-w-xl">
      <h2 className="font-medium text-slate-800 dark:text-slate-100 mb-2">Tenha o seu próprio sensor de nível de água</h2>
      <p className="text-sm text-slate-600 dark:text-slate-300 mb-4">
        Com uma conta, você cadastra quantos sensores ESP32 quiser, acompanha o nível da água em tempo real e recebe
        um e-mail quando a água passa do limite que você definir. Os sensores de todos os usuários aparecem no mapa do
        dashboard.
      </p>
      <div className="flex flex-wrap gap-2">
        <Link to="/entrar" className="inline-flex items-center gap-1.5 bg-cyan-600 hover:bg-cyan-700 text-white rounded-lg px-4 py-2 text-sm">
          <LogIn size={16} /> Entrar
        </Link>
        <Link
          to="/registrar"
          className="inline-flex items-center gap-1.5 border border-cyan-600 text-cyan-700 dark:text-cyan-400 rounded-lg px-4 py-2 text-sm"
        >
          <UserPlus size={16} /> Criar conta
        </Link>
      </div>
    </div>
  );
}

export default function SensoresPage() {
  const { token, usuario, carregandoUsuario } = useAuth();

  const [sensores, setSensores] = useState<Sensor[]>([]);
  const [carregandoLista, setCarregandoLista] = useState(false);
  const [selecionadoId, setSelecionadoId] = useState<number | null>(null);
  const [criando, setCriando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const [leituras, setLeituras] = useState<LeituraSensor[]>([]);
  const [analise, setAnalise] = useState<AnaliseBotResponse | null>(null);

  const [form, setForm] = useState<FormSensor>(FORM_VAZIO);
  const [salvando, setSalvando] = useState(false);
  const [erroSalvar, setErroSalvar] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);

  const [aoVivo, setAoVivo] = useState(true);
  const [atualizadoEm, setAtualizadoEm] = useState<Date | null>(null);
  const [falhaAoVivo, setFalhaAoVivo] = useState(false);

  const selecionado = sensores.find((s) => s.id === selecionadoId) ?? null;

  const carregarSensores = useCallback(() => {
    if (!token) return Promise.resolve();
    return getMeusSensores(token)
      .then((lista) => {
        setSensores(lista);
        setSelecionadoId((atual) => (atual !== null && lista.some((s) => s.id === atual) ? atual : lista[0]?.id ?? null));
      })
      .catch((e) => setErro(mensagemErro(e)));
  }, [token]);

  // Leituras + análise do sensor selecionado e a lista (status dos cards):
  // é o que muda a cada envio do ESP32. O formulário não é recarregado, para
  // a atualização automática não apagar o que o usuário está digitando.
  const atualizarAoVivo = useCallback(() => {
    if (!token || selecionadoId === null) return Promise.resolve();
    return Promise.all([
      getLeiturasDoSensor(selecionadoId, token, 200),
      getEstatisticasDoSensor(selecionadoId, token),
      getMeusSensores(token),
    ])
      .then(([l, a, lista]) => {
        setLeituras(l);
        setAnalise(a);
        setSensores(lista);
        setAtualizadoEm(new Date());
        setFalhaAoVivo(false);
      })
      .catch(() => setFalhaAoVivo(true));
  }, [token, selecionadoId]);

  useEffect(() => {
    if (!token) return;
    setCarregandoLista(true);
    carregarSensores().finally(() => setCarregandoLista(false));
  }, [token, carregarSensores]);

  // Ao trocar de sensor: limpa os dados do anterior, preenche o formulário e busca na hora.
  useEffect(() => {
    setLeituras([]);
    setAnalise(null);
    setErroSalvar(null);
    if (selecionadoId === null) return;
    const s = sensores.find((x) => x.id === selecionadoId);
    if (s) setForm(formDoSensor(s));
    atualizarAoVivo();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selecionadoId]);

  // Atualização automática: o ESP32 envia a cada ~10s, então buscar a cada
  // 5s mostra cada leitura em no máximo 5s. Pausa com a aba em segundo
  // plano e busca na hora ao voltar para ela.
  useEffect(() => {
    if (!aoVivo || criando) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") atualizarAoVivo();
    }, INTERVALO_AO_VIVO_MS);
    const aoVoltar = () => {
      if (document.visibilityState === "visible") atualizarAoVivo();
    };
    document.addEventListener("visibilitychange", aoVoltar);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", aoVoltar);
    };
  }, [aoVivo, criando, atualizarAoVivo]);

  function novoSensor() {
    setCriando(true);
    setForm(FORM_VAZIO);
    setErroSalvar(null);
  }

  function selecionar(id: number) {
    setCriando(false);
    setSelecionadoId(id);
  }

  // Colou "lat, lon" (formato do Google Maps) num dos campos: preenche os dois.
  // Um número só segue o fluxo normal da colagem (passa pelo onChange).
  function colarCoordenadas(e: ClipboardEvent<HTMLInputElement>) {
    const par = lerParCoordenadas(e.clipboardData.getData("text"));
    if (!par) return;
    e.preventDefault();
    setForm((f) => ({ ...f, latitude: par[0], longitude: par[1] }));
  }

  async function salvar() {
    if (!token) return;
    const { dados, erro: erroValidacao } = validarForm(form);
    if (!dados) {
      setErroSalvar(erroValidacao ?? "Dados inválidos.");
      return;
    }
    setSalvando(true);
    setErroSalvar(null);
    try {
      if (criando) {
        const novo = await criarSensor(dados, token);
        setCriando(false);
        await carregarSensores();
        setSelecionadoId(novo.id);
      } else if (selecionado) {
        await atualizarSensor(selecionado.id, dados, token);
        await carregarSensores();
      }
    } catch (e) {
      setErroSalvar(mensagemErro(e));
    } finally {
      setSalvando(false);
    }
  }

  async function trocarToken() {
    if (!token || !selecionado) return;
    if (!window.confirm(
      "Gerar um novo token? O ESP32 que usa o token atual vai parar de enviar leituras até você gravar o novo token no firmware.",
    )) return;
    try {
      await gerarNovoTokenSensor(selecionado.id, token);
      await carregarSensores();
    } catch (e) {
      setErroSalvar(mensagemErro(e));
    }
  }

  async function excluir() {
    if (!token || !selecionado) return;
    if (!window.confirm(`Excluir o sensor "${selecionado.nome}" e todas as leituras dele? Isso não pode ser desfeito.`)) return;
    try {
      await excluirSensor(selecionado.id, token);
      setSelecionadoId(null);
      await carregarSensores();
    } catch (e) {
      setErroSalvar(mensagemErro(e));
    }
  }

  function copiarToken() {
    if (!selecionado) return;
    navigator.clipboard?.writeText(selecionado.device_token).then(() => {
      setCopiado(true);
      window.setTimeout(() => setCopiado(false), 2000);
    });
  }

  const inputClass =
    "border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100";
  const cardClass = "bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700";

  const cabecalho = (
    <>
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Gauge className="text-cyan-600" /> Meus sensores
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Sensores ultrassônicos ESP32 de nível de água — cada conta cadastra e acompanha os seus.
      </p>
    </>
  );

  if (!token) {
    return (
      <div className="px-4 sm:px-8 py-6">
        {cabecalho}
        <ConviteLogin />
      </div>
    );
  }

  if (carregandoUsuario || (carregandoLista && sensores.length === 0)) {
    return (
      <div className="px-4 sm:px-8 py-6">
        {cabecalho}
        <p className="text-slate-500 dark:text-slate-400 text-sm flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando seus sensores...
        </p>
      </div>
    );
  }

  const mostrandoFormulario = criando || selecionado !== null;

  return (
    <div className="px-4 sm:px-8 py-6">
      {cabecalho}

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {/* Lista de sensores */}
      <div className="flex flex-wrap gap-3 mb-6">
        {sensores.map((s) => {
          const st = STATUS[s.status];
          const ativo = !criando && s.id === selecionadoId;
          return (
            <button
              key={s.id}
              onClick={() => selecionar(s.id)}
              className={`text-left rounded-xl border p-3 min-w-[200px] bg-white dark:bg-slate-800 shadow-sm ${
                ativo ? "border-cyan-500 ring-2 ring-cyan-500/30" : "border-slate-200 dark:border-slate-700 hover:border-cyan-300"
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <span className="font-medium text-sm text-slate-800 dark:text-slate-100">{s.nome}</span>
                <span className={`text-xs rounded-full px-2 py-0.5 font-medium ${st.classes}`}>{st.rotulo}</span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {s.ultima_leitura
                  ? `${s.ultima_leitura.nivel_agua_cm.toFixed(1)} cm · ${diaHora(s.ultima_leitura.data_leitura)}`
                  : "Aguardando a primeira leitura"}
              </p>
              {usuario?.is_admin && s.dono_nome && (
                <p className="text-xs text-slate-400 dark:text-slate-500 mt-0.5">Dono: {s.dono_nome}</p>
              )}
            </button>
          );
        })}
        <button
          onClick={novoSensor}
          className={`rounded-xl border-2 border-dashed p-3 min-w-[160px] text-sm flex items-center justify-center gap-1.5 ${
            criando
              ? "border-cyan-500 text-cyan-700 dark:text-cyan-400"
              : "border-slate-300 dark:border-slate-600 text-slate-500 dark:text-slate-400 hover:border-cyan-400 hover:text-cyan-700"
          }`}
        >
          <Plus size={16} /> Novo sensor
        </button>
      </div>

      {sensores.length === 0 && !criando && (
        <EmptyState
          title="Você ainda não tem sensores"
          description='Clique em "Novo sensor" para cadastrar o seu primeiro ESP32. Depois é só copiar o token gerado para o firmware.'
        />
      )}

      {/* Sensor selecionado: tempo real, gráfico e análise */}
      {selecionado && !criando && (
        <>
          <div className="flex flex-wrap items-center gap-3 mb-4 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
                !aoVivo
                  ? "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300"
                  : falhaAoVivo
                  ? "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300"
                  : "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-300"
              }`}
            >
              <span className={`inline-block w-2 h-2 rounded-full ${!aoVivo ? "bg-slate-400" : falhaAoVivo ? "bg-red-500" : "bg-green-500 animate-pulse"}`} />
              {!aoVivo ? "Pausado" : falhaAoVivo ? "Sem conexão com o servidor — tentando de novo" : "Ao vivo"}
            </span>
            {atualizadoEm && (
              <span className="text-slate-500 dark:text-slate-400">Atualizado às {atualizadoEm.toLocaleTimeString("pt-BR")}</span>
            )}
            <button onClick={() => setAoVivo((v) => !v)} className="text-cyan-700 dark:text-cyan-400 hover:underline">
              {aoVivo ? "Pausar atualização" : "Retomar atualização"}
            </button>
          </div>

          {selecionado.limiar_alerta_cm == null && (
            <div className="mb-6 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg p-3 text-sm text-amber-800 dark:text-amber-300">
              <strong>Sem limiar de alerta configurado:</strong> nenhum e-mail será enviado, mesmo que a água suba.
              Preencha o "Limiar de alerta (cm)" abaixo.
            </div>
          )}

          {analise && (
            <div className={`${cardClass} mb-6`}>
              <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-2">Análise do sensor</h2>
              <p className="text-sm text-slate-600 dark:text-slate-300 mb-2">{analise.resumo}</p>
              <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">⚠ {analise.limitacoes}</p>
            </div>
          )}

          {leituras.length === 0 ? (
            <div className="mb-6">
              <EmptyState
                title="Nenhuma leitura recebida ainda"
                description="Grave o token do dispositivo (abaixo) no firmware do ESP32 e ligue a placa. As leituras aparecem aqui automaticamente."
              />
            </div>
          ) : (
            <GraficoRisco
              titulo="Risco de transbordamento: nível de água medido pelo sensor"
              descricao={
                selecionado.limiar_alerta_cm != null
                  ? `Nível = altura de instalação − distância medida. Acima de ${selecionado.limiar_alerta_cm} cm = alerta (e-mail imediato para você e para os responsáveis pelo estado). Tracejado = previsão do bot para os próximos 30 min (tendência linear dos últimos 30 min).`
                  : "Nível = altura de instalação − distância medida. Configure um limiar de alerta abaixo para ativar os avisos. Tracejado = previsão do bot para os próximos 30 min."
              }
              series={seriesDoSensor(leituras, selecionado, analise?.detalhes)}
              rotuloFimObservado="agora"
              limiares={
                selecionado.limiar_alerta_cm != null
                  ? [{ valor: selecionado.limiar_alerta_cm, rotulo: `Alerta (${selecionado.limiar_alerta_cm} cm)`, nivel: "alto" }]
                  : []
              }
              formatarValor={(v) => `${v} cm`}
              formatarData={diaHora}
            />
          )}
        </>
      )}

      {mostrandoFormulario && (
        <div className="grid gap-6 lg:grid-cols-2 mb-6">
          {/* Cadastro / edição */}
          <div className={cardClass}>
            <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-3">
              {criando ? "Cadastrar novo sensor" : "Configuração do sensor"}
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
              <div className="sm:col-span-2">
                <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Nome</label>
                <input
                  value={form.nome}
                  onChange={(e) => setForm({ ...form, nome: e.target.value })}
                  className={inputClass}
                  placeholder="Ex: Caixa d'água de casa"
                />
              </div>
              <div>
                <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Latitude</label>
                <input type="text" inputMode="decimal" value={form.latitude} placeholder="Ex: -23.5505"
                  onPaste={colarCoordenadas}
                  onChange={(e) => setForm({ ...form, latitude: limparNumero(e.target.value) })} className={inputClass} />
              </div>
              <div>
                <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Longitude</label>
                <input type="text" inputMode="decimal" value={form.longitude} placeholder="Ex: -46.6333"
                  onPaste={colarCoordenadas}
                  onChange={(e) => setForm({ ...form, longitude: limparNumero(e.target.value) })} className={inputClass} />
              </div>
              <p className="sm:col-span-2 -mt-1 text-xs text-slate-400 dark:text-slate-500">
                Dica: no Google Maps, clique com o botão direito no local e copie as coordenadas. Pode colar o par
                inteiro (ex.: "-23.5505, -46.6333") em qualquer um dos dois campos.
              </p>
              <div>
                <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Altura de instalação (cm)</label>
                <input type="text" inputMode="decimal" value={form.altura_instalacao_cm} placeholder="Ex: 120"
                  onChange={(e) => setForm({ ...form, altura_instalacao_cm: limparNumero(e.target.value) })} className={inputClass} />
                <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">Distância do sensor até o fundo/nível zero.</p>
              </div>
              <div>
                <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Limiar de alerta (cm)</label>
                <input type="text" inputMode="decimal" value={form.limiar_alerta_cm}
                  onChange={(e) => setForm({ ...form, limiar_alerta_cm: limparNumero(e.target.value) })}
                  className={inputClass} placeholder="Ex: 80% da altura" />
                <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">Nível da água que dispara o e-mail.</p>
              </div>
            </div>

            {erroSalvar && <p className="text-red-600 dark:text-red-400 text-sm mb-3">Erro: {erroSalvar}</p>}

            <div className="flex flex-wrap items-center gap-2">
              <button
                onClick={salvar}
                disabled={salvando || !form.nome.trim()}
                className="bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm flex items-center gap-2"
              >
                {salvando && <Loader2 size={16} className="animate-spin" />}
                {criando ? "Cadastrar sensor" : "Salvar alterações"}
              </button>
              {criando && sensores.length > 0 && (
                <button onClick={() => selecionar(sensores[0].id)} className="text-sm text-slate-500 dark:text-slate-400 hover:underline px-2">
                  Cancelar
                </button>
              )}
              {!criando && selecionado && (
                <button onClick={excluir} className="ml-auto text-sm text-red-600 dark:text-red-400 hover:underline flex items-center gap-1">
                  <Trash2 size={14} /> Excluir sensor
                </button>
              )}
            </div>
          </div>

          {/* Conexão do ESP32 */}
          {!criando && selecionado && (
            <div className={cardClass}>
              <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-3">Conectar o ESP32</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mb-1">
                Token do dispositivo (<code>DEVICE_TOKEN</code> no firmware):
              </p>
              <div className="flex items-stretch gap-2 mb-3">
                <code className="flex-1 block bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded px-2 py-1.5 text-xs break-all text-slate-700 dark:text-slate-200">
                  {selecionado.device_token}
                </code>
                <button
                  onClick={copiarToken}
                  className="shrink-0 border border-slate-300 dark:border-slate-600 rounded px-2 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700"
                  title="Copiar token"
                >
                  {copiado ? <Check size={16} className="text-green-600" /> : <Copy size={16} />}
                </button>
              </div>
              <ul className="text-xs text-slate-600 dark:text-slate-300 space-y-1 mb-4 list-disc list-inside">
                <li>
                  Endereço: <code>POST {API_URL}/api/v1/sensores/nivel-agua</code> (no firmware, troque <code>localhost</code>{" "}
                  pelo IP deste computador na rede).
                </li>
                <li>Header <code>X-Device-Token</code> com o token acima.</li>
                <li>Corpo: <code>{'{"distancia_cm": <valor>}'}</code></li>
              </ul>
              <button onClick={trocarToken} className="text-xs text-slate-500 dark:text-slate-400 hover:underline flex items-center gap-1">
                <RefreshCw size={12} /> Gerar novo token (se o atual vazou)
              </button>
            </div>
          )}
        </div>
      )}

      <div className={`${cardClass} !p-2 h-[480px]`}>
        <MapaOcorrencias dias={30} />
      </div>
    </div>
  );
}
