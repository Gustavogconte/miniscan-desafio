-- ============================================================================
-- Desfaz 20261127000005_registra_aceite_dos_termos.sql: tira o registro do aceite
-- dos termos de uso. Com a API que exige o aceite no ar, ninguém consegue usar o
-- app depois disto: volte antes a API para uma versão sem os termos.
-- ============================================================================

BEGIN;

ALTER TABLE public.usuarios
    DROP COLUMN IF EXISTS termos_aceitos_em,
    DROP COLUMN IF EXISTS termos_versao;

COMMIT;
