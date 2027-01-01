-- ============================================================================
-- ESTRATEGA PRO - FASE 1: INTEGRIDAD Y PERSISTENCIA FINANCIERA
-- Ejecutado en el proyecto Supabase asociado tras verificar que no existían
-- duplicados en las claves únicas. No elimina ni modifica registros históricos.
-- ============================================================================

-- Una fila de P&G y una de Costo-Beneficio por empresa; una proyección por año.
-- Las columnas empresa_id son nullable en el esquema actual; PostgreSQL permite
-- múltiples NULL en índices únicos, pero evita duplicados para empresas reales.
CREATE UNIQUE INDEX IF NOT EXISTS uq_perdida_ganancia_empresa
  ON public.perdida_ganancia (empresa_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_analisis_cb_empresa
  ON public.analisis_costo_beneficio (empresa_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_proyeccion_empresa_anio
  ON public.proyeccion_financiera (empresa_id, anio);

CREATE UNIQUE INDEX IF NOT EXISTS uq_operativizacion_empresa_estrategia_actividad
  ON public.operativizacion (empresa_id, estrategia_id, numero_actividad);

ALTER TABLE public.analisis_costo_beneficio
  ADD COLUMN IF NOT EXISTS tasa_impuesto numeric NOT NULL DEFAULT 0;

-- Guarda todas las proyecciones y su análisis C-B en una sola transacción.
-- SECURITY INVOKER conserva RLS; el permiso se valida con el helper privado.
CREATE OR REPLACE FUNCTION public.guardar_paquete_financiero(
  p_empresa_id uuid,
  p_proyecciones jsonb,
  p_analisis jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  v_proyecciones integer := 0;
  v_analisis integer := 0;
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR p_empresa_id IS NULL
     OR NOT private.can_edit_company(p_empresa_id) THEN
    RAISE EXCEPTION 'No tienes permiso para guardar información financiera de esta empresa.';
  END IF;

  IF p_proyecciones IS NULL
     OR jsonb_typeof(p_proyecciones) IS DISTINCT FROM 'array'
     OR jsonb_array_length(p_proyecciones) = 0 THEN
    RAISE EXCEPTION 'La proyección debe contener al menos un período.';
  END IF;

  IF p_analisis IS NULL
     OR jsonb_typeof(p_analisis) IS DISTINCT FROM 'object' THEN
    RAISE EXCEPTION 'El análisis costo-beneficio no tiene un formato válido.';
  END IF;

  INSERT INTO public.proyeccion_financiera (
    empresa_id, anio, ingresos_proyectados,
    costos_proyectados, utilidad_neta_proyectada
  )
  SELECT
    p_empresa_id, x.anio, x.ingresos_proyectados,
    x.costos_proyectados, x.utilidad_neta_proyectada
  FROM jsonb_to_recordset(p_proyecciones) AS x(
    anio integer,
    ingresos_proyectados numeric,
    costos_proyectados numeric,
    utilidad_neta_proyectada numeric
  )
  ON CONFLICT (empresa_id, anio)
  DO UPDATE SET
    ingresos_proyectados = EXCLUDED.ingresos_proyectados,
    costos_proyectados = EXCLUDED.costos_proyectados,
    utilidad_neta_proyectada = EXCLUDED.utilidad_neta_proyectada;

  GET DIAGNOSTICS v_proyecciones = ROW_COUNT;

  INSERT INTO public.analisis_costo_beneficio (
    empresa_id, inversion_total, vpn_total,
    relacion_costo_beneficio_dolares, payback_periodo_anios,
    unidades_proyectadas, beneficio_por_unidad, costo_por_unidad,
    relacion_cb_unidades, tasa_descuento, tasa_impuesto
  )
  SELECT
    p_empresa_id, x.inversion_total, x.vpn_total,
    x.relacion_costo_beneficio_dolares, x.payback_periodo_anios,
    x.unidades_proyectadas, x.beneficio_por_unidad, x.costo_por_unidad,
    x.relacion_cb_unidades, x.tasa_descuento, x.tasa_impuesto
  FROM jsonb_to_record(p_analisis) AS x(
    inversion_total numeric,
    vpn_total numeric,
    relacion_costo_beneficio_dolares numeric,
    payback_periodo_anios numeric,
    unidades_proyectadas integer,
    beneficio_por_unidad numeric,
    costo_por_unidad numeric,
    relacion_cb_unidades numeric,
    tasa_descuento numeric,
    tasa_impuesto numeric
  )
  ON CONFLICT (empresa_id)
  DO UPDATE SET
    inversion_total = EXCLUDED.inversion_total,
    vpn_total = EXCLUDED.vpn_total,
    relacion_costo_beneficio_dolares = EXCLUDED.relacion_costo_beneficio_dolares,
    payback_periodo_anios = EXCLUDED.payback_periodo_anios,
    unidades_proyectadas = EXCLUDED.unidades_proyectadas,
    beneficio_por_unidad = EXCLUDED.beneficio_por_unidad,
    costo_por_unidad = EXCLUDED.costo_por_unidad,
    relacion_cb_unidades = EXCLUDED.relacion_cb_unidades,
    tasa_descuento = EXCLUDED.tasa_descuento,
    tasa_impuesto = EXCLUDED.tasa_impuesto;

  GET DIAGNOSTICS v_analisis = ROW_COUNT;

  RETURN jsonb_build_object(
    'proyecciones_guardadas', v_proyecciones,
    'analisis_guardado', v_analisis = 1
  );
END;
$$;

REVOKE ALL ON FUNCTION public.guardar_paquete_financiero(uuid, jsonb, jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.guardar_paquete_financiero(uuid, jsonb, jsonb)
  TO authenticated;

-- Reemplaza el cuadro de operativización completo en una sola transacción.
-- Si falla cualquier INSERT, PostgreSQL revierte también el DELETE.
CREATE OR REPLACE FUNCTION public.reemplazar_operativizacion_seguro(
  p_empresa_id uuid,
  p_filas jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  v_insertadas integer := 0;
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR p_empresa_id IS NULL
     OR NOT private.can_edit_company(p_empresa_id) THEN
    RAISE EXCEPTION 'No tienes permiso para modificar la operativización de esta empresa.';
  END IF;

  IF p_filas IS NULL
     OR jsonb_typeof(p_filas) IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'Las actividades deben enviarse como una lista.';
  END IF;

  IF EXISTS (
    SELECT 1
    FROM jsonb_to_recordset(p_filas) AS x(empresa_id uuid)
    WHERE x.empresa_id IS DISTINCT FROM p_empresa_id
  ) THEN
    RAISE EXCEPTION 'Se detectaron actividades asociadas a otra empresa.';
  END IF;

  DELETE FROM public.operativizacion
  WHERE empresa_id = p_empresa_id;

  INSERT INTO public.operativizacion (
    empresa_id, estrategia_id, cuadrante, estrategia_nombre,
    plan_asignado, numero_actividad, descripcion_actividad,
    plazo, responsable, costo, importancia
  )
  SELECT
    p_empresa_id, x.estrategia_id, x.cuadrante, x.estrategia_nombre,
    x.plan_asignado, x.numero_actividad, x.descripcion_actividad,
    x.plazo, x.responsable, x.costo, x.importancia
  FROM jsonb_to_recordset(p_filas) AS x(
    empresa_id uuid,
    estrategia_id text,
    cuadrante text,
    estrategia_nombre text,
    plan_asignado text,
    numero_actividad text,
    descripcion_actividad text,
    plazo text,
    responsable text,
    costo numeric,
    importancia text
  );

  GET DIAGNOSTICS v_insertadas = ROW_COUNT;
  RETURN jsonb_build_object('actividades_guardadas', v_insertadas);
END;
$$;

REVOKE ALL ON FUNCTION public.reemplazar_operativizacion_seguro(uuid, jsonb)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.reemplazar_operativizacion_seguro(uuid, jsonb)
  TO authenticated;
