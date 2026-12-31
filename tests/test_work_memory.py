import unittest

from agent.work_memory import procesar_comando_memoria, relacionar_memoria_diagnostico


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

    def test_unrecognized_text_is_not_intercepted(self):
        answer, memory = procesar_comando_memoria("¿Qué priorizo?", [])
        self.assertIsNone(answer)
        self.assertEqual(memory, [])


if __name__ == "__main__":
    unittest.main()
