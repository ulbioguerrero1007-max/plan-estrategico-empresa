import unittest

from services.finance_calculations import generar_proyecciones, calcular_indicadores


class TestFinanceCalculations(unittest.TestCase):
    def setUp(self):
        self.base = {
            "ingresos_ventas": 1000,
            "costos_ventas": 400,
            "gastos_operativos": 100,
            "gastos_administrativos": 50,
            "gastos_ventas": 50,
        }

    def test_projection_uses_explicit_tax_rate(self):
        rows = generar_proyecciones(self.base, 0, 0, 0, 1, 0.2)
        self.assertEqual(rows[0]["ingresos_proyectados"], 1000)
        self.assertAlmostEqual(rows[0]["utilidad_neta_proyectada"], 320)

    def test_projection_tax_is_zero_when_pretax_profit_is_negative(self):
        base = dict(self.base, costos_ventas=1200)
        rows = generar_proyecciones(base, 0, 0, 0, 1, 0.25)
        self.assertEqual(rows[0]["utilidad_neta_proyectada"], -400)

    def test_vpn_includes_initial_investment(self):
        rows = [{"anio": 1, "ingresos_proyectados": 1000, "utilidad_neta_proyectada": 500}]
        result = calcular_indicadores(400, rows, 0, 100, 0.2)
        self.assertEqual(result["vpn_total"], 100)

    def test_benefit_cost_ratio_uses_pv_benefits_over_pv_total_costs(self):
        rows = [{"anio": 1, "ingresos_proyectados": 1000, "utilidad_neta_proyectada": 500}]
        result = calcular_indicadores(400, rows, 0, 100, 0.2)
        self.assertAlmostEqual(result["relacion_costo_beneficio_dolares"], 1000 / 900)

    def test_payback_can_be_zero_and_zero_investment(self):
        rows = [{"anio": 1, "ingresos_proyectados": 1000, "utilidad_neta_proyectada": 500}]
        result = calcular_indicadores(0, rows, 0.1, 100, 0.2)
        self.assertEqual(result["payback_periodo_anios"], 0)

    def test_payback_interpolates_partial_year(self):
        rows = [{"anio": 1, "ingresos_proyectados": 1000, "utilidad_neta_proyectada": 200}]
        result = calcular_indicadores(100, rows, 0, 100, 0.2)
        self.assertAlmostEqual(result["payback_periodo_anios"], 0.5)

    def test_unrecovered_investment_has_no_payback(self):
        rows = [{"anio": 1, "ingresos_proyectados": 100, "utilidad_neta_proyectada": 20}]
        result = calcular_indicadores(500, rows, 0, 10, 0.2)
        self.assertIsNone(result["payback_periodo_anios"])

    def test_rejects_invalid_horizon_and_rates(self):
        with self.assertRaises(ValueError):
            generar_proyecciones(self.base, 0, 0, 0, 0, 0.2)
        with self.assertRaises(ValueError):
            generar_proyecciones(self.base, 0, 0, 0, 1, 0.8)


if __( "name__") == "__main__":
    unittest.main()
