-- Fase 3: reemplazos transaccionales para matrices y FODA cruzado.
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
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR NOT private.can_edit_company(p_empresa_id) THEN
    RAISE EXCEPTION 'No tienes permiso para reemplazar datos de esta empresa.';
  END IF;
  IF jsonb_typeof(p_filas) <> 'array' THEN
    RAISE EXCEPTION 'Los registros deben enviarse como una lista.';
  END IF;

  IF p_tabla = 'matrices' THEN
    IF EXISTS (
      SELECT 1 FROM jsonb_to_recordset(p_filas) AS x(empresa_id uuid)
      WHERE x.empresa_id IS DISTINCT FROM p_empresa_id
    ) THEN
      RAISE EXCEPTION 'Se detectaron filas de otra empresa.';
    END IF;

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
    IF p_tipo_matriz IS NOT NULL THEN
      RAISE EXCEPTION 'foda_cruzado no utiliza tipo_matriz.';
    END IF;
    IF EXISTS (
      SELECT 1 FROM jsonb_to_recordset(p_filas) AS x(empresa_id uuid)
      WHERE x.empresa_id IS DISTINCT FROM p_empresa_id
    ) THEN
      RAISE EXCEPTION 'Se detectaron filas de otra empresa.';
    END IF;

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
    RAISE EXCEPTION 'Tabla no autorizada para reemplazo seguro: %', p_tabla;
  END IF;

  GET DIAGNOSTICS v_insertadas = ROW_COUNT;
  RETURN jsonb_build_object('registros_guardados', v_insertadas);
END;
$$;

REVOKE ALL ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.reemplazar_filas_empresa_seguro(text, uuid, jsonb, text)
  TO authenticated;
