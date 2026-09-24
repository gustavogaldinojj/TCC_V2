import { useEffect, useState } from "react";
import { Gauge, Loader2 } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import {
  SensorConfig, SensorConfigInput, LeituraSensor,
  getSensorConfig, salvarSensorConfig, getLeiturasSensor, getSensorEstatisticas,
} from "../services/api";

export default function SensoresPage() {
  const [config, setConfig] = useState<SensorConfig | null>(null);
  const [leituras, setLeituras] = useState<LeituraSensor[]>([]);
  const [analise, setAnalise] = useState<any>(null);
  const [erro, setErro] = useState<string | null>(null);

  const [form, setForm] = useState<SensorConfigInput>({
    nome: "", latitude: 0, longitude: 0, altura_instalacao_cm: 0, limiar_alerta_cm: null,
  });
  const [adminToken, setAdminToken] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [novoDeviceToken, setNovoDeviceToken] = useState<string | null>(null);
  const [erroSalvar, setErroSalvar] = useState<string | null>(null);

  function carregar() {
    getSensorConfig()
      .then((c) => {
        setConfig(c);
        if (c) {
          setForm({
            nome: c.nome, latitude: c.latitude, longitude: c.longitude,
            altura_instalacao_cm: c.altura_instalacao_cm, limiar_alerta_cm: c.limiar_alerta_cm,
          });
        }
      })
      .catch((e) => setErro(e.message));
    getLeiturasSensor(200).then(setLeituras).catch((e) => setErro(e.message));
    getSensorEstatisticas().then(setAnalise).catch((e) => setErro(e.message));
  }

  useEffect(() => {
    carregar();
  }, []);

  async function salvar() {
    setSalvando(true);
    setErroSalvar(null);
    try {
      const resultado = await salvarSensorConfig(form, adminToken);
      setNovoDeviceToken(resultado.device_token);
      carregar();
    } catch (e: any) {
      setErroSalvar(e.response?.data?.detail || e.message);
    } finally {
      setSalvando(false);
    }
  }

  const dadosGrafico = [...leituras]
    .reverse()
    .map((l) => ({
      data: new Date(l.data_leitura).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }),
      nivel: l.nivel_agua_cm,
    }));

  const inputClass =
    "border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100";

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Gauge className="text-cyan-600" /> Sensor de Nível de Água
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Fonte: sensor ultrassônico próprio (ESP32) — leituras enviadas via HTTP pelo dispositivo.
      </p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {analise && (
        <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
          <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-2">Análise do sensor</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mb-2">{analise.resumo}</p>
          <p className="text-xs text-slate-400 dark:text-slate-500">Período: {analise.periodo_analisado}</p>
          <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">⚠ {analise.limitacoes}</p>
        </div>
      )}

      {leituras.length === 0 ? (
        <EmptyState
          title="Nenhuma leitura recebida ainda"
          description="Cadastre o sensor abaixo, copie o token do dispositivo para o firmware do ESP32 e aguarde o primeiro envio."
        />
      ) : (
        <>
          <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
            <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-3">Nível de água — últimas leituras (cm)</h2>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={dadosGrafico}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" className="dark:opacity-20" />
                <XAxis dataKey="data" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="nivel" stroke="#0891b2" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 h-[480px] p-2 mb-6">
            <MapaOcorrencias dias={30} />
          </div>
        </>
      )}

      <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 max-w-xl">
        <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-3">Cadastro / configuração do sensor</h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
          <div className="sm:col-span-2">
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Nome</label>
            <input
              value={form.nome}
              onChange={(e) => setForm({ ...form, nome: e.target.value })}
              className={inputClass}
              placeholder="Ex: Riacho perto de casa"
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Latitude</label>
            <input
              type="number"
              step="any"
              value={form.latitude}
              onChange={(e) => setForm({ ...form, latitude: Number(e.target.value) })}
              className={inputClass}
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Longitude</label>
            <input
              type="number"
              step="any"
              value={form.longitude}
              onChange={(e) => setForm({ ...form, longitude: Number(e.target.value) })}
              className={inputClass}
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Altura de instalação (cm)</label>
            <input
              type="number"
              step="any"
              value={form.altura_instalacao_cm}
              onChange={(e) => setForm({ ...form, altura_instalacao_cm: Number(e.target.value) })}
              className={inputClass}
            />
            <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">Distância do sensor até o fundo/nível zero.</p>
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Limiar de alerta (cm)</label>
            <input
              type="number"
              step="any"
              value={form.limiar_alerta_cm ?? ""}
              onChange={(e) => setForm({ ...form, limiar_alerta_cm: e.target.value === "" ? null : Number(e.target.value) })}
              className={inputClass}
              placeholder="Opcional"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Token administrativo (X-Admin-Token)</label>
            <input
              type="password"
              value={adminToken}
              onChange={(e) => setAdminToken(e.target.value)}
              className={inputClass}
              placeholder="Definido em API_ADMIN_TOKEN no .env do backend"
            />
          </div>
        </div>

        {erroSalvar && <p className="text-red-600 dark:text-red-400 text-sm mb-3">Erro: {erroSalvar}</p>}

        <button
          onClick={salvar}
          disabled={salvando}
          className="bg-cyan-600 hover:bg-cyan-700 text-white rounded-lg px-4 py-2 text-sm flex items-center gap-2"
        >
          {salvando && <Loader2 size={16} className="animate-spin" />}
          {config ? "Salvar alterações" : "Cadastrar sensor"}
        </button>

        {novoDeviceToken && (
          <div className="mt-4 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg p-3 text-xs text-amber-800 dark:text-amber-300">
            <p className="font-medium mb-1">Token do dispositivo (copie para o firmware do ESP32 — não será mostrado de novo):</p>
            <code className="block bg-white dark:bg-slate-900 border border-amber-200 dark:border-amber-800 rounded px-2 py-1 break-all">{novoDeviceToken}</code>
            <p className="mt-2">
              Envie leituras via <code>POST /api/v1/sensores/nivel-agua</code>, header{" "}
              <code>X-Device-Token</code>, corpo <code>{'{"distancia_cm": <valor em cm>}'}</code>.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
