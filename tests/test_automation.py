import sys
import types
import unittest


class MiniSeries:
    def __init__(self, data):
        self._data = list(data)

    def dropna(self):
        return MiniSeries([x for x in self._data if x is not None])

    def astype(self, _):
        return self

    @property
    def str(self):
        return self

    def upper(self):
        return [str(x).upper() for x in self._data]

    def fillna(self, val):
        return MiniSeries([val if x is None else x for x in self._data])

    def sum(self):
        return sum(float(x or 0) for x in self._data)


class MiniRow(dict):
    pass


class MiniDF:
    def __init__(self, rows=None):
        self._rows = [MiniRow(r) for r in (rows or [])]

    @property
    def empty(self):
        return len(self._rows) == 0

    def __getitem__(self, key):
        return MiniSeries([r.get(key) for r in self._rows])

    def get(self, key, default=None):
        return MiniSeries([r.get(key, default) for r in self._rows])

    @property
    def iloc(self):
        return self._rows


def _install_mocks():
    pd_mock = types.ModuleType("pandas")
    pd_mock.DataFrame = MiniDF
    pd_mock.to_numeric = lambda s, errors="coerce": s
    sys.modules["pandas"] = pd_mock

    for mod in ["streamlit", "supabase"]:
        sys.modules[mod] = types.ModuleType(mod)
    sys.modules["supabase"].create_client = lambda *a: None
    sys.modules["supabase"].Client = object
    sys.modules["streamlit"].secrets = {}
    sys.modules["streamlit"].session_state = {}

    foda_mock = types.ModuleType("utils.foda_utils")
    foda_mock.analizar_foda_peso = lambda df: (df, None, "FO Ofensiva (F+O)", None)
    sys.modules["utils.foda_utils"] = foda_mock


_install_mocks()

import services.automation_service as auto  # noqa: E402


class TestAutomationService(unittest.TestCase):
    def test_detecta_presupuesto_mayor_a_utilidad_y_cmi_faltante(self):
        tables = {
            "foda_cruzado": MiniDF([{"cuadrante": "FO", "impacto": 4}]),
            "estrategias_generadas": MiniDF([{"cuadrante": "FO", "estrategia": "E1"}]),
            "operativizacion": MiniDF([{"costo": 50000}]),
            "perdida_ganancia": MiniDF([{"utilidad_neta": 20000}]),
            "analisis_costo_beneficio": MiniDF([]),
        }
        auto.get_datos_tabla = lambda t, eid, tipo_matriz_filter=None: tables.get(t, MiniDF())
        score, alertas = auto.auditar_coherencia_plan(1, empresa_data={"analisis_cmi": ""})

        self.assertLess(score, 80)
        modulos = [a["modulo"] for a in alertas]
        self.assertIn("Estrategia → CMI", modulos)
        self.assertIn("Operativización → Finanzas", modulos)

    def test_costos_cero_no_generan_alerta_ni_penalizacion(self):
        tables = {
            "foda_cruzado": MiniDF([{"cuadrante": "FO", "impacto": 4}]),
            "estrategias_generadas": MiniDF(
                [{"cuadrante": c} for c in ("FO", "FA", "DO", "DA")]
            ),
            "operativizacion": MiniDF(
                [{"costo": 0} for _ in range(60)]
            ),
            "perdida_ganancia": MiniDF([{"utilidad_neta": 25000}]),
            "analisis_costo_beneficio": MiniDF([{"vpn": 10000}]),
        }
        auto.get_datos_tabla = lambda t, eid, tipo_matriz_filter=None: tables.get(t, MiniDF())
        score, alertas = auto.auditar_coherencia_plan(
            1, empresa_data={"analisis_cmi": "ok"}
        )

        self.assertEqual(score, 100)
        self.assertNotIn(
            "Presupuesto Operativo",
            [alerta["modulo"] for alerta in alertas],
        )

    def test_plan_coherente_obtiene_100(self):
        tables = {
            "foda_cruzado": MiniDF([{"cuadrante": "FO", "impacto": 4}]),
            "estrategias_generadas": MiniDF(
                [{"cuadrante": c} for c in ("FO", "FA", "DO", "DA")]
            ),
            "operativizacion": MiniDF([{"costo": 5000}]),
            "perdida_ganancia": MiniDF([{"utilidad_neta": 25000}]),
            "analisis_costo_beneficio": MiniDF([{"vpn": 10000}]),
        }
        auto.get_datos_tabla = lambda t, eid, tipo_matriz_filter=None: tables.get(t, MiniDF())
        score, alertas = auto.auditar_coherencia_plan(1, empresa_data={"analisis_cmi": "ok"})

        self.assertEqual(score, 100)
        self.assertEqual(alertas[0]["nivel"], "success")


if __name__ == "__main__":
    unittest.main()
