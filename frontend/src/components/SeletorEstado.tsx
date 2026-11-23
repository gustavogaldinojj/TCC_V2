import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ChevronDown, MapPin, X } from "lucide-react";
import { Regiao, getEstados } from "../services/api";

/**
 * Campo para escolher um estado (UF) digitando ou clicando: ao focar abre a
 * lista das 27 UFs; ao digitar filtra por sigla ou nome, sem diferenciar
 * maiúsculas nem acentos ("sao" encontra São Paulo). Teclado: ↑/↓ navega,
 * Enter escolhe, Esc fecha. `valor = null` significa "Brasil inteiro".
 */

const BRASIL: Regiao = { codigo: "", nome: "Brasil inteiro" };

const normalizar = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
const rotulo = (r: Regiao) => (r.codigo ? `${r.codigo} — ${r.nome}` : r.nome);

export default function SeletorEstado({
  valor,
  onChange,
}: {
  valor: string | null;
  onChange: (uf: string | null) => void;
}) {
  const [estados, setEstados] = useState<Regiao[]>([]);
  const [aberto, setAberto] = useState(false);
  const [texto, setTexto] = useState("");
  const [destaque, setDestaque] = useState(0);
  const listaRef = useRef<HTMLUListElement>(null);
  const idLista = useId();

  useEffect(() => {
    getEstados()
      .then((lista) => setEstados([...lista].sort((a, b) => a.codigo.localeCompare(b.codigo))))
      .catch(() => setEstados([]));
  }, []);

  const selecionado = estados.find((e) => e.codigo === valor) ?? BRASIL;

  // Fechado: o campo mostra a escolha atual. Aberto: o que o usuário digita.
  useEffect(() => {
    if (!aberto) setTexto(valor ? rotulo(selecionado) : "");
  }, [aberto, valor, selecionado]);

  const opcoes = useMemo(() => {
    const busca = normalizar(texto);
    const todas = [BRASIL, ...estados];
    if (!busca || busca === normalizar(rotulo(selecionado))) return todas;
    // Sigla exata primeiro (ex.: "pa" -> PA antes de PR "Paraná"), depois o resto.
    const filtradas = todas.filter(
      (e) => normalizar(e.codigo).startsWith(busca) || normalizar(e.nome).includes(busca),
    );
    return filtradas.sort((a, b) => Number(normalizar(b.codigo) === busca) - Number(normalizar(a.codigo) === busca));
  }, [texto, estados, selecionado]);

  useEffect(() => setDestaque(0), [texto]);

  useEffect(() => {
    listaRef.current?.children[destaque]?.scrollIntoView({ block: "nearest" });
  }, [destaque]);

  function escolher(e: Regiao) {
    onChange(e.codigo || null);
    setAberto(false);
  }

  function aoTeclar(ev: React.KeyboardEvent<HTMLInputElement>) {
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      setAberto(true);
      setDestaque((d) => Math.min(d + 1, opcoes.length - 1));
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      setDestaque((d) => Math.max(d - 1, 0));
    } else if (ev.key === "Enter" && aberto && opcoes[destaque]) {
      ev.preventDefault();
      escolher(opcoes[destaque]);
    } else if (ev.key === "Escape") {
      setAberto(false);
    }
  }

  return (
    <div className="relative w-full sm:w-72">
      <MapPin size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
      <input
        role="combobox"
        aria-expanded={aberto}
        aria-controls={idLista}
        aria-autocomplete="list"
        value={texto}
        placeholder="Brasil inteiro — digite ou escolha um estado"
        onFocus={(e) => {
          setAberto(true);
          e.target.select();
        }}
        onChange={(e) => {
          setTexto(e.target.value);
          setAberto(true);
        }}
        onKeyDown={aoTeclar}
        // Atraso para o clique numa opção acontecer antes de a lista fechar.
        onBlur={() => window.setTimeout(() => setAberto(false), 150)}
        className="border border-slate-300 dark:border-slate-600 rounded-lg pl-8 pr-14 py-1.5 text-sm w-full bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
      />
      <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1 text-slate-400">
        {valor && (
          <button
            type="button"
            title="Voltar para Brasil inteiro"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => onChange(null)}
            className="hover:text-slate-600 dark:hover:text-slate-200"
          >
            <X size={14} />
          </button>
        )}
        <ChevronDown size={14} className="pointer-events-none" />
      </div>

      {aberto && (
        <ul
          id={idLista}
          ref={listaRef}
          role="listbox"
          className="absolute z-[1000] mt-1 w-full max-h-64 overflow-auto rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 shadow-lg py-1 text-sm"
        >
          {opcoes.length === 0 && (
            <li className="px-3 py-2 text-slate-400 dark:text-slate-500">Nenhum estado encontrado</li>
          )}
          {opcoes.map((e, i) => {
            const escolhido = (e.codigo || null) === valor;
            return (
              <li
                key={e.codigo || "brasil"}
                role="option"
                aria-selected={escolhido}
                onMouseDown={(ev) => ev.preventDefault()}
                onClick={() => escolher(e)}
                onMouseEnter={() => setDestaque(i)}
                className={`px-3 py-1.5 cursor-pointer flex items-center gap-2 ${
                  i === destaque ? "bg-forest-50 dark:bg-slate-700" : ""
                } ${escolhido ? "font-medium text-forest-700 dark:text-forest-500" : "text-slate-700 dark:text-slate-200"}`}
              >
                {e.codigo ? (
                  <span className="inline-block w-8 text-xs font-semibold text-slate-500 dark:text-slate-400">{e.codigo}</span>
                ) : (
                  <span className="inline-block w-8 text-xs text-slate-400">BR</span>
                )}
                {e.nome}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
