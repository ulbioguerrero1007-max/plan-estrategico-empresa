import unittest

from agent.learning import construir_perfil_aprendizaje, enriquecer_recomendaciones


class TestDirectorLearning(unittest.TestCase):
    def test_perfil_sin_historial_no_inventa_metricas(self):
        result = construir_perfil_aprendizaje([])
        self.assertEqual(result["registros_analizados"], 0)
        self.assertIsNone(result["tasa_atencion_declarada_pct"])
        self.assertFalse(result["muestra_suficiente"])
        self.assertEqual(result["reincidencias_detectadas"], 0)

    def test_tasa_de_atencion_excluye_descartadas_del_denominador(self):
        history = [
            {"estado": "atendida", "hallazgo_id": "A", "huella": "a1"},
            {"estado": "pendiente", "hallazgo_id": "B", "huella": "b1"},
            {"estado": "en_revision", "hallazgo_id": "C", "huella": "c1"},
            {"estado": "descartada", "hallazgo_id": "D", "huella": "d1"},
        ]
        result = construir_perfil_aprendizaje(history)
        self.assertEqual(result["estados_declarados"]["descartada"], 1)
        self.assertEqual(result["tasa_atencion_declarada_pct"], 33.3)

    def test_detecta_recurrencia_por_huellas_distintas_del_mismo_hallazgo(self):
        history = [
            {"estado": "atendida", "hallazgo_id": "responsables", "huella": "v1"},
            {"estado": "pendiente", "hallazgo_id": "responsables", "huella": "v2"},
            {"estado": "pendiente", "hallazgo_id": "plazos", "huella": "p1"},
        ]
        result = construir_perfil_aprendizaje(history)
        self.assertEqual(result["hallazgos_recurrentes"], ["responsables"])
        self.assertEqual(result["reincidencias_detectadas"], 1)

    def test_mismo_fingerprint_no_se_cuenta_como_reincidencia(self):
        history = [
            {"estado": "pendiente", "hallazgo_id": "responsables", "huella": "v1"},
            {"estado": "atendida", "hallazgo_id": "responsables", "huella": "v1"},
        ]
        self.assertEqual(
            construir_perfil_aprendizaje(history)["reincidencias_detectadas"], 0
        )

    def test_descartada_no_se_etiqueta_como_atendida(self):
        history = [{"estado": "descartada", "hallazgo_id": "A", "huella": "a1"}]
        result = construir_perfil_aprendizaje(history)
        self.assertEqual(result["estados_declarados"]["atendida"], 0)
        self.assertIsNone(result["tasa_atencion_declarada_pct"])

    def test_enriquece_recomendacion_sin_modificar_prioridad_actual(self):
        recommendations = [{"id": "A", "prioridad": 17, "severidad": "alta"}]
        history = [
            {"estado": "atendida", "hallazgo_id": "A", "huella": "a1"},
            {"estado": "pendiente", "hallazgo_id": "A", "huella": "a2"},
        ]
        result = enriquecer_recomendaciones(recommendations, history)
        self.assertTrue(result[0]["patron_recurrente"])
        self.assertEqual(result[0]["apariciones_historicas"], 2)
        self.assertEqual(result[0]["prioridad"], 17)
        self.assertIn("atendida", result[0]["estados_previos_declarados"])

    def test_historial_malformado_se_ignora(self):
        result = construir_perfil_aprendizaje([None, "dato", {"estado": "otro"}])
        self.assertEqual(result["registros_analizados"], 0)


if __name__ == "__main__":
    unittest.main()
