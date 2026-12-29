import sys
import types
import unittest


def _install_mocks():
    for mod in ["streamlit", "pandas", "supabase"]:
        sys.modules[mod] = types.ModuleType(mod)
    sys.modules["supabase"].create_client = lambda *a: None
    sys.modules["supabase"].Client = object
    sys.modules["streamlit"].secrets = {}
    sys.modules["streamlit"].session_state = {}


_install_mocks()

import services.supabase_service as ss  # noqa: E402


class TestSupabaseSafety(unittest.TestCase):
    def test_reemplazar_filas_seguro_restaura_en_fallo(self):
        store = [{"id": 1, "empresa_id": 99, "factor": "Original"}]
        fail_first = [True]

        class FakeQuery:
            def __init__(self, op):
                self.op = op

            def select(self, *a):
                return self

            def delete(self):
                return FakeQuery("delete")

            def insert(self, rows):
                if fail_first[0]:
                    fail_first[0] = False
                    raise RuntimeError("Fallo simulado de red")
                store.extend(rows)
                return self

            def eq(self, *a):
                return self

            def execute(self):
                if self.op == "delete":
                    store.clear()
                return types.SimpleNamespace(data=list(store))

        ss.supabase = types.SimpleNamespace(table=lambda _: FakeQuery("select"))

        with self.assertRaises(RuntimeError):
            ss.reemplazar_filas_seguro("matrices", 99, [{"empresa_id": 99, "factor": "Nuevo"}])

        self.assertEqual(len(store), 1)
        self.assertEqual(store[0]["factor"], "Original")

    def test_eliminar_empresa_segura_usa_fallback_si_no_hay_rpc(self):
        deleted_tables = []

        class FakeDelQuery:
            def __init__(self, t):
                self.t = t

            def delete(self):
                return self

            def eq(self, *a):
                return self

            def execute(self):
                deleted_tables.append(self.t)
                return types.SimpleNamespace(data=[])

        class FakeClient:
            def rpc(self, *a):
                raise RuntimeError("RPC not found")

            def table(self, name):
                return FakeDelQuery(name)

        ss.supabase = FakeClient()
        self.assertTrue(ss.eliminar_empresa_segura(42))
        self.assertIn("empresas", deleted_tables)
        self.assertIn("operativizacion", deleted_tables)


if __name__ == "__main__":
    unittest.main()
