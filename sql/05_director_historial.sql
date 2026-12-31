-- Historial privado del Director Virtual por empresa y usuario.
-- Ejecutar una sola vez en Supabase SQL Editor antes de habilitar el seguimiento.
CREATE TABLE IF NOT EXISTS public.director_historial (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 empresa_id uuid NOT NULL REFERENCES public.empresas(id) ON DELETE CASCADE,
 usuario_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
 huella text NOT NULL, hallazgo_id text NOT NULL, titulo text NOT NULL,
 detalle text NOT NULL DEFAULT '', evidencia text NOT NULL DEFAULT '',
 recomendacion text NOT NULL DEFAULT '', modulo text NOT NULL DEFAULT '',
 severidad text NOT NULL DEFAULT 'media', confianza text NOT NULL DEFAULT 'baja',
 estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','en_revision','atendida','descartada')),
 primera_deteccion timestamptz NOT NULL DEFAULT now(),
 ultima_deteccion timestamptz NOT NULL DEFAULT now(),
 actualizado_en timestamptz NOT NULL DEFAULT now(),
 UNIQUE (empresa_id, usuario_id, huella)
);
CREATE INDEX IF NOT EXISTS idx_director_historial_empresa_usuario_estado
 ON public.director_historial (empresa_id, usuario_id, estado, ultima_deteccion DESC);
ALTER TABLE public.director_historial ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.director_historial FROM anon, PUBLIC;
GRANT SELECT, INSERT, UPDATE ON public.director_historial TO authenticated;
DROP POLICY IF EXISTS director_historial_select ON public.director_historial;
CREATE POLICY director_historial_select ON public.director_historial FOR SELECT TO authenticated
 USING (usuario_id = (SELECT auth.uid()) AND private.can_access_company(empresa_id));
DROP POLICY IF EXISTS director_historial_insert ON public.director_historial;
CREATE POLICY director_historial_insert ON public.director_historial FOR INSERT TO authenticated
 WITH CHECK (usuario_id = (SELECT auth.uid()) AND private.can_access_company(empresa_id));
DROP POLICY IF EXISTS director_historial_update ON public.director_historial;
CREATE POLICY director_historial_update ON public.director_historial FOR UPDATE TO authenticated
 USING (usuario_id = (SELECT auth.uid()) AND private.can_access_company(empresa_id))
 WITH CHECK (usuario_id = (SELECT auth.uid()) AND private.can_access_company(empresa_id));
-- No se concede DELETE desde el cliente para conservar la trazabilidad.
