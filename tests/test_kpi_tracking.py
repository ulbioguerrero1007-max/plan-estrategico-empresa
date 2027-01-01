import unittest

from services.kpi_tracking import clasificar_kpi, parse_numero_cmi


class KpiTrackingTests(unittest.TestCase):
    def test_higher_is_better_classifies_red_yellow_green(self):
        self.assertEqual(clasificar_kpi(10, 0, 50, 80, "mayor_es_mejor")["estado"], "rojo")
        self.assertEqual(clasificar_kpi(60, 0, 50, 80, "mayor_es_mejor")["estado"], "amarillo")
        self.assertEqual(clasificar_kpi(80, 0, 50, 80, "mayor_es_mejor")["estado"], "verde")

    def test_lower_is_better_reverses_direction(self):
        self.assertEqual(clasificar_kpi(95, 0, 50, 80, "menor_es_mejor")["estado"], "rojo")
        self.assertEqual(clasificar_kpi(60, 0, 50, 80, "menor_es_mejor")["estado"], "amarillo")
        self.assertEqual(clasificar_kpi(40, 0, 50, 80, "menor_es_mejor")["estado"], "verde")

    def test_invalid_threshold_order_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "LI"):
            clasificar_kpi(60, 50, 40, 80, "mayor_es_mejor")

    def test_non_finite_measurement_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finitos"):
            clasificar_kpi(float("nan"), 0, 50, 80, "mayor_es_mejor")

    def test_cmi_number_parser_accepts_decimal_and_thousands_formats(self):
        self.assertEqual(parse_numero_cmi("1.250,50"), 1250.50)
        self.assertEqual(parse_numero_cmi("1,250.50"), 1250.50)
        self.assertEqual(parse_numero_cmi("75%"), 75.0)
        self.assertIsNone(parse_numero_cmi("Sin dato"))


if __name__ == "__main__":
    unittest.main()
