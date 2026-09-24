import { useState } from "react";

const STORAGE_KEY = "ecosmart_regiao";

export const REGIOES = [
  { value: "", label: "Brasil (todas as regiões)" },
  { value: "norte", label: "Norte" },
  { value: "nordeste", label: "Nordeste" },
  { value: "centro_oeste", label: "Centro-Oeste" },
  { value: "sudeste", label: "Sudeste" },
  { value: "sul", label: "Sul" },
];

function lerRegiaoSalva(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function useRegiao() {
  const [regiao, setRegiaoState] = useState(() => lerRegiaoSalva() ?? "");
  const [regiaoEscolhida, setRegiaoEscolhida] = useState(() => lerRegiaoSalva() !== null);

  function setRegiao(valor: string) {
    setRegiaoState(valor);
    setRegiaoEscolhida(true);
    try {
      localStorage.setItem(STORAGE_KEY, valor);
    } catch {
      // localStorage indisponível (ex: modo privado) — segue sem persistir
    }
  }

  return { regiao, setRegiao, regiaoEscolhida };
}
