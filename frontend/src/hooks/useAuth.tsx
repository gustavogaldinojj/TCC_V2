import { createContext, useContext, useState, useCallback, useEffect, ReactNode } from "react";
import { Usuario, login as apiLogin, registrar as apiRegistrar, getUsuarioAtual } from "../services/api";

const STORAGE_KEY = "ecosmart_token";

function lerTokenSalvo(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function salvarToken(token: string | null) {
  try {
    if (token) localStorage.setItem(STORAGE_KEY, token);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    // localStorage indisponível (ex: modo privado) — segue sem persistir
  }
}

interface AuthContextValue {
  token: string | null;
  usuario: Usuario | null;
  carregandoUsuario: boolean;
  login: (email: string, senha: string) => Promise<void>;
  registrar: (nome: string, email: string, senha: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => lerTokenSalvo());
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregandoUsuario, setCarregandoUsuario] = useState(false);

  const carregarUsuario = useCallback(async (tokenAtual: string) => {
    setCarregandoUsuario(true);
    try {
      const u = await getUsuarioAtual(tokenAtual);
      setUsuario(u);
    } catch {
      // token inválido/expirado — desloga silenciosamente
      salvarToken(null);
      setToken(null);
      setUsuario(null);
    } finally {
      setCarregandoUsuario(false);
    }
  }, []);

  useEffect(() => {
    if (token) carregarUsuario(token);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function login(email: string, senha: string) {
    const resposta = await apiLogin(email, senha);
    salvarToken(resposta.access_token);
    setToken(resposta.access_token);
    await carregarUsuario(resposta.access_token);
  }

  async function registrar(nome: string, email: string, senha: string) {
    const resposta = await apiRegistrar(nome, email, senha);
    salvarToken(resposta.access_token);
    setToken(resposta.access_token);
    await carregarUsuario(resposta.access_token);
  }

  function logout() {
    salvarToken(null);
    setToken(null);
    setUsuario(null);
  }

  return (
    <AuthContext.Provider value={{ token, usuario, carregandoUsuario, login, registrar, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth precisa ser usado dentro de <AuthProvider>");
  return ctx;
}
