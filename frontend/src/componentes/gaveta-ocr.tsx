"use client";

import { Check, Copy, LoaderCircle, RotateCw, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useAviso } from "@/componentes/aviso";
import { CreditoLeitura } from "@/componentes/credito-leitura";
import type { Pagina } from "@/lib/tipos";

interface Props {
  aberta: boolean;
  pagina: Pagina;
  aoFechar: () => void;
  aoEditar: (texto: string) => void;
  aoTentarDeNovo: () => void;
}

export function GavetaOcr({ aberta, pagina, aoFechar, aoEditar, aoTentarDeNovo }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const avisar = useAviso();
  // Retorno dentro do próprio botão: um aviso fora do <dialog> modal ficaria atrás dele.
  const [copiado, setCopiado] = useState(false);

  useEffect(() => {
    const elemento = dialogo.current;
    if (!elemento) return;
    if (aberta && !elemento.open) elemento.showModal();
    if (!aberta && elemento.open) elemento.close();
  }, [aberta]);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(pagina.textoOcr);
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2000);
    } catch {
      avisar("Não foi possível copiar. Selecione o texto e copie manualmente.", "erro");
    }
  }

  return (
    <dialog
      ref={dialogo}
      onClose={aoFechar}
      onClick={(evento) => evento.target === dialogo.current && aoFechar()}
      aria-labelledby="titulo-ocr"
      // Em pé, sobe de baixo como uma gaveta; na tela larga, abre no meio da tela.
      className="mx-auto mb-0 mt-auto max-h-[90dvh] w-full max-w-md overflow-y-auto rounded-t-2xl border-t border-borda bg-cartao p-0 text-texto backdrop:bg-slate-950/50 backdrop:backdrop-blur-[2px] largo:my-auto largo:w-[calc(100%-3rem)] largo:max-w-2xl largo:rounded-2xl largo:border"
    >
      <div className="space-y-3 p-5 pb-[max(1.25rem,env(safe-area-inset-bottom))]">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="titulo-ocr" className="font-display text-base font-bold">
              Texto da página
            </h2>
            <p className="mt-0.5 text-xs text-texto-secundario">O app leu este texto na foto. Confira e corrija o que precisar.</p>
          </div>
          <button
            type="button"
            onClick={aoFechar}
            aria-label="Fechar"
            className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-secundario text-texto-secundario hover:text-texto"
          >
            <X className="size-5" aria-hidden />
          </button>
        </div>

        {pagina.estadoOcr === "carregando" || pagina.estadoOcr === "pendente" ? (
          <div className="flex h-44 items-center justify-center gap-2 rounded-xl border border-borda bg-fundo text-sm text-texto-secundario">
            <LoaderCircle className="size-4 animate-spin" aria-hidden />
            Lendo o texto da página…
          </div>
        ) : pagina.estadoOcr === "erro" ? (
          <div className="flex h-44 flex-col items-center justify-center gap-3 rounded-xl border border-borda bg-fundo p-4 text-center">
            <p className="text-sm text-texto-secundario">Não foi possível ler o texto desta página.</p>
            <button
              type="button"
              onClick={aoTentarDeNovo}
              className="flex min-h-11 items-center gap-1.5 rounded-xl border border-borda bg-cartao px-4 text-xs font-semibold"
            >
              <RotateCw className="size-4 text-primaria-texto" aria-hidden />
              Tentar de novo
            </button>
          </div>
        ) : (
          <>
            <label htmlFor="texto-ocr" className="sr-only">
              Texto da página
            </label>
            <textarea
              id="texto-ocr"
              value={pagina.textoOcr}
              onChange={(evento) => aoEditar(evento.target.value)}
              rows={6}
              placeholder="O app não achou texto nesta página."
              className="max-h-[38dvh] w-full resize-none largo:h-[38dvh] rounded-xl border border-borda-campo bg-fundo p-3.5 font-mono text-base leading-relaxed text-texto focus:border-primaria-texto focus:outline-none focus:ring-2 focus:ring-primaria-suave sm:text-xs"
            />
          </>
        )}

        <button
          type="button"
          onClick={copiar}
          disabled={pagina.estadoOcr !== "pronto" || !pagina.textoOcr}
          className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primaria font-display text-sm font-bold text-white transition hover:bg-primaria-hover disabled:opacity-50"
        >
          {copiado ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
          <span aria-live="polite">{copiado ? "Copiado" : "Copiar texto"}</span>
        </button>
        <CreditoLeitura className="text-center" />
      </div>
    </dialog>
  );
}
