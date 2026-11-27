-- ============================================================================
-- Aceite dos termos de uso.
--
-- A leitura do texto usa o Indra OCR, cujos pesos têm a licença AI Pubs Open
-- RAIL-M (modificada): quem oferece o modelo precisa exigir que os usuários
-- cumpram as restrições de uso dela (cláusula 5 e Anexo A). Os termos do app
-- trazem essas restrições, e a conta guarda qual versão deles aceitou e quando.
-- A API recusa as rotas de quem não aceitou a versão atual (VERSAO_TERMOS, em
-- backend/app/contas.py), e o app mostra os termos para a pessoa aceitar.
--
-- As contas criadas antes desta migração ficam sem aceite: no próximo uso, o app
-- pede o aceite antes de continuar.
-- ============================================================================

BEGIN;

ALTER TABLE public.usuarios
    ADD COLUMN termos_versao TEXT,
    ADD COLUMN termos_aceitos_em TIMESTAMPTZ;

COMMENT ON COLUMN public.usuarios.termos_versao IS
    'Versão dos termos de uso aceita (ex.: 2026-11-27); NULL enquanto não aceitou.';
COMMENT ON COLUMN public.usuarios.termos_aceitos_em IS
    'Quando a versão em termos_versao foi aceita.';

COMMIT;
