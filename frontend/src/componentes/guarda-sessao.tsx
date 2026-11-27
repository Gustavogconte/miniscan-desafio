"use client";

import { LoaderCircle } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useSessao, type Sessao } from "@/lib/sessao";

const TELA_DE_ENTRADA = "/entrar";
export const TELA_DOS_TERMOS = "/termos";

/** Para onde a tela atual manda a pessoa, ou null se ela pode ficar. */
function destino(caminho: string, sessao: Sessao | null): string | null {
  // Os termos abrem com ou sem conta: o cadastro tem um link para eles.
  if (caminho === TELA_DOS_TERMOS) return null;
  const pendente = Boolean(sessao?.usuario.termos_pendentes);
  if (caminho === TELA_DE_ENTRADA) return sessao ? (pendente ? TELA_DOS_TERMOS : "/") : null;
  if (!sessao) return TELA_DE_ENTRADA;
  return pendente ? TELA_DOS_TERMOS : null;
}

/**
 * Sem sessão, todas as telas levam para /entrar; com sessão, /entrar leva ao início.
 * Conta que ainda não aceitou a versão atual dos termos de uso vai para /termos.
 *
 * Fica por fora do estado da digitalização: sair da conta desmonta tudo o que está
 * dentro, e nenhuma foto da conta anterior fica na memória para a próxima pessoa.
 */
export function GuardaSessao({ children }: { children: ReactNode }) {
  const sessao = useSessao();
  const caminho = usePathname();
  const router = useRouter();
  const conhecida = sessao !== undefined;
  const para = conhecida ? destino(caminho, sessao) : null;
  const liberada = conhecida && para === null;

  useEffect(() => {
    if (para) router.replace(para);
  }, [para, router]);

  if (liberada) return children;
  return (
    <div className="flex h-dvh items-center justify-center bg-fundo" aria-busy="true">
      <LoaderCircle className="size-7 animate-spin text-texto-suave" aria-label="Carregando" />
    </div>
  );
}
