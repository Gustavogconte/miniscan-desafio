"use client";

import { Camera, ImageIcon, LoaderCircle, LogOut, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useCapturaFoto } from "@/componentes/captura-foto";
import { CartaoDocumento } from "@/componentes/cartao-documento";
import { Logo } from "@/componentes/logo";
import { listarDocumentos, sair } from "@/lib/api";
import { desligarCamera } from "@/lib/camera";
import { useDigitalizacao } from "@/lib/estado-digitalizacao";
import { aplicarMudancas, limparMudancas } from "@/lib/mudancas-historico";
import { useSessao } from "@/lib/sessao";
import type { DocumentoHistorico } from "@/lib/tipos";

type EstadoLista =
  | { tipo: "carregando" }
  | { tipo: "pronto"; documentos: DocumentoHistorico[]; termo: string }
  | { tipo: "erro"; mensagem: string; termo: string };

const ATRASO_BUSCA_MS = 300;

export default function TelaInicio() {
  const router = useRouter();
  const { paginas, reiniciar, configurar } = useDigitalizacao();
  const captura = useCapturaFoto();
  const [termo, setTermo] = useState("");
  const [lista, setLista] = useState<EstadoLista>({ tipo: "carregando" });
  const [saindo, setSaindo] = useState(false);
  const usuario = useSessao()?.usuario;
  const primeiroNome = usuario?.nome.split(" ")[0] ?? "";

  // Voltar ao início descarta uma digitalização que não foi salva.
  useEffect(() => {
    if (paginas.length > 0) reiniciar();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só ao abrir a tela
  }, []);

  useEffect(() => {
    let cancelado = false;
    const temporizador = setTimeout(
      async () => {
        try {
          const documentos = await listarDocumentos(termo);
          if (!cancelado) {
            setLista({ tipo: "pronto", documentos, termo });
            limparMudancas();
          }
        } catch (erro) {
          if (!cancelado) {
            setLista({ tipo: "erro", mensagem: erro instanceof Error ? erro.message : "Erro ao carregar.", termo });
          }
        }
      },
      termo ? ATRASO_BUSCA_MS : 0,
    );
    return () => {
      cancelado = true;
      clearTimeout(temporizador);
    };
  }, [termo]);

  // Sem os excluídos e com os nomes novos, enquanto a lista atualizada não chega da API.
  const documentos = lista.tipo === "pronto" ? aplicarMudancas(lista.documentos) : [];
  const quantidade = lista.tipo === "pronto" ? documentos.length : null;

  async function sairDaConta() {
    setSaindo(true);
    // A câmera guardada (lib/camera.ts) não fica ligada para a próxima pessoa.
    desligarCamera();
    // Apaga a sessão do aparelho; a guarda do layout leva para a tela de entrada.
    await sair();
  }

  // O RG ou CNH fica no seletor da própria câmera.
  function abrirCamera() {
    configurar({ modo: "digitalizar" });
    router.push("/camera");
  }
  // A lista na tela ainda é de outro termo: a busca nova está em andamento.
  const buscando = lista.tipo === "carregando" || lista.termo !== termo;

  return (
    // Em pé: logo, busca, lista e os botões embaixo. Na tela larga, a logo e os botões
    // ficam numa coluna à esquerda, e a busca e a lista, à direita, com os documentos em grade.
    <main className="grid min-h-0 flex-1 grid-rows-[auto_auto_minmax(0,1fr)_auto] [grid-template-areas:'cabecalho'_'busca'_'lista'_'acoes'] largo:grid-cols-[17rem_minmax(0,1fr)] largo:grid-rows-[auto_minmax(0,1fr)] largo:[grid-template-areas:'cabecalho_busca'_'acoes_lista']">
      {captura.entradas}

      <div className="pl-[max(1.25rem,env(safe-area-inset-left))] pr-5 pt-[max(1rem,env(safe-area-inset-top))] [grid-area:cabecalho] largo:border-r largo:border-borda largo:bg-cartao">
        <div className="flex items-center justify-between gap-3 largo:items-start">
          <div className="min-w-0">
            <h1>
              <Logo className="h-9 w-auto" />
            </h1>
            <p className="mt-1 truncate text-xs text-texto-secundario">
              {primeiroNome ? `Olá, ${primeiroNome}` : "Digitalize documentos com o celular"}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={sairDaConta}
              disabled={saindo}
              aria-label={usuario ? `Sair da conta ${usuario.email}` : "Sair da conta"}
              title="Sair"
              className="flex size-11 items-center justify-center rounded-xl border border-borda bg-cartao text-texto-secundario transition hover:bg-secundario hover:text-texto disabled:opacity-60"
            >
              {saindo ? (
                <LoaderCircle className="size-5 animate-spin" aria-hidden />
              ) : (
                <LogOut className="size-5" aria-hidden />
              )}
            </button>
          </div>
        </div>
      </div>

      <div className="pb-3 pl-5 pr-[max(1.25rem,env(safe-area-inset-right))] pt-4 [grid-area:busca] largo:pt-[max(1rem,env(safe-area-inset-top))]">
        <div className="relative largo:max-w-2xl">
          <label htmlFor="busca" className="sr-only">
            Buscar documento pelo nome ou por uma palavra escrita nele
          </label>
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-texto-suave"
            aria-hidden
          />
          <input
            id="busca"
            type="search"
            value={termo}
            onChange={(evento) => setTermo(evento.target.value)}
            placeholder="Buscar por nome ou palavra"
            autoComplete="off"
            className="h-11 w-full rounded-xl border border-borda-campo bg-cartao pl-10 pr-10 text-base text-texto placeholder:text-texto-suave focus:border-primaria-texto focus:outline-none focus:ring-2 focus:ring-primaria-suave sm:text-sm"
          />
          {buscando && termo && (
            <LoaderCircle
              className="absolute right-3.5 top-1/2 size-4 -translate-y-1/2 animate-spin text-texto-suave"
              aria-hidden
            />
          )}
        </div>

        <p className="mt-3 text-xs font-medium text-texto-secundario" aria-live="polite">
          {buscando && termo
            ? "Buscando…"
            : quantidade === null
            ? " "
            : termo
              ? `${quantidade} ${quantidade === 1 ? "resultado" : "resultados"}`
              : `${quantidade} ${quantidade === 1 ? "documento salvo" : "documentos salvos"}`}
        </p>
      </div>

      <section
        aria-label="Documentos salvos"
        aria-busy={buscando}
        className="min-h-0 space-y-2.5 overflow-y-auto pb-4 pl-5 pr-[max(1.25rem,env(safe-area-inset-right))] [grid-area:lista] sm:grid sm:grid-cols-2 sm:content-start sm:gap-3 sm:space-y-0 largo:grid-cols-[repeat(auto-fill,minmax(17rem,1fr))]"
      >
        {lista.tipo === "carregando" &&
          [0, 1, 2].map((i) => <div key={i} className="h-[100px] animate-pulse rounded-2xl bg-secundario" />)}

        {lista.tipo === "erro" && (
          <div className="col-span-full rounded-2xl border border-borda bg-cartao p-5 text-center">
            <p className="font-display text-sm font-bold text-texto">Não foi possível carregar seus documentos</p>
            <p className="mt-1 text-xs text-texto-secundario">{lista.mensagem}</p>
          </div>
        )}

        {lista.tipo === "pronto" && documentos.length === 0 && (
          <div className="col-span-full rounded-2xl border border-dashed border-borda p-6 text-center">
            <p className="font-display text-sm font-bold text-texto">
              {termo ? `Nada encontrado para “${termo}”` : "Nenhum documento ainda"}
            </p>
            <p className="mt-1 text-xs text-texto-secundario">
              {termo
                ? "A busca olha o nome e as palavras escritas nas páginas."
                : "Toque em Digitalizar para fotografar sua primeira folha."}
            </p>
          </div>
        )}

        {documentos.map((documento) => (
          <CartaoDocumento key={documento.id} documento={documento} />
        ))}
      </section>

      <div className="space-y-2.5 border-t border-borda bg-cartao p-4 pb-[max(1rem,env(safe-area-inset-bottom))] [grid-area:acoes] largo:border-r largo:border-t-0 largo:pl-[max(1.25rem,env(safe-area-inset-left))] largo:pr-5 largo:pt-2">
        <button
          type="button"
          onClick={abrirCamera}
          disabled={captura.preparando}
          className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-primaria font-display text-sm font-bold text-white shadow-sm transition hover:bg-primaria-hover active:scale-[0.98] disabled:opacity-60"
        >
          {captura.preparando ? (
            <LoaderCircle className="size-5 animate-spin" aria-hidden />
          ) : (
            <Camera className="size-5" aria-hidden />
          )}
          {captura.preparando ? "Preparando foto…" : "Digitalizar com a câmera"}
        </button>
        {/* Uma foto que já está no celular (a galeria do Android ou o Fotos do iPhone). */}
        <button
          type="button"
          onClick={() => {
            configurar({ modo: "digitalizar" });
            captura.abrirGaleria();
          }}
          disabled={captura.preparando}
          className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-borda bg-secundario text-sm font-semibold text-texto transition hover:opacity-90 active:scale-[0.98] disabled:opacity-60"
        >
          <ImageIcon className="size-4 text-texto-secundario" aria-hidden />
          Escolher foto do celular
        </button>
      </div>
    </main>
  );
}
