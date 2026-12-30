import unittest

from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones


class TestDirectorEngine(unittest.TestCase):
    def test_detecta_estrategias_sin_operativizacion(self):
        context = {
            "page_key": "centro",
            "datos_empresa": {"mision": "M", "vision": "V"},
            "datos_pantalla": {
                "estrategias_generadas": {"registros": 12, "muestra": []},
                "operativizacion": {"registros": 0, "muestra": []},
            },
        }
        findings = detectar_observaciones(context)
        self.assertIn("strategies_without_execution", [x["id"] for x in findings])

    def test_no_inventa_faltantes_de_responsable_si_no_hay_columna(self):
        context = {
            "page_key": "operativizacion",
            "datos_pantalla": {
                "operativizacion": {
                    "registros": 60,
                    "muestra": [{"actividad": "Revisar inventario", "costo": 0}],
                }
            },
        }
        findings = detectar_observaciones(context)
        self.assertNotIn("activities_without_owner", [x["id"] for x in findings])

    def test_detecta_responsable_vacio_cuando_columna_existe(self):
        context = {
            "page_key": "operativizacion",
            "datos_pantalla": {
                "operativizacion": {
                    "registros": 1,
                    "muestra": [{"actividad": "Revisar inventario", "responsable": ""}],
                }
            },
        }
        findings = detectar_observaciones(context)
        self.assertIn("activities_without_owner", [x["id"] for x in findings])

    def test_prioriza_por_impacto_y_urgencia(self):
        findings = priorizar_observaciones([
            {"id": "baja", "impacto": 1, "urgencia": 1, "severidad": "baja"},
            {"id": "alta", "impacto": 5, "urgencia": 5, "severidad": "alta"},
        ])
        self.assertEqual(findings[0]["id"], "alta")
        self.assertGreater(findings[0]["prioridad"], findings[1]["prioridad"])

    def test_recomendacion_incluye_accion_y_evidencia(self):
        result = generar_recomendaciones([{
            "id": "strategies_without_cmi",
            "modulo": "CMI e Indicadores",
            "evidencia": "12 estrategias; CMI vacío",
            "titulo": "Definir medición",
            "detalle": "Falta el CMI.",
        }])
        self.assertIn("indicadores", result[0]["recomendacion"].lower())
        self.assertIn("evidencia", result[0]["explicacion"].lower())


if __name__ == "__main__":
    unittest.main()
