"use client";

import { LoaderCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState, type ReactNode } from "react";

import { Logo } from "@/componentes/logo";
import { aceitarTermos, mensagemDeErro, sair } from "@/lib/api";
import { useSessao } from "@/lib/sessao";

// A mesma versão de VERSAO_TERMOS (backend/app/contas.py): mudou o texto, mude as duas.
const VERSAO = "27/11/2026";

const LICENCA = "/licencas/indra-ocr.txt";
const DATALAB = "https://www.datalab.to/";

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="mt-6">
      <h2 className="font-display text-base font-bold text-texto">{titulo}</h2>
      <div className="mt-2 space-y-2 text-sm leading-relaxed text-texto-secundario">{children}</div>
    </section>
  );
}

function LinkExterno({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="font-semibold text-primaria underline">
      {children}
    </a>
  );
}

/**
 * Termos de uso. Abrem com ou sem conta (o cadastro tem um link para eles); a conta que
 * ainda não aceitou a versão atual chega aqui pela guarda do layout e só continua depois
 * do aceite, porque a licença do modelo que lê o texto pede que todo usuário aceite as
 * restrições de uso dela.
 */
export default function TelaTermos() {
  const sessao = useSessao();
  const router = useRouter();
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const campoErro = useRef<HTMLParagraphElement>(null);
  const pendente = Boolean(sessao?.usuario.termos_pendentes);

  async function aceitar() {
    if (enviando) return;
    setEnviando(true);
    setErro(null);
    try {
      await aceitarTermos();
      router.replace("/");
    } catch (falha) {
      setErro(mensagemDeErro(falha));
      setEnviando(false);
      requestAnimationFrame(() => campoErro.current?.focus());
    }
  }

  return (
    <main className="flex min-h-0 flex-1 flex-col overflow-y-auto pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)]">
      <article className="w-full px-5 pb-6 pt-[max(1rem,env(safe-area-inset-top))] sm:mx-auto sm:max-w-2xl">
        <Logo className="h-9 w-auto" />
        <h1 className="mt-6 font-display text-2xl font-bold text-texto">Termos de uso</h1>
        <p className="mt-1.5 text-sm text-texto-secundario">
          Versão de {VERSAO}. Para usar o MiniScan, é preciso aceitar estes termos.
        </p>

        <Secao titulo="O MiniScan">
          <p>
            O MiniScan é um projeto de Iniciação Científica para digitalizar documentos com o celular: fotografar,
            recortar a folha, ler o texto e gerar o PDF. Ele é oferecido como está, para uso pessoal e de pesquisa, sem
            garantia de funcionamento contínuo nem de acerto na leitura do texto. Confira o texto lido antes de usá-lo.
          </p>
        </Secao>

        <Secao titulo="Seus documentos">
          <p>
            As fotos, as páginas, o texto lido e os PDFs que você salva ficam na sua conta, e só você os vê. Você pode
            apagar um documento a qualquer momento, e os arquivos dele são apagados junto. As fotos que você só recorta
            ou lê, sem salvar, não ficam guardadas.
          </p>
        </Secao>

        <Secao titulo="A leitura do texto">
          <p>
            O texto das páginas é lido pelo Indra OCR, um modelo da Datalab. Esse modelo tem a licença AI Pubs Open
            RAIL-M, modificada pela Datalab (<LinkExterno href={LICENCA}>licença completa</LinkExterno>), que pede que
            todas as pessoas que o usam aceitem as restrições de uso dela. Por isso, ao usar o MiniScan, você concorda
            em não usar a leitura do texto, nem o texto lido:
          </p>
          <ol className="list-[lower-alpha] space-y-1.5 pl-5">
            <li>de forma que viole qualquer lei ou regulamento aplicável, nacional ou internacional;</li>
            <li>
              para violar, direta ou indiretamente, direitos de propriedade intelectual de terceiros, inclusive os da
              Datalab;
            </li>
            <li>
              para qualquer finalidade, se você, o seu empregador ou a entidade a que você está ligado teve receita
              bruta acima de US$ 5 milhões no ano anterior ou levantou mais de US$ 5 milhões em investimento ou dívida,
              a não ser em uso pessoal ou de pesquisa;
            </li>
            <li>
              para qualquer finalidade, se você, o seu empregador ou a entidade a que você está ligado oferece produto
              ou serviço que concorre com os da Datalab.
            </li>
          </ol>
          <p>
            Licenças para uso comercial ou mais amplo podem ser pedidas à Datalab, em{" "}
            <LinkExterno href={DATALAB}>datalab.to</LinkExterno>.
          </p>
        </Secao>

        <Secao titulo="O texto lido">
          <p>
            A Datalab não reivindica direitos sobre o texto lido, mas a licença dela vale também para ele: o texto fica
            sob a mesma licença, e você é responsável por ele e pelo uso que fizer dele. Onde o texto aparece, o app dá o
            crédito à Datalab, com o link para a licença.
          </p>
        </Secao>

        <Secao titulo="Mudanças">
          <p>
            Se estes termos mudarem, o app pede um novo aceite antes de continuar. Se você não concordar com eles, não
            use o MiniScan e saia da conta.
          </p>
        </Secao>
      </article>

      <div className="sticky bottom-0 mt-auto border-t border-borda bg-fundo/95 px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 backdrop-blur sm:px-0">
        <div className="space-y-3 sm:mx-auto sm:max-w-2xl">
          <p
            ref={campoErro}
            tabIndex={-1}
            role="alert"
            className={`rounded-xl border border-perigo/40 bg-perigo/10 px-3.5 py-2.5 text-sm text-texto focus:outline-none ${erro ? "" : "hidden"}`}
          >
            {erro}
          </p>
          {pendente ? (
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => void sair()}
                disabled={enviando}
                className="min-h-[52px] flex-1 rounded-xl bg-secundario text-sm font-semibold text-texto disabled:opacity-60"
              >
                Sair da conta
              </button>
              <button
                type="button"
                onClick={() => void aceitar()}
                disabled={enviando}
                className="flex min-h-[52px] flex-[2] items-center justify-center gap-2 rounded-xl bg-primaria font-display text-sm font-bold text-white shadow-sm transition hover:bg-primaria-hover active:scale-[0.98] disabled:opacity-60"
              >
                {enviando && <LoaderCircle className="size-5 animate-spin" aria-hidden />}
                {enviando ? "Registrando…" : "Li e aceito os termos"}
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => router.replace(sessao ? "/" : "/entrar")}
              className="min-h-[52px] w-full rounded-xl bg-secundario text-sm font-semibold text-texto"
            >
              Voltar
            </button>
          )}
        </div>
      </div>
    </main>
  );
}
