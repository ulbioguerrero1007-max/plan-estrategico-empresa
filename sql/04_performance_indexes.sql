-- Índices para claves foráneas y filtros frecuentes por empresa/usuario.
-- Se crean después de comprobar los hallazgos del Database Linter.
CREATE INDEX IF NOT EXISTS idx_empresas_propietario_id
  ON public.empresas (propietario_id);
CREATE INDEX IF NOT EXISTS idx_empresas_compartidas_usuario_id
  ON public.empresas_compartidas (usuario_compartido_id);
CREATE INDEX IF NOT EXISTS idx_estrategias_empresa_id
  ON public.estrategias (empresa_id);
CREATE INDEX IF NOT EXISTS idx_estrategias_generadas_empresa_id
  ON public.estrategias_generadas (empresa_id);
CREATE INDEX IF NOT EXISTS idx_foda_cruzado_empresa_id
  ON public.foda_cruzado (empresa_id);
CREATE INDEX IF NOT EXISTS idx_foda_empresa_id
  ON public.foda (empresa_id);
CREATE INDEX IF NOT EXISTS idx_matrices_empresa_id
  ON public.matrices (empresa_id);
CREATE INDEX IF NOT EXISTS idx_matriz_marketing_empresa_id
  ON public.matriz_marketing (empresa_id);
CREATE INDEX IF NOT EXISTS idx_pest_empresa_id
  ON public.pest (empresa_id);

-- Hallazgo de Supabase Database Linter: clave foránea sin índice de cobertura.
CREATE INDEX IF NOT EXISTS idx_director_historial_usuario_id
  ON public.director_historial (usuario_id);
