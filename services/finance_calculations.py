"""Cálculos financieros deterministas para proyecciones y evaluación de proyectos.

La recuperación de inversión usa utilidad neta proyectada como aproximación del
flujo disponible porque el modelo actual no captura depreciación, CAPEX periódico
ni variaciones de capital de trabajo. La interfaz debe mostrar esta limitación.
"""
from math import isfinite


def _numero(datos, campo):
    try:
        valor = float(datos.get(campo, 0) or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"El campo '{campo}' debe ser numérico.") from exc
    if not isfinite(valor):
        raise ValueError(f"El campo '{campo}' debe ser un número finito.")
    return valor


def generar_proyecciones(
    datos_base,
    crecimiento_ventas,
    reduccion_costos,
    crecimiento_gastos,
    periodos,
    tasa_impuesto,
):
    """Genera proyecciones anuales con supuestos explícitos y sin tasas ocultas."""
    if not isinstance(periodos, int) or not 1 <= periodos <= 5:
        raise ValueError("El horizonte debe estar entre 1 y 5 años.")
    if not -0.5 <= crecimiento_ventas <= 1:
        raise ValueError("El crecimiento de ventas debe estar entre -50% y 100%.")
    if not 0 <= reduccion_costos <= 0.5:
        raise ValueError("La reducción de costos debe estar entre 0% y 50%.")
    if not -0.5 <= crecimiento_gastos <= 1:
        raise ValueError("El crecimiento de gastos debe estar entre -50% y 100%.")
    if not 0 <= tasa_impuesto <= 0.5:
        raise ValueError("La tasa de impuesto debe estar entre 0% y 50%.")

    ingresos_base = _numero(datos_base, "ingresos_ventas")
    costos_base = _numero(datos_base, "costos_ventas")
    gastos_base = sum(
        _numero(datos_base, campo)
        for campo in ("gastos_operativos", "gastos_administrativos", "gastos_ventas")
    )

    proyecciones = []
    for anio in range(1, periodos + 1):
        factor_ventas = (1 + crecimiento_ventas) ** anio
        ingresos = ingresos_base * factor_ventas
        costos = costos_base * ((1 - reduccion_costos) ** anio) * factor_ventas
        gastos = gastos_base * ((1 + crecimiento_gastos) ** anio)
        utilidad_antes_impuestos = ingresos - costos - gastos
        impuestos = max(utilidad_antes_impuestos, 0) * tasa_impuesto
        utilidad_neta = utilidad_antes_impuestos - impuestos

        proyecciones.append({
            "anio": anio,
            "ingresos_proyectados": ingresos,
            "costos_proyectados": costos,
            "utilidad_neta_proyectada": utilidad_neta,
        })
    return proyecciones


def calcular_indicadores(
    inversion_inicial,
    proyecciones,
    tasa_descuento,
    unidades_proyectadas,
    tasa_impuesto,
):
    """Calcula VPN, relación B/C y payback con flujos netos estimados."""
    inversion = float(inversion_inicial)
    descuento = float(tasa_descuento)
    unidades = int(unidades_proyectadas)
    impuesto = float(tasa_impuesto)

    if not isfinite(inversion) or inversion < 0:
        raise ValueError("La inversión inicial debe ser un valor finito no negativo.")
    if not isfinite(descuento) or not 0 <= descuento <= 1:
        raise ValueError("La tasa de descuento debe estar entre 0% y 100%.")
    if unidades <= 0:
        raise ValueError("Las unidades proyectadas deben ser mayores que cero.")
    if not isfinite(impuesto) or not 0 <= impuesto <= 0.5:
        raise ValueError("La tasa de impuesto debe estar entre 0% y 50%.")
    if not proyecciones:
        raise ValueError("Se requiere al menos un año de proyección.")

    valor_presente_beneficios = 0.0
    valor_presente_costos_operativos = 0.0
    valor_presente_flujos = 0.0
    flujo_acumulado = 0.0
    payback = 0.0 if inversion == 0 else None

    ordenadas = sorted(proyecciones, key=lambda fila: int(fila["anio"]))
    for indice, fila in enumerate(ordenadas, start=1):
        factor_descuento = (1 + descuento) ** indice
        ingresos = _numero(fila, "ingresos_proyectados")
        utilidad_neta = _numero(fila, "utilidad_neta_proyectada")

        # Ingresos menos utilidad neta representa los costos operativos e
        # impuestos incluidos en el modelo de proyección actual.
        costos_totales = ingresos - utilidad_neta
        valor_presente_beneficios += ingresos / factor_descuento
        valor_presente_costos_operativos += costos_totales / factor_descuento
        valor_presente_flujos += utilidad_neta / factor_descuento

        if payback is None:
            acumulado_anterior = flujo_acumulado
            flujo_acumulado += utilidad_neta
            if flujo_acumulado >= inversion and utilidad_neta > 0:
                fraccion = (inversion - acumulado_anterior) / utilidad_neta
                payback = (indice - 1) + max(0.0, min(1.0, fraccion))

    valor_presente_costos = inversion + valor_presente_costos_operativos
    vpn = -inversion + valor_presente_flujos
    relacion_cb = (
        valor_presente_beneficios / valor_presente_costos
        if valor_presente_costos > 0 else None
    )

    return {
        "inversion_total": inversion,
        "vpn_total": vpn,
        "relacion_costo_beneficio_dolares": relacion_cb,
        "payback_periodo_anios": payback,
        "unidades_proyectadas": unidades,
        "beneficio_por_unidad": valor_presente_beneficios / unidades,
        "costo_por_unidad": valor_presente_costos / unidades,
        "relacion_cb_unidades": relacion_cb,
        "tasa_descuento": descuento,
        "tasa_impuesto": impuesto,
    }
