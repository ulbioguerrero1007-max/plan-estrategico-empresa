import unittest

from agent.evolution import resumir_evolucion


class TestEvolutionSummary(unittest.TestCase):
    def test_empty_history_returns_zero_metrics(self):
        result = resumir_evolucion([])
        self.assertEqual(result["total_registros"], 0)
        self.assertEqual(result["hallazgos_distintos"], 0)
        self.assertEqual(result["reincidencias"], 0)
        self.assertIsNone(result["tasa_atencion_declarada_pct"])

    def test_status_counts_and_declared_attention_rate(self):
        history = [
            {"estado": "atendida", "hallazgo_id": "A", "huella": "a1"},
            {"estado": "pendiente", "hallazgo_id": "B", "huella": "b1"},
            {"estado": "en_revision", "hallazgo_id": "C", "huella": "c1"},
            {"estado": "descartada", "hallazgo_id": "D", "huella": "d1"},
        ]
        result = resumir_evolucion(history)
        self.assertEqual(result["estados"]["descartada"], 1)
        self.assertEqual(result["tasa_atencion_declarada_pct"], 33.3)

    def test_recurrence_requires_distinct_evidence_fingerprints(self):
        history = [
            {"estado": "atendida", "hallazgo_id": "A", "huella": "v1", "titulo": "Responsables"},
            {"estado": "pendiente", "hallazgo_id": "A", "huella": "v2", "titulo": "Responsables"},
            {"estado": "pendiente", "hallazgo_id": "B", "huella": "b1"},
            {"estado": "atendida", "hallazgo_id": "B", "huella": "b1"},
        ]
        result = resumir_evolucion(history)
        self.assertEqual(result["reincidencias"], 1)
        self.assertEqual(result["recurrentes"][0]["hallazgo_id"], "A")
        self.assertEqual(result["recurrentes"][0]["evidencias_distintas"], 2)

    def test_monthly_series_uses_first_detection_dates(self):
        history = [
            {"estado": "pendiente", "primera_deteccion": "2026-10-01T10:00:00Z"},
            {"estado": "atendida", "primera_deteccion": "2026-10-15T10:00:00Z"},
            {"estado": "en_revision", "primera_deteccion": "2026-11-02T10:00:00Z"},
        ]
        result = resumir_evolucion(history)
        self.assertEqual(
            result["evidencias_por_mes"],
            [{"mes": "2026-10", "registros": 2}, {"mes": "2026-11", "registros": 1}],
        )

    def test_invalid_records_and_dates_are_ignored_safely(self):
        result = resumir_evolucion([
            None,
            {"estado": "otro", "primera_deteccion": "not-a-date"},
            {"estado": "pendiente", "hallazgo_id": "A", "huella": "a1", "primera_deteccion": "bad"},
        ])
        self.assertEqual(result["total_registros"], 1)
        self.assertEqual(result["evidencias_por_mes"], [])
        self.assertEqual(result["reincidencias"], 0)


if __name__ == "__main__":
    unittest.main()
