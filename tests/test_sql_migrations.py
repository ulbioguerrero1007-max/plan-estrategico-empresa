from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"


class TestSqlMigrationContracts(unittest.TestCase):
    def test_atomic_replacement_keeps_json_values_and_database_defaults(self):
        source = (SQL / "03_operaciones_atomicas.sql").read_text(encoding="utf-8")
        self.assertIn("SECURITY INVOKER", source)
        self.assertIn("AND (v_fila ? a.attname)", source)
        self.assertIn("jsonb_populate_record(NULL::public.%I, $1)", source)
        self.assertNotIn("AND d.oid IS NULL", source)
        self.assertIn("'matriz_marketing', 'estrategias_generadas'", source)

    def test_kpi_migration_enables_rls_and_limits_writes_to_editors(self):
        source = (SQL / "06_seguimiento_kpi.sql").read_text(encoding="utf-8")
        self.assertIn("ALTER TABLE public.seguimiento_kpi ENABLE ROW LEVEL SECURITY", source)
        self.assertIn("private.can_access_company(empresa_id)", source)
        self.assertIn("private.can_edit_company(empresa_id)", source)
        self.assertIn("updated_by = (SELECT auth.uid())", source)
        self.assertIn("UNIQUE (empresa_id, estrategia, indicador)", source)

    def test_kpi_updated_by_foreign_key_has_an_index(self):
        source = (SQL / "06_seguimiento_kpi.sql").read_text(encoding="utf-8")
        self.assertIn("idx_seguimiento_kpi_updated_by", source)
        self.assertIn("ON public.seguimiento_kpi (updated_by)", source)

    def test_director_history_foreign_key_has_an_index(self):
        source = (SQL / "04_performance_indexes.sql").read_text(encoding="utf-8")
        self.assertIn("idx_director_historial_usuario_id", source)
        self.assertIn("ON public.director_historial (usuario_id)", source)


if __name__ == "__main__":
    unittest.main()
