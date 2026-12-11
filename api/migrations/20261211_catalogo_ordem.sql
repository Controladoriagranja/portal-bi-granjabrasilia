BEGIN;
-- NULL preserva a ordem anterior por ID; novos itens ficam após os itens ordenados.
ALTER TABLE public.setores ADD COLUMN IF NOT EXISTS ordem bigint;
ALTER TABLE public.relatorios ADD COLUMN IF NOT EXISTS ordem bigint;
COMMIT;
