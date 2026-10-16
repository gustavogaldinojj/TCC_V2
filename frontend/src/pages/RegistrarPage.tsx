import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Leaf, UserPlus, ArrowLeft, Sun, Moon, Loader2 } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useDarkMode } from "../hooks/useDarkMode";

export default function RegistrarPage() {
  const { registrar } = useAuth();
  const { escuro, alternar } = useDarkMode();
  const navigate = useNavigate();

  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function criar(e: React.FormEvent) {
    e.preventDefault();
    setCarregando(true);
    setErro(null);
    try {
      await registrar(nome, email, senha);
      navigate("/");
    } catch (ex: any) {
      setErro(ex.response?.data?.detail || ex.message);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900">
      <header className="flex items-center justify-between gap-3 px-4 sm:px-8 py-5 border-b border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800">
        <div className="flex items-center gap-2">
          <Leaf className="text-forest-600" size={26} />
          <span className="font-bold text-lg text-forest-900 dark:text-forest-500">EcoSmart Monitor</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={alternar}
            aria-label="Alternar tema"
            className="text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            {escuro ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <Link
            to="/"
            className="text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 text-sm flex items-center gap-1.5"
          >
            <ArrowLeft size={16} /> Voltar
          </Link>
        </div>
      </header>

      <main className="max-w-md mx-auto px-4 sm:px-8 py-16">
        <UserPlus className="text-forest-600 mx-auto mb-3" size={36} />
        <h1 className="text-2xl font-bold text-forest-900 dark:text-forest-500 mb-2 text-center">Criar conta</h1>
        <p className="text-slate-600 dark:text-slate-300 mb-8 text-center text-sm">
          Cadastro aberto, sem aprovação — qualquer um pode criar uma conta.
          Ela só importa se um administrador te designar responsável por
          algum estado para receber alertas por e-mail.
        </p>

        <form
          onSubmit={criar}
          className="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-sm border border-slate-100 dark:border-slate-700 space-y-4"
        >
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Nome</label>
            <input
              required
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-2 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">E-mail</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-2 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Senha</label>
            <input
              type="password"
              required
              minLength={8}
              value={senha}
              onChange={(e) => setSenha(e.target.value)}
              className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-2 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
            />
          </div>

          {erro && <p className="text-red-600 dark:text-red-400 text-sm">{erro}</p>}

          <button
            type="submit"
            disabled={carregando}
            className="w-full bg-forest-600 hover:bg-forest-700 disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm flex items-center justify-center gap-2"
          >
            {carregando && <Loader2 size={16} className="animate-spin" />}
            Criar conta
          </button>

          <p className="text-xs text-slate-500 dark:text-slate-400 text-center">
            Já tem conta?{" "}
            <Link to="/entrar" className="text-forest-600 hover:underline">
              Entrar
            </Link>
          </p>
        </form>
      </main>
    </div>
  );
}
