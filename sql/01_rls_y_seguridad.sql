-- ============================================================================
-- ESTRATEGA PRO 2.0 - SEGURIDAD RLS Y CONTROL DE ACCESO
-- Esquema real verificado: UUID en empresas.id y tablas dependientes.
-- Esta versión sustituye el script anterior (que utilizaba BIGINT).
-- No elimina ni modifica registros de negocio.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS private;
REVOKE ALL ON SCHEMA private FROM PUBLIC, anon;
GRANT USAGE ON SCHEMA private TO authenticated;

CREATE OR REPLACE FUNCTION private.is_company_owner(p_empresa_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.empresas e
    WHERE e.id = p_empresa_id
      AND e.propietario_id = (SELECT auth.uid())
  );
$$;

CREATE OR REPLACE FUNCTION private.can_access_company(p_empresa_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT private.is_company_owner(p_empresa_id)
    OR EXISTS (
      SELECT 1 FROM public.empresas_compartidas ec
      WHERE ec.empresa_id = p_empresa_id
        AND ec.usuario_compartido_id = (SELECT auth.uid())
    );
$$;

CREATE OR REPLACE FUNCTION private.can_edit_company(p_empresa_id uuid)
RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT private.is_company_owner(p_empresa_id)
    OR EXISTS (
      SELECT 1 FROM public.empresas_compartidas ec
      WHERE ec.empresa_id = p_empresa_id
        AND ec.usuario_compartido_id = (SELECT auth.uid())
        AND ec.permiso = 'editor'
    );
$$;

CREATE OR REPLACE FUNCTION private.company_owner_id(p_empresa_id uuid)
RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT e.propietario_id
  FROM public.empresas e
  WHERE e.id = p_empresa_id
    AND private.can_access_company(p_empresa_id);
$$;

REVOKE ALL ON FUNCTION private.is_company_owner(uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION private.can_access_company(uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION private.can_edit_company(uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION private.company_owner_id(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.is_company_owner(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION private.can_access_company(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION private.can_edit_company(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION private.company_owner_id(uuid) TO authenticated;

-- Privileged implementation is private and validates both session and owner.
CREATE OR REPLACE FUNCTION private.share_company(
  p_empresa_id uuid,
  p_email text,
  p_permiso text DEFAULT 'lector'
)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
  v_email text := lower(btrim(p_email));
  v_usuario_id uuid;
  v_existed boolean;
BEGIN
  IF (SELECT auth.uid()) IS NULL THEN
    RAISE EXCEPTION 'Debes iniciar sesión para compartir una empresa.';
  END IF;
  IF p_permiso NOT IN ('lector', 'editor') THEN
    RAISE EXCEPTION 'El permiso debe ser lector o editor.';
  END IF;
  IF v_email IS NULL OR v_email = '' THEN
    RAISE EXCEPTION 'Debes indicar un correo electrónico.';
  END IF;
  IF NOT EXISTS (
    SELECT 1 FROM public.empresas e
    WHERE e.id = p_empresa_id AND e.propietario_id = (SELECT auth.uid())
  ) THEN
    RAISE EXCEPTION 'Solo el propietario puede compartir esta empresa.';
  END IF;

  SELECT u.id INTO v_usuario_id
  FROM auth.users u
  WHERE lower(u.email) = v_email
  LIMIT 1;

  IF v_usuario_id IS NULL THEN
    RETURN jsonb_build_object('ok', false, 'message',
      'Usuario no encontrado. Verifica que el correo esté registrado.');
  END IF;
  IF v_usuario_id = (SELECT auth.uid()) THEN
    RETURN jsonb_build_object('ok', false, 'message',
      'No puedes compartir la empresa contigo mismo.');
  END IF;

  SELECT EXISTS (
    SELECT 1 FROM public.empresas_compartidas ec
    WHERE ec.empresa_id = p_empresa_id
      AND ec.usuario_compartido_id = v_usuario_id
  ) INTO v_existed;

  INSERT INTO public.empresas_compartidas (
    empresa_id, usuario_compartido_id, email_compartido, permiso
  ) VALUES (p_empresa_id, v_usuario_id, v_email, p_permiso)
  ON CONFLICT (empresa_id, usuario_compartido_id)
  DO UPDATE SET email_compartido = EXCLUDED.email_compartido,
                permiso = EXCLUDED.permiso;

  RETURN jsonb_build_object(
    'ok', true,
    'message', CASE WHEN v_existed
      THEN 'Permiso actualizado correctamente.'
      ELSE 'Empresa compartida correctamente.'
    END
  );
END;
$$;

REVOKE ALL ON FUNCTION private.share_company(uuid, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION private.share_company(uuid, text, text) TO authenticated;

-- Public RPC is SECURITY INVOKER; it delegates to the protected private function.
CREATE OR REPLACE FUNCTION public.compartir_empresa_segura(
  p_empresa_id uuid,
  p_email text,
  p_permiso text DEFAULT 'lector'
)
RETURNS jsonb
LANGUAGE sql SECURITY INVOKER
SET search_path = ''
AS $$
  SELECT private.share_company(p_empresa_id, p_email, p_permiso);
$$;

REVOKE ALL ON FUNCTION public.compartir_empresa_segura(uuid, text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.compartir_empresa_segura(uuid, text, text) TO authenticated;

-- Enable RLS on every application table in public.
ALTER TABLE public.empresas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.empresas_compartidas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consultores ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.estrategias ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.estrategias_generadas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.foda ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.foda_cruzado ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matrices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matriz_marketing ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.operativizacion ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.perdida_ganancia ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pest ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.proyeccion_financiera ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analisis_costo_beneficio ENABLE ROW LEVEL SECURITY;

-- Remove previous policies so old permissive policies cannot widen access.
DO $$
DECLARE p record;
BEGIN
  FOR p IN
    SELECT schemaname, tablename, policyname
    FROM pg_policies
    WHERE schemaname = 'public'
      AND tablename IN (
        'empresas','empresas_compartidas','consultores','estrategias',
        'estrategias_generadas','foda','foda_cruzado','matrices',
        'matriz_marketing','operativizacion','perdida_ganancia','pest',
        'proyeccion_financiera','analisis_costo_beneficio'
      )
  LOOP
    EXECUTE format('DROP POLICY %I ON %I.%I', p.policyname, p.schemaname, p.tablename);
  END LOOP;
END;
$$;

CREATE POLICY empresas_select ON public.empresas
  FOR SELECT TO authenticated USING (private.can_access_company(id));
CREATE POLICY empresas_insert ON public.empresas
  FOR INSERT TO authenticated WITH CHECK (propietario_id = (SELECT auth.uid()));
CREATE POLICY empresas_update ON public.empresas
  FOR UPDATE TO authenticated
  USING (private.can_edit_company(id))
  WITH CHECK (
    private.can_edit_company(id)
    AND propietario_id = private.company_owner_id(id)
  );
CREATE POLICY empresas_delete ON public.empresas
  FOR DELETE TO authenticated USING (private.is_company_owner(id));

CREATE POLICY empresas_compartidas_select ON public.empresas_compartidas
  FOR SELECT TO authenticated
  USING (usuario_compartido_id = (SELECT auth.uid()) OR private.is_company_owner(empresa_id));
CREATE POLICY empresas_compartidas_insert ON public.empresas_compartidas
  FOR INSERT TO authenticated WITH CHECK (private.is_company_owner(empresa_id));
CREATE POLICY empresas_compartidas_update ON public.empresas_compartidas
  FOR UPDATE TO authenticated
  USING (private.is_company_owner(empresa_id))
  WITH CHECK (private.is_company_owner(empresa_id));
CREATE POLICY empresas_compartidas_delete ON public.empresas_compartidas
  FOR DELETE TO authenticated USING (private.is_company_owner(empresa_id));

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    'estrategias','estrategias_generadas','foda','foda_cruzado','matrices',
    'matriz_marketing','operativizacion','perdida_ganancia','pest',
    'proyeccion_financiera','analisis_costo_beneficio'
  ] LOOP
    EXECUTE format(
      'CREATE POLICY %I ON public.%I FOR SELECT TO authenticated USING (private.can_access_company(empresa_id))',
      t || '_select', t);
    EXECUTE format(
      'CREATE POLICY %I ON public.%I FOR INSERT TO authenticated WITH CHECK (private.can_edit_company(empresa_id))',
      t || '_insert', t);
    EXECUTE format(
      'CREATE POLICY %I ON public.%I FOR UPDATE TO authenticated USING (private.can_edit_company(empresa_id)) WITH CHECK (private.can_edit_company(empresa_id))',
      t || '_update', t);
    EXECUTE format(
      'CREATE POLICY %I ON public.%I FOR DELETE TO authenticated USING (private.can_edit_company(empresa_id))',
      t || '_delete', t);
  END LOOP;
END;
$$;

CREATE POLICY consultores_select ON public.consultores
  FOR SELECT TO authenticated USING (id = (SELECT auth.uid()));
CREATE POLICY consultores_update ON public.consultores
  FOR UPDATE TO authenticated
  USING (id = (SELECT auth.uid()))
  WITH CHECK (id = (SELECT auth.uid()));

-- Remove broad table access and grant only required authenticated operations.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM anon, PUBLIC, authenticated;

GRANT SELECT, INSERT, UPDATE, DELETE ON
  public.empresas, public.empresas_compartidas, public.estrategias,
  public.estrategias_generadas, public.foda, public.foda_cruzado,
  public.matrices, public.matriz_marketing, public.operativizacion,
  public.perdida_ganancia, public.pest, public.proyeccion_financiera,
  public.analisis_costo_beneficio
TO authenticated;
GRANT SELECT, UPDATE ON public.consultores TO authenticated;

-- Retire legacy SECURITY DEFINER functions from the API roles.
REVOKE ALL ON FUNCTION public.es_propietario_empresa(uuid) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.get_mis_empresas_compartidas() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.get_user_id_by_email(text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;

-- Future objects created by postgres in public start closed by default.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON TABLES FROM anon, authenticated, PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON SEQUENCES FROM anon, authenticated, PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE EXECUTE ON FUNCTIONS FROM anon, authenticated, PUBLIC;


-- El borrado de una empresa es exclusivo de su propietario.
-- Las 12 claves foráneas verificadas aplican ON DELETE CASCADE.
CREATE OR REPLACE FUNCTION public.eliminar_empresa_completa(p_empresa_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  v_empresa_id uuid;
BEGIN
  IF (SELECT auth.uid()) IS NULL THEN
    RAISE EXCEPTION 'Debes iniciar sesión para eliminar una empresa.';
  END IF;

  DELETE FROM public.empresas
  WHERE id = p_empresa_id
    AND propietario_id = (SELECT auth.uid())
  RETURNING id INTO v_empresa_id;

  IF v_empresa_id IS NULL THEN
    RAISE EXCEPTION 'No se encontró la empresa o no tienes permiso para eliminarla.';
  END IF;

  RETURN jsonb_build_object('eliminada', true, 'empresa_id', v_empresa_id);
END;
$$;

REVOKE ALL ON FUNCTION public.eliminar_empresa_completa(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.eliminar_empresa_completa(uuid) TO authenticated;
