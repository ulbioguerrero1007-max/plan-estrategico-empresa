import unittest

from agent.work_memory import procesar_comando_memoria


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

    def test_unrecognized_text_is_not_intercepted(self):
        answer, memory = procesar_comando_memoria("¿Qué priorizo?", [])
        self.assertIsNone(answer)
        self.assertEqual(memory, [])


if __name__ == "__main__":
    unittest.main()
