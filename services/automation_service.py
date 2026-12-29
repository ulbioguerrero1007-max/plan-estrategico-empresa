import pandas as pd

from services.supabase_service import get_datos_empresa, get_datos_tabla
from utils.foda_utils import analizar_foda_peso


def auditar_coherencia_plan(empresa_id, empresa_data=None):
    """
    Audita la coherencia y conexión automática entre los módulos del plan estratégico:
    Diagnóstico -> Estrategias -> CMI -> Operativización -> Finanzas (P&G y C-B).
    Retorna (score_coherencia: int, alertas: list[dict]).
    """
    if empresa_data is None:
        empresa_data = get_datos_empresa(empresa_id) or {}

    df_foda = get_datos_tabla("foda_cruzado", empresa_id)
    df_est = get_datos_tabla("estrategias_generadas", empresa_id)
    df_oper = get_datos_tabla("operativizacion", empresa_id)
    df_pg = get_datos_tabla("perdida_ganancia", empresa_id)
    df_cb = get_datos_tabla("analisis_costo_beneficio", empresa_id)

    alertas = []
    penalizacion = 0

    # 1. Diagnóstico -> Estrategias
    if not df_foda.empty and df_est.empty:
        penalizacion += 20
        alertas.append(
            {
                "nivel": "warning",
                "modulo": "Diagnóstico → Estrategia",
                "mensaje": "Ya cargaste el FODA Cruzado, pero aún no generas tus estrategias.",
            }
        )
    elif not df_est.empty:
        cuadrantes_presentes = set(df_est["cuadrante"].dropna().astype(str).str.upper())
        faltantes = sorted({"FO", "FA", "DO", "DA"} - cuadrantes_presentes)
        if faltantes:
            penalizacion += 10
            alertas.append(
                {
                    "nivel": "info",
                    "modulo": "Cobertura FODA",
                    "mensaje": f"Faltan estrategias en los cuadrantes: {', '.join(faltantes)}.",
                }
            )
        if not df_foda.empty:
            _, _, postura, _ = analizar_foda_peso(df_foda)
            if postura:
                codigo = postura.split()[0].upper() if "(" in postura else ""
                if codigo in ("FO", "FA", "DO", "DA") and codigo not in cuadrantes_presentes:
                    penalizacion += 10
                    alertas.append(
                        {
                            "nivel": "warning",
                            "modulo": "Alineación FODA",
                            "mensaje": f"Tu postura dominante es {postura}, pero no tienes estrategias en el cuadrante {codigo}.",
                        }
                    )

    # 2. Estrategias -> CMI
    cmi_guardado = (empresa_data or {}).get("analisis_cmi", "")
    if not df_est.empty and not cmi_guardado:
        penalizacion += 20
        alertas.append(
            {
                "nivel": "warning",
                "modulo": "Estrategia → CMI",
                "mensaje": "Tienes estrategias definidas sin Cuadro de Mando Integral (KPIs y umbrales).",
            }
        )

    # 3. Estrategias -> Operativización
    presupuesto_total = 0.0
    if not df_est.empty and df_oper.empty:
        penalizacion += 20
        alertas.append(
            {
                "nivel": "warning",
                "modulo": "Estrategia → Operativización",
                "mensaje": "Aún no desglosas tus estrategias en actividades, responsables y presupuesto.",
            }
        )
    elif not df_oper.empty:
        costos = pd.to_numeric(df_oper.get("costo"), errors="coerce").fillna(0)
        presupuesto_total = float(costos.sum())
        if presupuesto_total == 0:
            penalizacion += 10
            alertas.append(
                {
                    "nivel": "info",
                    "modulo": "Presupuesto Operativo",
                    "mensaje": "Todas las actividades operativas tienen costo $0.00; asigna montos realistas.",
                }
            )

    # 4. Operativización -> Finanzas (P&G y Costo-Beneficio)
    if presupuesto_total > 0:
        if not df_pg.empty:
            util_neta = float(df_pg.iloc[0].get("utilidad_neta") or 0)
            if util_neta > 0 and presupuesto_total > util_neta:
                penalizacion += 15
                alertas.append(
                    {
                        "nivel": "warning",
                        "modulo": "Operativización → Finanzas",
                        "mensaje": (
                            f"El presupuesto (${presupuesto_total:,.2f}) supera la utilidad neta anual "
                            f"(${util_neta:,.2f}). Conviene priorizar o escalonar actividades."
                        ),
                    }
                )
        else:
            penalizacion += 10
            alertas.append(
                {
                    "nivel": "info",
                    "modulo": "Finanzas (P&G)",
                    "mensaje": "Registra el Estado de P&G para validar si el presupuesto es sostenible.",
                }
            )

        if df_cb.empty:
            penalizacion += 10
            alertas.append(
                {
                    "nivel": "info",
                    "modulo": "Costo-Beneficio",
                    "mensaje": "Falta calcular la proyección y relación Costo-Beneficio en Operativización.",
                }
            )

    if not alertas:
        alertas.append(
            {
                "nivel": "success",
                "modulo": "Coherencia Global",
                "mensaje": "Todos los módulos activos están conectados y financieramente alineados.",
            }
        )

    score = max(0, 100 - penalizacion)
    return score, alertas
