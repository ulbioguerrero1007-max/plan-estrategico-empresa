-- Reemplazos transaccionales y acotados por empresa.
-- Solo se permiten tablas explícitas; SECURITY INVOKER conserva RLS.
CREATE OR REPLACE FUNCTION public.reemplazar_filas_empresa_seguro(
  p_tabla text,
  p_empresa_id uuid,
  p_filas jsonb,
  p_tipo_matriz text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  v_insertadas integer := 0;
  v_columnas text;
  v_select text;
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR p_empresa_id IS NULL
     OR NOT private.can_edit_company(p_empresa_id) THEN
    RAISE EXCEPTION 'No tienes permiso para reemplazar datos de esta empresa.';
  END IF;

  IF p_filas IS NULL
     OR jsonb_typeof(p_filas) IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'Los registros deben enviarse como una lista JSON válida.';
  END IF;

  IF p_tabla IS NULL
     OR p_tabla NOT IN ('matrices', 'foda_cruzado', 'matriz_marketing', 'estrategias_generadas') THEN
    RAISE EXCEPTION 'Tabla no autorizada para reemplazo seguro: %', p_tabla;
  END IF;

  IF p_tabla = 'matrices' AND p_tipo_matriz IS DISTINCT FROM 'PEST' THEN
    RAISE EXCEPTION 'La tabla matrices solo permite el reemplazo PEST.';
  END IF;

  IF p_tabla = 'matriz_marketing'
     AND p_tipo_matriz IS DISTINCT FROM 'MADE'
     AND p_tipo_matriz IS DISTINCT FROM 'MADI' THEN
    RAISE EXCEPTION 'La matriz de marketing debe ser MADE o MADI.';
  END IF;

  IF p_tabla IN ('foda_cruzado', 'estrategias_generadas')
     AND p_tipo_matriz IS NOT NULL THEN
    RAISE EXCEPTION 'La tabla indicada no utiliza tipo_matriz.';
  END IF;

  IF EXISTS (
    SELECT 1
    FROM jsonb_to_recordset(p_filas) AS x(empresa_id uuid)
    WHERE x.empresa_id IS DISTINCT FROM p_empresa_id
  ) THEN
    RAISE EXCEPTION 'Se detectaron filas asociadas a otra empresa.';
  END IF;

  IF p_tabla = 'matrices' THEN
    DELETE FROM public.matrices
    WHERE empresa_id = p_empresa_id
      AND (p_tipo_matriz IS NULL OR tipo_matriz = p_tipo_matriz);

    INSERT INTO public.matrices (
      empresa_id, tipo_matriz, nombre, descripcion, impacto, peso,
      categoria, factor, tipo_foda, puntaje, importancia, valor_ponderado
    )
    SELECT
      p_empresa_id, COALESCE(x.tipo_matriz, p_tipo_matriz),
      x.nombre, x.descripcion, x.impacto, x.peso,
      x.categoria, x.factor, x.tipo_foda, x.puntaje, x.importancia, x.valor_ponderado
    FROM jsonb_to_recordset(p_filas) AS x(
      empresa_id uuid, tipo_matriz text, nombre text, descripcion text,
      impacto numeric, peso numeric, categoria text, factor text,
      tipo_foda text, puntaje numeric, importancia numeric, valor_ponderado numeric
    );
  ELSIF p_tabla = 'foda_cruzado' THEN
    DELETE FROM public.foda_cruzado WHERE empresa_id = p_empresa_id;

    INSERT INTO public.foda_cruzado (
      empresa_id, cuadrante, factor_fila, factor_columna, impacto, peso_porcentaje
    )
    SELECT
      p_empresa_id, x.cuadrante, x.factor_fila, x.factor_columna,
      x.impacto, x.peso_porcentaje
    FROM jsonb_to_recordset(p_filas) AS x(
      empresa_id uuid, cuadrante text, factor_fila text,
      factor_columna text, impacto numeric, peso_porcentaje numeric
    );
  ELSE
    IF p_tabla = 'matriz_marketing' THEN
      DELETE FROM public.matriz_marketing
      WHERE empresa_id = p_empresa_id AND tipo_matriz = p_tipo_matriz;
    ELSE
      DELETE FROM public.estrategias_generadas WHERE empresa_id = p_empresa_id;
    END IF;

    SELECT
      string_agg(format('%I', a.attname), ', ' ORDER BY a.attnum),
      string_agg(format('x.%I', a.attname), ', ' ORDER BY a.attnum)
    INTO v_columnas, v_select
    FROM pg_catalog.pg_attribute AS a
    LEFT JOIN pg_catalog.pg_attrdef AS d
      ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE a.attrelid = CASE
        WHEN p_tabla = 'matriz_marketing' THEN 'public.matriz_marketing'::regclass
        ELSE 'public.estrategias_generadas'::regclass
      END
      AND a.attnum > 0
      AND NOT a.attisdropped
      AND a.attname <> 'id'
      AND a.attgenerated = ''
      AND a.attidentity = ''
      AND d.oid IS NULL;

    IF v_columnas IS NULL OR v_select IS NULL THEN
      RAISE EXCEPTION 'No se pudieron determinar las columnas insertables de %.', p_tabla;
    END IF;

    EXECUTE format(
      'INSERT INTO public.%I (%s)
       SELECT %s
       FROM jsonb_populate_recordset(NULL::public.%I, $1::jsonb) AS x',
      p_tabla, v_columnas, v_select, p_tabla
    ) USING p_filas;
  END IF;

  GET DIAGNOSTICS v_insertadas = ROW_COUNT;
  RETURN jsonb_build_object('registros_guardados', v_insertadas);
END;
$$;

REVOKE ALL ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  TO authenticated;
