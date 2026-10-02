import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

interface PontoSerie {
  data: string;
  total: number;
}

export default function GraficoTendencia({
  titulo,
  dados,
  corLinha = "#16a34a",
}: {
  titulo: string;
  dados: PontoSerie[];
  corLinha?: string;
}) {
  if (!dados || dados.length === 0) return null;

  const dadosFormatados = dados.map((d) => ({
    ...d,
    dataFormatada: new Date(d.data).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }),
  }));

  return (
    <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
      <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-3">{titulo}</h2>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={dadosFormatados}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" className="dark:opacity-20" />
          <XAxis dataKey="dataFormatada" tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
          <Tooltip />
          <Line type="monotone" dataKey="total" stroke={corLinha} strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
