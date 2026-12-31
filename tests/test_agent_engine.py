import unittest

from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones
from agent.executive_diagnosis import construir_diagnostico_ejecutivo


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

    def test_detecta_plazos_vacios_solo_si_existe_columna(self):
        context = {
            "page_key": "operativizacion",
            "datos_pantalla": {
                "operativizacion": {
                    "registros": 2,
                    "muestra": [
                        {"descripcion_actividad": "Comprar insumos", "plazo": ""},
                        {"descripcion_actividad": "Instalar equipo", "plazo": "30 días"},
                    ],
                }
            },
        }
        findings = detectar_observaciones(context)
        self.assertIn("activities_without_deadline", [x["id"] for x in findings])

    def test_detecta_brechas_financieras_si_hay_costos_positivos(self):
        context = {
            "page_key": "operativizacion",
            "datos_pantalla": {
                "operativizacion": {
                    "registros": 1,
                    "muestra": [{"descripcion_actividad": "Implementar", "costo": 250}],
                },
                "perdida_ganancia": {"registros": 0, "muestra": []},
                "analisis_costo_beneficio": {"registros": 0, "muestra": []},
            },
        }
        findings = detectar_observaciones(context)
        ids = [x["id"] for x in findings]
        self.assertIn("budget_without_pyg", ids)
        self.assertIn("budget_without_cost_benefit", ids)

    def test_costo_cero_no_se_interpreta_como_falta_o_error(self):
        context = {
            "page_key": "operativizacion",
            "datos_pantalla": {
                "operativizacion": {
                    "registros": 1,
                    "muestra": [{"descripcion_actividad": "Actividad sin costo asignado", "costo": 0}],
                },
                "perdida_ganancia": {"registros": 0, "muestra": []},
                "analisis_costo_beneficio": {"registros": 0, "muestra": []},
            },
        }
        findings = detectar_observaciones(context)
        ids = [x["id"] for x in findings]
        self.assertNotIn("budget_without_pyg", ids)
        self.assertNotIn("budget_without_cost_benefit", ids)

    def test_recomendaciones_de_nuevos_hallazgos_son_especificas(self):
        findings = [
            {"id": "activities_without_deadline", "modulo": "Ejecución", "evidencia": "2 actividades sin plazo"},
            {"id": "budget_without_pyg", "modulo": "Finanzas", "evidencia": "Costos positivos; P&G vacío"},
            {"id": "budget_without_cost_benefit", "modulo": "Finanzas", "evidencia": "Costos positivos; C-B vacío"},
        ]
        recommendations = generar_recomendaciones(findings)
        self.assertIn("plazo", recommendations[0]["recomendacion"].lower())
        self.assertIn("pérdidas y ganancias", recommendations[1]["recomendacion"].lower())
        self.assertIn("costo-beneficio", recommendations[2]["recomendacion"].lower())

    def test_prioriza_incluye_etapa_confianza_y_criterio(self):
        findings = priorizar_observaciones([{
            "id": "activities_without_deadline",
            "impacto": 3,
            "urgencia": 3,
            "severidad": "media",
            "evidencia": "2 de 6 actividades revisadas en la muestra.",
        }], page_key="operativizacion")
        item = findings[0]
        self.assertEqual(item["etapa_estrategica"], "Ejecución")
        self.assertEqual(item["confianza_evidencia"], "media")
        self.assertIn("Impacto 3/5", item["criterio_prioridad"])
        self.assertEqual(item["pantalla_origen"], "operativizacion")

    def test_elimina_hallazgos_duplicados_y_conserva_evidencias(self):
        findings = priorizar_observaciones([
            {"id": "activities_without_owner", "impacto": 2, "urgencia": 2,
             "severidad": "baja", "evidencia": "2 actividades sin responsable."},
            {"id": "activities_without_owner", "impacto": 4, "urgencia": 3,
             "severidad": "media", "evidencia": "Muestra de 6 actividades."},
        ])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["impacto"], 4)
        self.assertIn("2 actividades sin responsable.", findings[0]["evidencia"])
        self.assertIn("Muestra de 6 actividades.", findings[0]["evidencia"])

    def test_confianza_baja_si_no_hay_datos_disponibles(self):
        findings = priorizar_observaciones([{
            "id": "unknown_finding", "evidencia": "Tabla no disponible",
        }])
        self.assertEqual(findings[0]["confianza_evidencia"], "baja")


    def test_detecta_estrategias_sin_vinculo_operativo_con_muestras_completas(self):
        context = {
            "page_key": "centro",
            "datos_pantalla": {
                "estrategias_generadas": {"registros": 2, "muestra": [
                    {"id": "s1", "estrategia": "Aumentar ventas"},
                    {"id": "s2", "estrategia": "Reducir costos"},
                ]},
                "operativizacion": {"registros": 1, "muestra": [
                    {"estrategia_id": "s1", "descripcion_actividad": "Campaña"},
                ]},
            },
        }
        findings = detectar_observaciones(context)
        item = next(x for x in findings if x["id"] == "strategies_without_linked_execution")
        self.assertIn("1 de 2", item["detalle"])

    def test_no_infiere_vinculos_con_muestras_limitadas(self):
        context = {
            "page_key": "centro",
            "datos_pantalla": {
                "estrategias_generadas": {"registros": 12, "muestra": [{"id": "s1"}], "muestra_limitada": True},
                "operativizacion": {"registros": 20, "muestra": [{"estrategia_id": "s1"}], "muestra_limitada": True},
            },
        }
        findings = detectar_observaciones(context)
        self.assertNotIn("strategies_without_linked_execution", [x["id"] for x in findings])

    def test_detecta_estrategias_ausentes_del_cmi(self):
        context = {
            "page_key": "centro",
            "datos_empresa": {"analisis_cmi": "Estrategia|Perspectiva|KPIs\nAumentar ventas|Cliente|Retención"},
            "datos_pantalla": {"estrategias_generadas": {"registros": 2, "muestra": [
                {"id": "s1", "estrategia": "Aumentar ventas"},
                {"id": "s2", "estrategia": "Reducir costos"},
            ]}},
        }
        findings = detectar_observaciones(context)
        item = next(x for x in findings if x["id"] == "strategies_without_cmi_link")
        self.assertIn("1 de 2", item["detalle"])

    def test_detecta_filas_cmi_sin_kpi(self):
        context = {
            "page_key": "cmi",
            "datos_empresa": {"analisis_cmi": "Estrategia|Perspectiva|KPIs\nA|Cliente|\nB|Financiera|Margen"},
            "datos_pantalla": {"estrategias_generadas": {"registros": 1, "muestra": [{"id": "s1", "estrategia": "A"}]}},
        }
        findings = detectar_observaciones(context)
        self.assertIn("cmi_rows_without_kpi", [x["id"] for x in findings])


    def test_diagnostico_ejecutivo_prioriza_y_explica_evidencia(self):
        context = {
            "page_key": "centro",
            "modulo": "Centro Estratégico",
            "datos_pantalla": {
                "estrategias_generadas": {"registros": 2, "muestra": []},
                "operativizacion": {"registros": 0, "muestra": []},
            },
        }
        result = construir_diagnostico_ejecutivo(context, avance=45)
        self.assertEqual(result["estado"], "Requiere atención prioritaria")
        self.assertIn("TRES PRIORIDADES RECOMENDADAS", result["texto"])
        self.assertIn("45%", result["texto"])
        self.assertGreaterEqual(result["hallazgos"], 1)

    def test_diagnostico_no_califica_como_sano_si_no_hay_datos(self):
        result = construir_diagnostico_ejecutivo({"page_key": "centro", "datos_pantalla": {}})
        self.assertIn("insuficiente", result["texto"].lower())
        self.assertNotEqual(result["estado"], "Sin brechas detectadas en los datos revisados")

    def test_diagnostico_declara_muestras_limitadas(self):
        context = {
            "page_key": "centro",
            "datos_pantalla": {
                "operativizacion": {"registros": 12, "muestra": [{"actividad": "A"}], "muestra_limitada": True},
            },
        }
        result = construir_diagnostico_ejecutivo(context)
        self.assertTrue(result["muestras_limitadas"])
        self.assertIn("Limitación", result["texto"])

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
