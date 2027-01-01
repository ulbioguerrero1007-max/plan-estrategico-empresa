import shutil
import subprocess
import sys
import tempfile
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
import ui.director_widget as dw  # noqa: E402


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
                self.payload = {}

            def update(self, payload):
                self.payload = payload
                ops.append(("update", self.name, payload))
                return self

            def insert(self, payload):
                self.payload = payload
                ops.append(("insert", self.name, payload))
                return self

            def eq(self, *a):
                return self

            def select(self, *a):
                return self

            def single(self):
                return self

            def execute(self):
                if self.name == "empresas":
                    data = {"id": 1, **self.payload}
                else:
                    data = dict(self.payload)
                return types.SimpleNamespace(data=data)

        ua.supabase = types.SimpleNamespace(table=lambda n: FakeTable(n))

        msg1 = ua._aplicar_accion_aprobada(
            1, {"tipo": "actualizar_cultura", "datos": {"mision": "Misión clara"}}, puede_editar=True
        )
        self.assertIn("actualizada", msg1)

        msg2 = ua._aplicar_accion_aprobada(
            1, {"tipo": "agregar_estrategia", "datos": {"cuadrante": "DA", "estrategia": "Reducir merma"}}, puede_editar=True
        )
        self.assertIn("DA", msg2)
        self.assertEqual(len(ops), 2)

    def test_accion_rechazada_sin_permiso_de_edicion(self):
        with self.assertRaises(PermissionError):
            ua._aplicar_accion_aprobada(
                1,
                {"tipo": "actualizar_cultura", "datos": {"mision": "Cambio"}},
                puede_editar=False,
            )

    def test_accion_rechaza_cuadrante_invalido(self):
        ua.supabase = types.SimpleNamespace(table=lambda n: self.fail("No debe escribir"))
        with self.assertRaisesRegex(ValueError, "cuadrante"):
            ua._aplicar_accion_aprobada(
                1,
                {"tipo": "agregar_estrategia", "datos": {
                    "cuadrante": "XX", "estrategia": "Propuesta"
                }},
                puede_editar=True,
            )

    def test_aplicar_accion_tipo_invalido(self):
        with self.assertRaises(ValueError):
            ua._aplicar_accion_aprobada(1, {"tipo": "borrar_todo", "datos": {}}, puede_editar=True)


    def test_contexto_del_chat_se_aisla_por_usuario_empresa_y_pantalla(self):
        base = ua._scope_key("user-1", "company-1", "diagnostico", "chat")
        self.assertEqual(
            base, ua._scope_key("user-1", "company-1", "diagnostico", "chat")
        )
        self.assertNotEqual(
            base, ua._scope_key("user-2", "company-1", "diagnostico", "chat")
        )
        self.assertNotEqual(
            base, ua._scope_key("user-1", "company-2", "diagnostico", "chat")
        )
        self.assertNotEqual(
            base, ua._scope_key("user-1", "company-1", "finanzas", "chat")
        )

    def test_clave_de_posicion_es_compartida_entre_pantallas_de_una_empresa(self):
        position_a = ua._scope_key("user-1", "company-1", "global", "position")
        position_b = ua._scope_key("user-1", "company-1", "global", "position")
        other_user = ua._scope_key("user-2", "company-1", "global", "position")
        self.assertEqual(position_a, position_b)
        self.assertNotEqual(position_a, other_user)


    def test_recomendaciones_atendidas_no_se_repiten_con_la_misma_evidencia(self):
        import hashlib
        import json
        item = {"id": "activities_without_owner", "titulo": "Asignar responsables", "evidencia": "2 actividades sin responsable"}
        fingerprint = hashlib.sha256(json.dumps(
            [item["id"], item["titulo"], item["evidencia"]], ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        history = [{"huella": fingerprint, "estado": "atendida"}]
        self.assertEqual(ua._filtrar_recomendaciones_atendidas([item], history), [])

    def test_recomendacion_vuelve_a_mostrarse_si_cambia_la_evidencia(self):
        item = {"id": "activities_without_owner", "titulo": "Asignar responsables", "evidencia": "3 actividades sin responsable"}
        history = [{"huella": "huella-anterior", "estado": "atendida"}]
        self.assertEqual(ua._filtrar_recomendaciones_atendidas([item], history), [item])

    def test_recomendaciones_no_interrumpen_la_interfaz_si_falla_el_motor(self):
        original = ua.detectar_observaciones
        try:
            ua.detectar_observaciones = lambda context: (_ for _ in ()).throw(
                RuntimeError("fallo de lectura")
            )
            self.assertEqual(ua._get_recommendations({}), [])
        finally:
            ua.detectar_observaciones = original


    def test_accion_no_se_reporta_exitosa_si_supabase_devuelve_otros_datos(self):
        class FakeQuery:
            def update(self, payload):
                return self

            def eq(self, *args):
                return self

            def select(self, *args):
                return self

            def single(self):
                return self

            def execute(self):
                return types.SimpleNamespace(data={"id": 1, "mision": "Valor anterior"})

        ua.supabase = types.SimpleNamespace(table=lambda name: FakeQuery())
        with self.assertRaisesRegex(RuntimeError, "no confirmó la persistencia"):
            ua._aplicar_accion_aprobada(
                1,
                {"tipo": "actualizar_cultura", "datos": {"mision": "Nueva misión"}},
                puede_editar=True,
            )

    def test_componente_v2_registra_estados_y_eventos(self):
        class FakeV2:
            def __init__(self):
                self.registration = None
                self.mount_args = None

            def component(self, name, **kwargs):
                self.registration = (name, kwargs)

                def mount(**mount_args):
                    self.mount_args = mount_args
                    default = mount_args.get("default", {})
                    return types.SimpleNamespace(
                        open=default.get("open"),
                        position=default.get("position"),
                        send=None,
                        approve=None,
                        reject=None,
                        clear=None,
                        dismiss=None,
                    )

                return mount

        fake_v2 = FakeV2()
        sys.modules["streamlit"].components = types.SimpleNamespace(v2=fake_v2)
        dw._DIRECTOR_COMPONENT = None
        result = dw.render_director_component(
            {"open": False, "position": None, "messages": []},
            key="test_director_component",
        )

        self.assertFalse(result.open)
        self.assertEqual(fake_v2.registration[0], "estratega_pro.director_virtual")
        self.assertTrue(fake_v2.registration[1]["isolate_styles"])
        self.assertEqual(fake_v2.mount_args["width"], "stretch")
        self.assertEqual(fake_v2.mount_args["height"], 1)
        for event in ("open", "position", "send", "approve", "reject", "clear", "dismiss"):
            self.assertIn(f"on_{event}_change", fake_v2.mount_args)
        self.assertIn('setTriggerValue("send",{request_id:requestId,prompt:value})', dw.JS)
        self.assertIn('setStateValue("position",pos)', dw.JS)
        self.assertIn("suppressOrbClick", dw.JS)
        self.assertIn("aria-expanded", dw.HTML)
        self.assertIn("focus-visible", dw.CSS)
        self.assertIn("prefers-reduced-motion", dw.CSS)
        self.assertIn('e.key==="Escape"', dw.JS)
        self.assertIn("messages.scrollTop=messages.scrollHeight", dw.JS)
        self.assertNotIn("supabase", dw.JS.lower())
        dw._DIRECTOR_COMPONENT = None


    def test_javascript_del_componente_tiene_sintaxis_valida(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js no está disponible en este entorno.")
        with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", encoding="utf-8") as js_file:
            js_file.write(dw.JS)
            js_file.flush()
            result = subprocess.run(
                [node, "--check", js_file.name],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
