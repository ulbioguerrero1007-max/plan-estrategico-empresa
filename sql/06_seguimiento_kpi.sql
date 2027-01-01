-- Seguimiento persistente de mediciones del CMI.
-- Requiere que sql/01_rls_y_seguridad.sql esté aplicado previamente.
CREATE TABLE IF NOT EXISTS public.seguimiento_kpi (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    empresa_id uuid NOT NULL REFERENCES public.empresas(id) ON DELETE CASCADE,
    estrategia text NOT NULL,
    perspectiva text NOT NULL DEFAULT '',
    indicador text NOT NULL,
    formula text NOT NULL DEFAULT '',
    frecuencia text NOT NULL DEFAULT '',
    limite_inferior numeric NOT NULL,
    limite_control numeric NOT NULL,
    limite_superior numeric NOT NULL,
    sentido text NOT NULL CHECK (sentido IN ('mayor_es_mejor', 'menor_es_mejor')),
    valor_actual numeric NOT NULL,
    updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT seguimiento_kpi_limites_validos
      CHECK (limite_inferior <= limite_control AND limite_control <= limite_superior),
    CONSTRAINT seguimiento_kpi_empresa_estrategia_indicador_key
      UNIQUE (empresa_id, estrategia, indicador)
);

CREATE INDEX IF NOT EXISTS idx_seguimiento_kpi_empresa
  ON public.seguimiento_kpi (empresa_id, updated_at DESC);

-- Índice de la clave foránea para actualizaciones/eliminaciones de auth.users.
CREATE INDEX IF NOT EXISTS idx_seguimiento_kpi_updated_by
  ON public.seguimiento_kpi (updated_by);

ALTER TABLE public.seguimiento_kpi ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.seguimiento_kpi FROM anon, PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.seguimiento_kpi TO authenticated;

DROP POLICY IF EXISTS seguimiento_kpi_select ON public.seguimiento_kpi;
CREATE POLICY seguimiento_kpi_select
  ON public.seguimiento_kpi FOR SELECT TO authenticated
  USING (private.can_access_company(empresa_id));

DROP POLICY IF EXISTS seguimiento_kpi_insert ON public.seguimiento_kpi;
CREATE POLICY seguimiento_kpi_insert
  ON public.seguimiento_kpi FOR INSERT TO authenticated
  WITH CHECK (
    private.can_edit_company(empresa_id)
    AND (updated_by IS NULL OR updated_by = (SELECT auth.uid()))
  );

DROP POLICY IF EXISTS seguimiento_kpi_update ON public.seguimiento_kpi;
CREATE POLICY seguimiento_kpi_update
  ON public.seguimiento_kpi FOR UPDATE TO authenticated
  USING (private.can_edit_company(empresa_id))
  WITH CHECK (
    private.can_edit_company(empresa_id)
    AND (updated_by IS NULL OR updated_by = (SELECT auth.uid()))
  );

DROP POLICY IF EXISTS seguimiento_kpi_delete ON public.seguimiento_kpi;
CREATE POLICY seguimiento_kpi_delete
  ON public.seguimiento_kpi FOR DELETE TO authenticated
  USING (private.can_edit_company(empresa_id));
