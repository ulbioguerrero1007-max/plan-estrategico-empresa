import sys
import types
import unittest


def _install_mocks():
    for mod in ["streamlit", "pandas", "supabase"]:
        sys.modules[mod] = types.ModuleType(mod)
    sys.modules["supabase"].create_client = lambda *a: None
    sys.modules["supabase"].Client = object
    sys.modules["streamlit"].secrets = {}
    sys.modules["streamlit"].session_state = {}


_install_mocks()

import services.supabase_service as ss  # noqa: E402


class TestSupabaseSafety(unittest.TestCase):
    def test_reemplazar_filas_seguro_usa_rpc_transaccional(self):
        calls = []

        class FakeClient:
            def rpc(self, name, args):
                calls.append((name, args))
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(
                        data={"registros_guardados": len(args["p_filas"])}
                    )
                )

        ss.supabase = FakeClient()
        filas = [{
            "empresa_id": "empresa-1",
            "tipo_matriz": "PEST",
            "categoria": "Económico",
            "factor": "Acceso a financiamiento",
        }]
        result = ss.reemplazar_filas_seguro(
            "matrices", "empresa-1", filas, tipo_matriz="PEST"
        )
        self.assertEqual(result["registros_guardados"], 1)
        self.assertEqual(calls[0][0], "reemplazar_filas_empresa_seguro")
        self.assertEqual(calls[0][1]["p_tabla"], "matrices")
        self.assertEqual(calls[0][1]["p_tipo_matriz"], "PEST")


    def test_eliminar_empresa_segura_no_hace_borrados_parciales_si_falla_rpc(self):
        deleted_tables = []

        class FakeDelQuery:
            def delete(self):
                return self

            def eq(self, *a):
                return self

            def execute(self):
                deleted_tables.append("delete")
                return types.SimpleNamespace(data=[])

        class FakeClient:
            def rpc(self, *a):
                raise RuntimeError("RPC not found")

            def table(self, name):
                return FakeDelQuery()

        ss.supabase = FakeClient()
        with self.assertRaisesRegex(RuntimeError, "No se pudo confirmar"):
            ss.eliminar_empresa_segura(42)
        self.assertEqual(deleted_tables, [])

    def test_eliminar_empresa_segura_no_informa_exito_sin_confirmacion(self):
        class FakeClient:
            def rpc(self, *args):
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(data={"eliminada": False})
                )

        ss.supabase = FakeClient()
        with self.assertRaisesRegex(RuntimeError, "No se pudo confirmar"):
            ss.eliminar_empresa_segura("empresa-1")

    def test_eliminar_empresa_segura_usa_rpc_transaccional(self):
        llamadas = []

        class FakeClient:
            def rpc(self, nombre, parametros):
                llamadas.append((nombre, parametros))
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(data={"eliminada": True})
                )

        ss.supabase = FakeClient()
        self.assertTrue(ss.eliminar_empresa_segura(42))
        self.assertEqual(
            llamadas,
            [("eliminar_empresa_completa", {"p_empresa_id": "42"})],
        )



    def test_guardar_estado_resultados_verifica_valores_persistidos(self):
        store = {}

        class Query:
            def __init__(self):
                self.operation = "select"

            def upsert(self, payload, on_conflict=None):
                self.operation = "upsert"
                self.payload = dict(payload)
                self.conflict = on_conflict
                return self

            def select(self, *_):
                self.operation = "select"
                return self

            def eq(self, *_):
                return self

            def limit(self, *_):
                return self

            def execute(self):
                if self.operation == "upsert":
                    store.update(self.payload)
                    return types.SimpleNamespace(data=[dict(store)])
                return types.SimpleNamespace(data=[dict(store)] if store else [])

        ss.supabase = types.SimpleNamespace(table=lambda _: Query())
        datos = {
            "empresa_id": "empresa-1",
            "ingresos_ventas": 12500.0,
            "utilidad_neta": 2200.0,
        }
        guardado = ss.guardar_estado_resultados("empresa-1", datos)
        self.assertEqual(guardado["utilidad_neta"], 2200.0)
        self.assertEqual(store["ingresos_ventas"], 12500.0)

    def test_guardar_estado_resultados_rechaza_diferencias(self):
        class Query:
            def upsert(self, *_args, **_kwargs):
                return self
            def select(self, *_):
                return self
            def eq(self, *_):
                return self
            def limit(self, *_):
                return self
            def execute(self):
                return types.SimpleNamespace(data=[{
                    "empresa_id": "empresa-1",
                    "ingresos_ventas": 900.0,
                }])

        ss.supabase = types.SimpleNamespace(table=lambda _: Query())
        with self.assertRaisesRegex(RuntimeError, "diferencias"):
            ss.guardar_estado_resultados(
                "empresa-1",
                {"empresa_id": "empresa-1", "ingresos_ventas": 1000.0},
            )

    def test_guardar_paquete_financiero_usa_rpc_y_verifica_lecturas(self):
        proyeccion = [{
            "anio": 1,
            "ingresos_proyectados": 1500.0,
            "costos_proyectados": 700.0,
            "utilidad_neta_proyectada": 600.0,
        }]
        analisis = {
            "empresa_id": "empresa-1",
            "inversion_total": 100.0,
            "vpn_total": 600.0,
            "relacion_costo_beneficio_dolares": 6.0,
            "payback_periodo_anios": 0.0,
            "unidades_proyectadas": 10,
            "beneficio_por_unidad": 60.0,
            "costo_por_unidad": 10.0,
            "relacion_cb_unidades": 6.0,
            "tasa_descuento": 0.1,
        }
        calls = []

        class Query:
            def __init__(self, table):
                self.table = table
            def select(self, *_):
                return self
            def eq(self, *_):
                return self
            def limit(self, *_):
                return self
            def execute(self):
                if self.table == "proyeccion_financiera":
                    return types.SimpleNamespace(data=proyeccion)
                return types.SimpleNamespace(data=[analisis])

        class FakeClient:
            def rpc(self, name, args):
                calls.append((name, args))
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(
                        data={"analisis_guardado": True, "proyecciones_guardadas": 1}
                    )
                )
            def table(self, name):
                return Query(name)

        ss.supabase = FakeClient()
        result = ss.guardar_paquete_financiero("empresa-1", proyeccion, analisis)
        self.assertEqual(result["proyecciones_guardadas"], 1)
        self.assertEqual(calls[0][0], "guardar_paquete_financiero")

    def test_reemplazar_operativizacion_usa_rpc_transaccional(self):
        calls = []

        class FakeClient:
            def rpc(self, name, args):
                calls.append((name, args))
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(
                        data={"actividades_guardadas": 1}
                    )
                )

        ss.supabase = FakeClient()
        filas = [{"estrategia_id": "E1", "numero_actividad": "1"}]
        resultado = ss.reemplazar_operativizacion_transaccional("empresa-1", filas)
        self.assertEqual(resultado["actividades_guardadas"], 1)
        self.assertEqual(calls[0][0], "reemplazar_operativizacion_seguro")
        self.assertEqual(calls[0][1]["p_filas"][0]["empresa_id"], "empresa-1")

    def test_reemplazar_filas_seguro_rechaza_tabla_fuera_de_lista_permitida(self):
        with self.assertRaisesRegex(ValueError, "no autorizada"):
            ss.reemplazar_filas_seguro("usuarios", "empresa-1", [])

    def test_matriz_marketing_uses_atomic_rpc_with_type_scope(self):
        calls = []

        class FakeClient:
            def rpc(self, name, args):
                calls.append((name, args))
                return types.SimpleNamespace(
                    execute=lambda: types.SimpleNamespace(data={"registros_guardados": 1})
                )

        ss.supabase = FakeClient()
        result = ss.reemplazar_filas_seguro(
            "matriz_marketing",
            "empresa-1",
            [{"variable": "Precio", "factor": "Alto"}],
            tipo_matriz="MADE",
        )
        self.assertEqual(result["registros_guardados"], 1)
        self.assertEqual(calls[0][0], "reemplazar_filas_empresa_seguro")
        self.assertEqual(calls[0][1]["p_tipo_matriz"], "MADE")
        self.assertEqual(calls[0][1]["p_filas"][0]["empresa_id"], "empresa-1")

    def test_guardar_seguimiento_kpi_upserts_and_verifies_readback(self):
        store = {}
        ss.st.session_state["user"] = types.SimpleNamespace(id="user-1")

        class Query:
            def __init__(self):
                self.payload = None
                self.filters = {}

            def upsert(self, payload, on_conflict=None):
                self.payload = payload
                self.conflict = on_conflict
                return self

            def select(self, *_):
                return self

            def eq(self, key, value):
                self.filters[key] = value
                return self

            def execute(self):
                if self.payload is not None:
                    for row in self.payload:
                        store[(row["empresa_id"], row["estrategia"], row["indicador"])] = dict(row)
                rows = list(store.values())
                rows = [
                    row for row in rows
                    if all(str(row.get(key)) == str(value) for key, value in self.filters.items())
                ]
                return types.SimpleNamespace(data=rows)

        ss.supabase = types.SimpleNamespace(table=lambda _name: Query())
        result = ss.guardar_seguimiento_kpi("empresa-1", [{
            "estrategia": "Aumentar ventas",
            "perspectiva": "Financiera",
            "indicador": "Margen neto",
            "formula": "Utilidad neta / ventas",
            "frecuencia": "Mensual",
            "limite_inferior": 0,
            "limite_control": 10,
            "limite_superior": 20,
            "sentido": "mayor_es_mejor",
            "valor_actual": 15,
        }])
        self.assertEqual(result["mediciones_guardadas"], 1)
        self.assertIn(("empresa-1", "Aumentar ventas", "Margen neto"), store)

    def test_guardar_seguimiento_kpi_rejects_invalid_threshold_order(self):
        ss.st.session_state["user"] = types.SimpleNamespace(id="user-1")
        with self.assertRaisesRegex(ValueError, "LI"):
            ss.guardar_seguimiento_kpi("empresa-1", [{
                "estrategia": "Aumentar ventas",
                "indicador": "Margen neto",
                "limite_inferior": 20,
                "limite_control": 10,
                "limite_superior": 30,
                "sentido": "mayor_es_mejor",
                "valor_actual": 15,
            }])


if __name__ == "__main__":
    unittest.main()
