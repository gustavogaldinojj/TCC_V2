import { useEffect, useState } from "react";

const STORAGE_KEY = "ecosmart_dark_mode";

function lerPreferenciaSalva(): boolean | null {
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    return salvo === null ? null : salvo === "true";
  } catch {
    return null;
  }
}

function calcularInicial(): boolean {
  const salvo = lerPreferenciaSalva();
  if (salvo !== null) return salvo;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

function aplicarClasse(escuro: boolean) {
  document.documentElement.classList.toggle("dark", escuro);
}

export function useDarkMode() {
  const [escuro, setEscuroState] = useState(calcularInicial);

  useEffect(() => {
    aplicarClasse(escuro);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function alternar() {
    const novo = !escuro;
    setEscuroState(novo);
    aplicarClasse(novo);
    try {
      localStorage.setItem(STORAGE_KEY, String(novo));
    } catch {
      // localStorage indisponível — segue sem persistir
    }
  }

  return { escuro, alternar };
}
