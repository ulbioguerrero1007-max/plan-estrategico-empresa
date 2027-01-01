import unittest

from agent.work_memory import (
    procesar_comando_memoria,
    relacionar_memoria_diagnostico,
    evaluar_evidencia_operativa,
)


class WorkMemoryTests(unittest.TestCase):
    def test_save_explicit_objective(self):
        answer, memory = procesar_comando_memoria(
            "guardar objetivo: Mejorar la rentabilidad", []
        )
        self.assertIn("guardado en esta sesión", answer)
        self.assertEqual(memory[0]["tipo"], "objetivo")
        self.assertEqual(memory[0]["text"], "Mejorar la rentabilidad")
        self.assertEqual(memory[0]["origen"], "declarado_por_usuario")

    def test_save_decision_with_accent(self):
        answer, memory = procesar_comando_memoria("registrar decisión: Revisar costos", [])
        self.assertIn("DECISIÓN DECLARADA", answer.upper())
        self.assertEqual(memory[0]["tipo"], "decision")

    def test_save_pending_and_limit_text(self):
        answer, memory = procesar_comando_memoria("guardar pendiente: " + ("x" * 501), [])
        self.assertIn("supera el límite", answer)
        self.assertEqual(memory, [])

    def test_clear_all_session_memory(self):
        initial = [{"id": "ABC123", "tipo": "pendiente", "text": "Validar indicadores"}]
        answer, memory = procesar_comando_memoria("limpiar memoria", initial)
        self.assertIn("limpiado", answer)
        self.assertEqual(memory, [])

    def test_list_empty_memory(self):
        answer, memory = procesar_comando_memoria("ver memoria", [])
        self.assertIn("Todavía no hay", answer)
        self.assertEqual(memory, [])

    def test_remove_by_session_code(self):
        initial = [{"id": "ABC123", "tipo": "pendiente", "text": "Validar indicadores"}]
        answer, memory = procesar_comando_memoria("cerrar memoria: ABC123", initial)
        self.assertIn("retirado", answer)
        self.assertEqual(memory, [])

    def test_relates_memory_to_finding_by_shared_terms(self):
        memory = [{
            "id": "ABC123", "tipo": "pendiente",
            "text": "Validar indicadores de rentabilidad y margen",
        }]
        findings = [{
            "id": "cmi_rows_without_kpi",
            "titulo": "Completar indicadores de rentabilidad",
            "modulo": "CMI",
            "evidencia": "Falta KPI para margen neto",
        }]
        relations = relacionar_memoria_diagnostico(memory, findings)
        self.assertEqual(relations[0]["estado"], "coincidencia_textual")
        self.assertIn("rentabilidad", relations[0]["coincidencias"][0]["terminos"])

    def test_keeps_memory_without_textual_match(self):
        memory = [{"id": "DEF456", "tipo": "objetivo", "text": "Capacitar equipo comercial"}]
        findings = [{"id": "finance", "titulo": "Revisar flujo de caja", "evidencia": "Caja mensual"}]
        relations = relacionar_memoria_diagnostico(memory, findings)
        self.assertEqual(relations[0]["estado"], "sin_coincidencia_textual")
        self.assertEqual(relations[0]["coincidencias"], [])

    def test_activity_link_and_progress_status(self):
        _, memory = procesar_comando_memoria("guardar objetivo: Mejorar ventas", [])
        item_id = memory[0]["id"]
        answer, updated = procesar_comando_memoria(
            f"vincular memoria: {item_id} a actividad: Revisar cartera comercial", memory
        )
        self.assertIn("no confirma ejecución", answer)
        self.assertEqual(updated[0]["estado_seguimiento"], "en_progreso")
        self.assertEqual(updated[0]["actividades_vinculadas"], ["Revisar cartera comercial"])

    def test_user_declared_closure_is_not_verified(self):
        _, memory = procesar_comando_memoria("guardar pendiente: Revisar indicadores", [])
        item_id = memory[0]["id"]
        answer, updated = procesar_comando_memoria(f"marcar atendido: {item_id}", memory)
        self.assertIn("no se considera verificado", answer)
        self.assertEqual(updated[0]["estado_seguimiento"], "cierre_declarado")

    def test_tracking_summary_explains_declared_status(self):
        _, memory = procesar_comando_memoria("guardar pendiente: Revisar costos", [])
        item_id = memory[0]["id"]
        _, memory = procesar_comando_memoria(f"marcar atendido: {item_id}", memory)
        answer, _ = procesar_comando_memoria("ver seguimiento", memory)
        self.assertIn("Cierre declarado por el usuario", answer)
        self.assertIn("no verificado automáticamente", answer)

    def test_operational_evidence_confirms_row_and_fields_not_execution(self):
        memory = [{
            "id": "ABC123", "tipo": "objetivo", "text": "Mejorar ventas",
            "actividades_vinculadas": ["Revisar cartera comercial"],
        }]
        rows = [{
            "descripcion_actividad": "Revisar cartera comercial",
            "responsable": "Ana", "plazo": "30 días",
            "estrategia_nombre": "Aumentar ventas", "plan_asignado": "Plan Comercial",
        }]
        evidence = evaluar_evidencia_operativa(memory, rows)
        activity = evidence[0]["actividades"][0]
        self.assertEqual(activity["estado"], "registrada_en_operativizacion")
        self.assertTrue(activity["responsable_registrado"])
        self.assertTrue(activity["plazo_registrado"])
        self.assertNotIn("ejecutada", activity["mensaje"].lower())

    def test_operational_evidence_source_unavailable_is_not_reported_as_missing(self):
        memory = [{"id": "ABC123", "actividades_vinculadas": ["Actividad X"]}]
        evidence = evaluar_evidencia_operativa(memory, [], disponible=False)
        self.assertEqual(evidence[0]["actividades"][0]["estado"], "fuente_no_disponible")

    def test_operational_evidence_requires_exact_activity_match(self):
        memory = [{"id": "ABC123", "actividades_vinculadas": ["Revisar ventas"]}]
        rows = [{"descripcion_actividad": "Revisar costos"}]
        evidence = evaluar_evidencia_operativa(memory, rows)
        self.assertEqual(evidence[0]["actividades"][0]["estado"], "sin_registro_coincidente")

    def test_tracking_summary_includes_operational_evidence(self):
        _, memory = procesar_comando_memoria("guardar objetivo: Mejorar ventas", [])
        item_id = memory[0]["id"]
        _, memory = procesar_comando_memoria(
            f"vincular memoria: {item_id} a actividad: Revisar cartera comercial", memory
        )
        evidence = evaluar_evidencia_operativa(memory, [{
            "descripcion_actividad": "Revisar cartera comercial", "responsable": "Ana", "plazo": "30 días"
        }])
        answer, _ = procesar_comando_memoria("ver seguimiento", memory, evidence)
        self.assertIn("Coincidencia exacta encontrada", answer)
        self.assertIn("Responsable registrado: Sí", answer)

    def test_operational_evidence_confirms_row_and_fields_not_execution_variant(self):
        memory = [{"id": "ABC123", "tipo": "objetivo", "text": "Mejorar ventas", "actividades_vinculadas": ["Revisar cartera comercial"]}]
        rows = [{"descripcion_actividad": "Revisar cartera comercial", "responsable": "Ana", "plazo": "30 días", "estrategia_nombre": "Aumentar ventas", "plan_asignado": "Plan Comercial"}]
        activity = evaluar_evidencia_operativa(memory, rows)[0]["actividades"][0]
        self.assertEqual(activity["estado"], "registrada_en_operativizacion")
        self.assertTrue(activity["responsable_registrado"])
        self.assertTrue(activity["plazo_registrado"])
        self.assertNotIn("ejecutada", activity["mensaje"].lower())

    def test_operational_evidence_source_unavailable_is_not_reported_as_missing_variant(self):
        memory = [{"id": "ABC123", "actividades_vinculadas": ["Actividad X"]}]
        evidence = evaluar_evidencia_operativa(memory, [], disponible=False)
        self.assertEqual(evidence[0]["actividades"][0]["estado"], "fuente_no_disponible")

    def test_operational_evidence_requires_exact_activity_match_variant(self):
        memory = [{"id": "ABC123", "actividades_vinculadas": ["Revisar ventas"]}]
        evidence = evaluar_evidencia_operativa(memory, [{"descripcion_actividad": "Revisar costos"}])
        self.assertEqual(evidence[0]["actividades"][0]["estado"], "sin_registro_coincidente")

    def test_tracking_summary_includes_operational_evidence_variant(self):
        _, memory = procesar_comando_memoria("guardar objetivo: Mejorar ventas", [])
        item_id = memory[0]["id"]
        _, memory = procesar_comando_memoria(f"vincular memoria: {item_id} a actividad: Revisar cartera comercial", memory)
        evidence = evaluar_evidencia_operativa(memory, [{"descripcion_actividad": "Revisar cartera comercial", "responsable": "Ana", "plazo": "30 días"}])
        answer, _ = procesar_comando_memoria("ver seguimiento", memory, evidence)
        self.assertIn("Coincidencia exacta encontrada", answer)
        self.assertIn("Responsable registrado: Sí", answer)

    def test_unrecognized_text_is_not_intercepted(self):
        answer, memory = procesar_comando_memoria("¿Qué priorizo?", [])
        self.assertIsNone(answer)
        self.assertEqual(memory, [])


if __name__ == "__main__":
    unittest.main()
