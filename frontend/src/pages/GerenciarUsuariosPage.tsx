import { useEffect, useState } from "react";
import { Users, Loader2, Trash2, Plus, ShieldCheck, Shield } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import {
  Regiao,
  UsuarioComResponsabilidades,
  getEstados,
  getUsuarios,
  definirResponsabilidades,
  definirUsuarioAtivo,
  definirUsuarioAdmin,
} from "../services/api";

const CATEGORIAS = [
  { valor: "", label: "Todas as categorias" },
  { valor: "queimada", label: "Queimadas" },
  { valor: "hidrologia", label: "Hidrologia" },
  { valor: "desmatamento", label: "Desmatamento" },
  { valor: "clima", label: "Clima (chuva, vento, temperatura)" },
];

interface LinhaResponsabilidade {
  estado: string;
  categoria_ambiental: string;
}

export default function GerenciarUsuariosPage() {
  const { token } = useAuth();
  const [usuarios, setUsuarios] = useState<UsuarioComResponsabilidades[]>([]);
  const [estados, setEstados] = useState<Regiao[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);

  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [linhas, setLinhas] = useState<LinhaResponsabilidade[]>([]);
  const [salvando, setSalvando] = useState(false);

  function carregar() {
    if (!token) return;
    setCarregando(true);
    Promise.all([getUsuarios(token), getEstados()])
      .then(([u, e]) => {
        setUsuarios(u);
        setEstados(e);
      })
      .catch((err) => setErro(err.response?.data?.detail || err.message))
      .finally(() => setCarregando(false));
  }

  useEffect(carregar, [token]);

  function iniciarEdicao(usuario: UsuarioComResponsabilidades) {
    setEditandoId(usuario.id);
    setLinhas(
      usuario.responsabilidades.map((r) => ({
        estado: r.estado,
        categoria_ambiental: r.categoria_ambiental ?? "",
      }))
    );
  }

  async function salvarResponsabilidades(usuarioId: string) {
    if (!token) return;
    setSalvando(true);
    try {
      const payload = linhas
        .filter((l) => l.estado)
        .map((l) => ({
          estado: l.estado,
          categoria_ambiental: l.categoria_ambiental || null,
        }));
      await definirResponsabilidades(usuarioId, payload, token);
      setEditandoId(null);
      carregar();
    } catch (err: any) {
      setErro(err.response?.data?.detail || err.message);
    } finally {
      setSalvando(false);
    }
  }

  async function alternarAtivo(usuario: UsuarioComResponsabilidades) {
    if (!token) return;
    try {
      await definirUsuarioAtivo(usuario.id, !usuario.ativo, token);
      carregar();
    } catch (err: any) {
      setErro(err.response?.data?.detail || err.message);
    }
  }

  async function alternarAdmin(usuario: UsuarioComResponsabilidades) {
    if (!token) return;
    try {
      await definirUsuarioAdmin(usuario.id, !usuario.is_admin, token);
      carregar();
    } catch (err: any) {
      setErro(err.response?.data?.detail || err.message);
    }
  }

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Users className="text-forest-600" /> Gerenciar usuários
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Defina quem é responsável por qual estado — essas pessoas recebem
        e-mail quando o risco naquele estado fica alto.
      </p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {carregando ? (
        <p className="text-slate-500 dark:text-slate-400 text-sm flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando usuários...
        </p>
      ) : (
        <div className="space-y-3">
          {usuarios.map((usuario) => (
            <div
              key={usuario.id}
              className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-sm text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
                    {usuario.nome}
                    {usuario.is_admin && (
                      <ShieldCheck size={14} className="text-forest-600" aria-label="Administrador" />
                    )}
                  </p>
                  <p className="text-xs text-slate-400 dark:text-slate-500">{usuario.email}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <button
                    onClick={() => alternarAdmin(usuario)}
                    className="flex items-center gap-1 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700"
                  >
                    {usuario.is_admin ? <Shield size={14} /> : <ShieldCheck size={14} />}
                    {usuario.is_admin ? "Remover admin" : "Tornar admin"}
                  </button>
                  <button
                    onClick={() => alternarAtivo(usuario)}
                    className={`px-2 py-1 rounded-lg border ${
                      usuario.ativo
                        ? "border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
                        : "border-red-200 dark:border-red-800 text-red-600 dark:text-red-400"
                    } hover:bg-slate-50 dark:hover:bg-slate-700`}
                  >
                    {usuario.ativo ? "Ativo" : "Desativado"}
                  </button>
                  <button
                    onClick={() => iniciarEdicao(usuario)}
                    className="px-2 py-1 rounded-lg bg-forest-600 hover:bg-forest-700 text-white"
                  >
                    Editar responsabilidades
                  </button>
                </div>
              </div>

              {usuario.responsabilidades.length > 0 && editandoId !== usuario.id && (
                <div className="flex flex-wrap gap-1.5 mt-3">
                  {usuario.responsabilidades.map((r) => (
                    <span
                      key={r.id}
                      className="text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-full px-2.5 py-1"
                    >
                      {r.estado} — {r.categoria_ambiental ?? "todas as categorias"}
                    </span>
                  ))}
                </div>
              )}

              {editandoId === usuario.id && (
                <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700 space-y-2">
                  {linhas.map((linha, i) => (
                    <div key={i} className="flex flex-wrap items-center gap-2">
                      <select
                        value={linha.estado}
                        onChange={(e) => {
                          const novas = [...linhas];
                          novas[i] = { ...novas[i], estado: e.target.value };
                          setLinhas(novas);
                        }}
                        className="border border-slate-300 dark:border-slate-600 rounded-lg px-2 py-1.5 text-sm bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
                      >
                        <option value="">Selecione o estado</option>
                        {estados.map((e) => (
                          <option key={e.codigo} value={e.codigo}>{e.nome}</option>
                        ))}
                      </select>
                      <select
                        value={linha.categoria_ambiental}
                        onChange={(e) => {
                          const novas = [...linhas];
                          novas[i] = { ...novas[i], categoria_ambiental: e.target.value };
                          setLinhas(novas);
                        }}
                        className="border border-slate-300 dark:border-slate-600 rounded-lg px-2 py-1.5 text-sm bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
                      >
                        {CATEGORIAS.map((c) => (
                          <option key={c.valor} value={c.valor}>{c.label}</option>
                        ))}
                      </select>
                      <button
                        onClick={() => setLinhas(linhas.filter((_, j) => j !== i))}
                        aria-label="Remover"
                        className="text-red-500 dark:text-red-400 hover:text-red-700 p-1"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  ))}

                  <button
                    onClick={() => setLinhas([...linhas, { estado: "", categoria_ambiental: "" }])}
                    className="text-xs flex items-center gap-1 text-forest-600 hover:underline"
                  >
                    <Plus size={14} /> Adicionar estado
                  </button>

                  <div className="flex items-center gap-2 pt-2">
                    <button
                      onClick={() => salvarResponsabilidades(usuario.id)}
                      disabled={salvando}
                      className="bg-forest-600 hover:bg-forest-700 disabled:opacity-50 text-white rounded-lg px-3 py-1.5 text-xs flex items-center gap-1.5"
                    >
                      {salvando && <Loader2 size={14} className="animate-spin" />}
                      Salvar
                    </button>
                    <button
                      onClick={() => setEditandoId(null)}
                      className="text-xs text-slate-500 dark:text-slate-400 hover:underline"
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
