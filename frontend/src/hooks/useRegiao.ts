import { useState } from "react";

const STORAGE_KEY = "ecosmart_regiao";

function lerRegiaoSalva(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

// "" salvo é estado legado de quando existia a opção "Brasil (todas as
// regiões)" — tratado como "ainda não escolheu" para forçar a escolha de
// uma região específica.
function regiaoValida(valor: string | null): boolean {
  return valor !== null && valor !== "";
}

export function useRegiao() {
  const [regiao, setRegiaoState] = useState(() => lerRegiaoSalva() ?? "");
  const [regiaoEscolhida, setRegiaoEscolhida] = useState(() => regiaoValida(lerRegiaoSalva()));

  function setRegiao(valor: string) {
    setRegiaoState(valor);
    setRegiaoEscolhida(regiaoValida(valor));
    try {
      localStorage.setItem(STORAGE_KEY, valor);
    } catch {
      // localStorage indisponível (ex: modo privado) — segue sem persistir
    }
  }

  return { regiao, setRegiao, regiaoEscolhida };
}
