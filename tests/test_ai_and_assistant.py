import sys
import types
import unittest


def _install_mocks():
    st_mock = types.ModuleType("streamlit")
    st_mock.dialog = lambda *a, **k: (lambda fn: fn)
    st_mock.session_state = {}
    st_mock.secrets = {}
    sys.modules["streamlit"] = st_mock

    for mod in ["google", "google.genai", "google.genai.types", "pandas", "supabase"]:
        sys.modules[mod] = types.ModuleType(mod)
    sys.modules["google"].genai = sys.modules["google.genai"]
    sys.modules["google.genai"].types = sys.modules["google.genai.types"]
    sys.modules["supabase"].create_client = lambda *a: None
    sys.modules["supabase"].Client = object


_install_mocks()

from services.ai_service import _extraer_json_de_respuesta  # noqa: E402
import ui.assistant as ua  # noqa: E402


class TestAIAndAssistant(unittest.TestCase):
    def test_extraer_json_limpio_y_markdown(self):
        self.assertEqual(_extraer_json_de_respuesta('[{"cuadrante": "FO"}]'), [{"cuadrante": "FO"}])
        self.assertEqual(
            _extraer_json_de_respuesta('```json\n{"respuesta": "ok"}\n```'),
            {"respuesta": "ok"},
        )
        self.assertIsNone(_extraer_json_de_respuesta("texto sin json"))

    def test_aplicar_accion_aprobada_cultura_y_estrategia(self):
        ops = []

        class FakeTable:
            def __init__(self, name):
                self.name = name

            def update(self, payload):
                ops.append(("update", self.name, payload))
                return self

            def insert(self, payload):
                ops.append(("insert", self.name, payload))
                return self

            def eq(self, *a):
                return self

            def execute(self):
                return types.SimpleNamespace(data=[])

        ua.supabase = types.SimpleNamespace(table=lambda n: FakeTable(n))

        msg1 = ua._aplicar_accion_aprobada(
            1, {"tipo": "actualizar_cultura", "datos": {"mision": "Misión clara"}}
        )
        self.assertIn("actualizada", msg1)

        msg2 = ua._aplicar_accion_aprobada(
            1, {"tipo": "agregar_estrategia", "datos": {"cuadrante": "DA", "estrategia": "Reducir merma"}}
        )
        self.assertIn("DA", msg2)
        self.assertEqual(len(ops), 2)

    def test_aplicar_accion_tipo_invalido(self):
        with self.assertRaises(ValueError):
            ua._aplicar_accion_aprobada(1, {"tipo": "borrar_todo", "datos": {}})


if __name__ == "__main__":
    unittest.main()
