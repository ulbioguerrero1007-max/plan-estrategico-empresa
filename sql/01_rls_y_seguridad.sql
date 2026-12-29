-- ============================================================================
-- ESTRATEGA PRO 2.0 - SEGURIDAD RLS Y FUNCIONES TRANSACCIONALES
-- Ejecutar en el SQL Editor de Supabase (Schema: public)
-- ============================================================================

-- 1. Funciones helper SECURITY DEFINER (evitan recursión infinita en políticas)
CREATE OR REPLACE FUNCTION public.es_propietario_empresa(p_empresa_id BIGINT)
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.empresas e
    WHERE e.id = p_empresa_id
      AND e.propietario_id = auth.uid()
  );
$$;

CREATE OR REPLACE FUNCTION public.puede_ver_empresa(p_empresa_id BIGINT)
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT public.es_propietario_empresa(p_empresa_id)
  OR EXISTS (
    SELECT 1
    FROM public.empresas_compartidas ec
    WHERE ec.empresa_id = p_empresa_id
      AND ec.usuario_compartido_id = auth.uid()
  );
$$;

CREATE OR REPLACE FUNCTION public.puede_editar_empresa(p_empresa_id BIGINT)
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT public.es_propietario_empresa(p_empresa_id)
  OR EXISTS (
    SELECT 1
    FROM public.empresas_compartidas ec
    WHERE ec.empresa_id = p_empresa_id
      AND ec.usuario_compartido_id = auth.uid()
      AND ec.permiso = 'editor'
  );
$$;

-- 2. Habilitar RLS en las 10 tablas activas
ALTER TABLE public.empresas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.empresas_compartidas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matriz_marketing ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matrices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.foda_cruzado ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.estrategias_generadas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.operativizacion ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.perdida_ganancia ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.proyeccion_financiera ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analisis_costo_beneficio ENABLE ROW LEVEL SECURITY;

-- 3. Políticas para tabla `empresas`
DROP POLICY IF EXISTS "empresas_select" ON public.empresas;
CREATE POLICY "empresas_select" ON public.empresas
  FOR SELECT USING (public.puede_ver_empresa(id));

DROP POLICY IF EXISTS "empresas_insert" ON public.empresas;
CREATE POLICY "empresas_insert" ON public.empresas
  FOR INSERT WITH CHECK (propietario_id = auth.uid());

DROP POLICY IF EXISTS "empresas_update" ON public.empresas;
CREATE POLICY "empresas_update" ON public.empresas
  FOR UPDATE USING (public.puede_editar_empresa(id))
  WITH CHECK (public.puede_editar_empresa(id));

DROP POLICY IF EXISTS "empresas_delete" ON public.empresas;
CREATE POLICY "empresas_delete" ON public.empresas
  FOR DELETE USING (propietario_id = auth.uid());

-- 4. Políticas para tabla `empresas_compartidas`
DROP POLICY IF EXISTS "compartidas_select" ON public.empresas_compartidas;
CREATE POLICY "compartidas_select" ON public.empresas_compartidas
  FOR SELECT USING (
    usuario_compartido_id = auth.uid()
    OR public.es_propietario_empresa(empresa_id)
  );

DROP POLICY IF EXISTS "compartidas_insert" ON public.empresas_compartidas;
CREATE POLICY "compartidas_insert" ON public.empresas_compartidas
  FOR INSERT WITH CHECK (public.es_propietario_empresa(empresa_id));

DROP POLICY IF EXISTS "compartidas_update" ON public.empresas_compartidas;
CREATE POLICY "compartidas_update" ON public.empresas_compartidas
  FOR UPDATE USING (public.es_propietario_empresa(empresa_id))
  WITH CHECK (public.es_propietario_empresa(empresa_id));

DROP POLICY IF EXISTS "compartidas_delete" ON public.empresas_compartidas;
CREATE POLICY "compartidas_delete" ON public.empresas_compartidas
  FOR DELETE USING (public.es_propietario_empresa(empresa_id));

-- 5. Políticas para las 8 tablas operativas por empresa_id
DO $$
DECLARE
  t TEXT;
  tablas TEXT[] := ARRAY[
    'matriz_marketing',
    'matrices',
    'foda_cruzado',
    'estrategias_generadas',
    'operativizacion',
    'perdida_ganancia',
    'proyeccion_financiera',
    'analisis_costo_beneficio'
  ];
BEGIN
  FOREACH t IN ARRAY tablas LOOP
    EXECUTE format('DROP POLICY IF EXISTS "%s_select" ON public.%I;', t, t);
    EXECUTE format('CREATE POLICY "%s_select" ON public.%I FOR SELECT USING (public.puede_ver_empresa(empresa_id));', t, t);

    EXECUTE format('DROP POLICY IF EXISTS "%s_insert" ON public.%I;', t, t);
    EXECUTE format('CREATE POLICY "%s_insert" ON public.%I FOR INSERT WITH CHECK (public.puede_editar_empresa(empresa_id));', t, t);

    EXECUTE format('DROP POLICY IF EXISTS "%s_update" ON public.%I;', t, t);
    EXECUTE format('CREATE POLICY "%s_update" ON public.%I FOR UPDATE USING (public.puede_editar_empresa(empresa_id)) WITH CHECK (public.puede_editar_empresa(empresa_id));', t, t);

    EXECUTE format('DROP POLICY IF EXISTS "%s_delete" ON public.%I;', t, t);
    EXECUTE format('CREATE POLICY "%s_delete" ON public.%I FOR DELETE USING (public.puede_editar_empresa(empresa_id));', t, t);
  END LOOP;
END $$;

-- 6. RPC atómica para eliminar una empresa y todas sus dependencias (solo propietario)
CREATE OR REPLACE FUNCTION public.eliminar_empresa_completa(p_empresa_id BIGINT)
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  IF NOT public.es_propietario_empresa(p_empresa_id) THEN
    RAISE EXCEPTION 'Solo el propietario puede eliminar esta empresa';
  END IF;

  DELETE FROM public.operativizacion WHERE empresa_id = p_empresa_id;
  DELETE FROM public.estrategias_generadas WHERE empresa_id = p_empresa_id;
  DELETE FROM public.foda_cruzado WHERE empresa_id = p_empresa_id;
  DELETE FROM public.matrices WHERE empresa_id = p_empresa_id;
  DELETE FROM public.matriz_marketing WHERE empresa_id = p_empresa_id;
  DELETE FROM public.perdida_ganancia WHERE empresa_id = p_empresa_id;
  DELETE FROM public.proyeccion_financiera WHERE empresa_id = p_empresa_id;
  DELETE FROM public.analisis_costo_beneficio WHERE empresa_id = p_empresa_id;
  DELETE FROM public.empresas_compartidas WHERE empresa_id = p_empresa_id;
  DELETE FROM public.empresas WHERE id = p_empresa_id;

  RETURN TRUE;
END;
$$;
