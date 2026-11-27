// Crédito do modelo que lê o texto das páginas. A licença dos pesos do Indra (OpenRAIL-M
// modificada, cópia em /licencas/indra-ocr.txt) pede crédito com link e a cópia da
// licença junto do texto gerado. Se a API passar a usar o motor de reserva
// (MINISCAN_MOTOR_OCR=paddle), este crédito muda junto.
export function CreditoLeitura({ className = "" }: { className?: string }) {
  const link = "underline underline-offset-2 hover:text-texto";
  return (
    <p className={`text-[11px] leading-relaxed text-texto-suave ${className}`}>
      Texto lido com o{" "}
      <a href="https://huggingface.co/datalab-to/indra-ocr" target="_blank" rel="noopener noreferrer" className={link}>
        Indra
      </a>
      , modelo da Datalab ·{" "}
      <a href="/licencas/indra-ocr.txt" target="_blank" rel="noopener noreferrer" className={link}>
        Licença
      </a>
    </p>
  );
}
