-- Reemplazos transaccionales y acotados por empresa.
-- SECURITY INVOKER conserva RLS; cada fila inserta solo las columnas presentes
-- en su JSON para no suprimir valores enviados ni anular defaults de PostgreSQL.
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
  v_filas_fila integer := 0;
  v_columnas text;
  v_select text;
  v_claves_invalidas text;
  v_fila jsonb;
  v_relacion regclass;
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

  IF EXISTS (
    SELECT 1
    FROM jsonb_array_elements(p_filas) AS elemento(fila)
    WHERE jsonb_typeof(elemento.fila) IS DISTINCT FROM 'object'
  ) THEN
    RAISE EXCEPTION 'Cada registro debe ser un objeto JSON.';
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
    RAISE EXCEPTION 'Se detectaron filas asociadas a otra empresa o sin empresa_id.';
  END IF;

  IF p_tabla = 'matrices' THEN
    IF EXISTS (
      SELECT 1
      FROM jsonb_to_recordset(p_filas) AS x(tipo_matriz text)
      WHERE x.tipo_matriz IS NOT NULL
        AND x.tipo_matriz IS DISTINCT FROM p_tipo_matriz
    ) THEN
      RAISE EXCEPTION 'La carga contiene una matriz distinta de PEST.';
    END IF;

    DELETE FROM public.matrices
    WHERE empresa_id = p_empresa_id
      AND tipo_matriz = p_tipo_matriz;

    INSERT INTO public.matrices (
      empresa_id, tipo_matriz, nombre, descripcion, impacto, peso,
      categoria, factor, tipo_foda, puntaje, importancia, valor_ponderado
    )
    SELECT
      p_empresa_id, p_tipo_matriz,
      x.nombre, x.descripcion, x.impacto, x.peso,
      x.categoria, x.factor, x.tipo_foda, x.puntaje, x.importancia, x.valor_ponderado
    FROM jsonb_to_recordset(p_filas) AS x(
      empresa_id uuid, tipo_matriz text, nombre text, descripcion text,
      impacto numeric, peso numeric, categoria text, factor text,
      tipo_foda text, puntaje numeric, importancia numeric, valor_ponderado numeric
    );

    GET DIAGNOSTICS v_insertadas = ROW_COUNT;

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

    GET DIAGNOSTICS v_insertadas = ROW_COUNT;

  ELSE
    v_relacion := CASE
      WHEN p_tabla = 'matriz_marketing' THEN 'public.matriz_marketing'::regclass
      ELSE 'public.estrategias_generadas'::regclass
    END;

    -- Rechaza propiedades desconocidas: una columna mal escrita no debe
    -- convertirse en una pérdida silenciosa de información.
    FOR v_fila IN
      SELECT elemento.fila
      FROM jsonb_array_elements(p_filas) AS elemento(fila)
    LOOP
      SELECT string_agg(clave.key, ', ' ORDER BY clave.key)
      INTO v_claves_invalidas
      FROM jsonb_object_keys(v_fila) AS clave(key)
      WHERE clave.key <> 'id'
        AND NOT EXISTS (
          SELECT 1
          FROM pg_catalog.pg_attribute AS a
          WHERE a.attrelid = v_relacion
            AND a.attnum > 0
            AND NOT a.attisdropped
            AND a.attname = clave.key
            AND a.attgenerated = ''
            AND a.attidentity = ''
        );

      IF v_claves_invalidas IS NOT NULL THEN
        RAISE EXCEPTION 'Columnas no reconocidas en %: %', p_tabla, v_claves_invalidas;
      END IF;
    END LOOP;

    IF p_tabla = 'matriz_marketing' THEN
      IF EXISTS (
        SELECT 1
        FROM jsonb_to_recordset(p_filas) AS x(tipo_matriz text)
        WHERE x.tipo_matriz IS DISTINCT FROM p_tipo_matriz
      ) THEN
        RAISE EXCEPTION 'La carga contiene filas fuera de la matriz %.', p_tipo_matriz;
      END IF;

      DELETE FROM public.matriz_marketing
      WHERE empresa_id = p_empresa_id AND tipo_matriz = p_tipo_matriz;
    ELSE
      DELETE FROM public.estrategias_generadas WHERE empresa_id = p_empresa_id;
    END IF;

    -- Inserta por fila y solo con las claves suministradas. De este modo,
    -- rating/peso/total, cuando vienen en el JSON, se guardan; cuando no
    -- vienen, PostgreSQL aplica sus DEFAULT en lugar de recibir NULL.
    FOR v_fila IN
      SELECT elemento.fila
      FROM jsonb_array_elements(p_filas) AS elemento(fila)
    LOOP
      SELECT
        string_agg(format('%I', a.attname), ', ' ORDER BY a.attnum),
        string_agg(
          format('(jsonb_populate_record(NULL::public.%I, $1)).%I', p_tabla, a.attname),
          ', ' ORDER BY a.attnum
        )
      INTO v_columnas, v_select
      FROM pg_catalog.pg_attribute AS a
      WHERE a.attrelid = v_relacion
        AND a.attnum > 0
        AND NOT a.attisdropped
        AND a.attname <> 'id'
        AND a.attgenerated = ''
        AND a.attidentity = ''
        AND (v_fila ? a.attname);

      IF v_columnas IS NULL OR v_select IS NULL THEN
        RAISE EXCEPTION 'El registro no contiene columnas insertables para %.', p_tabla;
      END IF;

      EXECUTE format(
        'INSERT INTO public.%I (%s) SELECT %s',
        p_tabla, v_columnas, v_select
      ) USING v_fila;

      GET DIAGNOSTICS v_filas_fila = ROW_COUNT;
      v_insertadas := v_insertadas + v_filas_fila;
    END LOOP;
  END IF;

  RETURN jsonb_build_object('registros_guardados', v_insertadas);
END;
$$;

REVOKE ALL ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  TO authenticated;
