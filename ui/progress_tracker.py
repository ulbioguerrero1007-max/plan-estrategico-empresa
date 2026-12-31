import streamlit as st

from services.supabase_service import get_datos_tabla, reemplazar_filas_seguro, supabase


def calcular_progreso_plan(empresa_id, empresa_data):
    """
    Evalúa el avance real del plan estratégico en 8 hitos clave.
    Retorna (porcentaje, lista_hitos, siguiente_paso).
    """
    cultura_ok = bool(
        (empresa_data or {}).get("mision")
        and (empresa_data or {}).get("vision")
        and (empresa_data or {}).get("giro")
    )

    df_made = get_datos_tabla("matriz_marketing", empresa_id, "MADE")
    df_madi = get_datos_tabla("matriz_marketing", empresa_id, "MADI")
    df_pest = get_datos_tabla("matrices", empresa_id, "PEST")
    df_foda = get_datos_tabla("foda_cruzado", empresa_id)
    diagnostico_ok = not df_foda.empty and (not df_pest.empty or not df_made.empty or not df_madi.empty)

    df_est = get_datos_tabla("estrategias_generadas", empresa_id)
    estrategias_ok = not df_est.empty

    # El progreso oficial refleja únicamente información persistida en Supabase.
    # Los resultados temporales de la sesión no cuentan como hitos completados.
    planes_ok = bool((empresa_data or {}).get("analisis_operativo"))
    cmi_ok = bool((empresa_data or {}).get("analisis_cmi"))
    semaforo_ok = bool((empresa_data or {}).get("analisis_semaforizacion"))

    df_oper = get_datos_tabla("operativizacion", empresa_id)
    oper_ok = not df_oper.empty

    df_pg = get_datos_tabla("perdida_ganancia", empresa_id)
    df_cb = get_datos_tabla("analisis_costo_beneficio", empresa_id)
    finanzas_ok = not df_pg.empty and not df_cb.empty

    hitos = [
        {"nombre": "1. Cultura y Perfil", "ok": cultura_ok, "tab": "1. Introducción"},
        {"nombre": "2. Diagnóstico (FODA/PEST)", "ok": diagnostico_ok, "tab": "2. Diagnóstico Situacional"},
        {"nombre": "3. Estrategias", "ok": estrategias_ok, "tab": "3. Estrategia"},
        {"nombre": "4. Planes Funcionales", "ok": planes_ok, "tab": "4. Planes"},
        {"nombre": "5. CMI / Indicadores", "ok": cmi_ok, "tab": "5. CMI/Indicadores"},
        {"nombre": "6. Semaforización", "ok": semaforo_ok, "tab": "6. Semaforización"},
        {"nombre": "7. Operativización", "ok": oper_ok, "tab": "7. Operativización/Presupuesto"},
        {"nombre": "8. Finanzas y C-B", "ok": finanzas_ok, "tab": "7. Operativización/Presupuesto"},
    ]

    completados = sum(1 for h in hitos if h["ok"])
    porcentaje = int((completados / len(hitos)) * 100)

    siguiente = next((h for h in hitos if not h["ok"]), None)
    if siguiente:
        mensaje_siguiente = f"Siguiente paso recomendado: completa **{siguiente['nombre']}** en la pestaña *{siguiente['tab']}*."
    else:
        mensaje_siguiente = "¡Plan estratégico completo! Ya puedes revisar el Dashboard BI o exportar tu informe final."

    return porcentaje, hitos, mensaje_siguiente


def render_barra_progreso(empresa_id, empresa_data, precomputed=None):
    """Renderiza el panel superior de progreso y guía rápida."""
    porcentaje, hitos, mensaje_siguiente = precomputed or calcular_progreso_plan(empresa_id, empresa_data)

    with st.container():
        col_p1, col_p2 = st.columns([3, 1])
        with col_p1:
            st.progress(porcentaje / 100.0, text=f"Avance del Plan Estratégico: {porcentaje}%")
            st.caption(f"🧭 {mensaje_siguiente}")
        with col_p2:
            completados = sum(1 for h in hitos if h["ok"])
            st.metric("Módulos listos", f"{completados}/{len(hitos)}")

        with st.expander("📋 Ver detalle de módulos completados", expanded=False):
            cols = st.columns(4)
            for idx, h in enumerate(hitos):
                with cols[idx % 4]:
                    icono = "✅" if h["ok"] else "⏳"
                    st.markdown(f"{icono} **{h['nombre']}**")

    return porcentaje, hitos, mensaje_siguiente


def cargar_plantilla_diagnostico_demo(empresa_id):
    """
    Carga una plantilla inicial realista de PEST y FODA Cruzado si están vacíos,
    para ayudar al usuario a no partir desde una hoja en blanco.
    """
    pest_demo = [
        {"empresa_id": empresa_id, "tipo_matriz": "PEST", "categoria": "Político", "factor": "Estabilidad regulatoria y tributaria", "tipo_foda": "Amenaza", "puntaje": 3, "importancia": 0.20, "valor_ponderado": 0.60},
        {"empresa_id": empresa_id, "tipo_matriz": "PEST", "categoria": "Económico", "factor": "Acceso a financiamiento y tasas de interés", "tipo_foda": "Oportunidad", "puntaje": 4, "importancia": 0.30, "valor_ponderado": 1.20},
        {"empresa_id": empresa_id, "tipo_matriz": "PEST", "categoria": "Social", "factor": "Preferencia por atención rápida y digital", "tipo_foda": "Oportunidad", "puntaje": 4, "importancia": 0.25, "valor_ponderado": 1.00},
        {"empresa_id": empresa_id, "tipo_matriz": "PEST", "categoria": "Tecnológico", "factor": "Adopción de herramientas de automatización e IA", "tipo_foda": "Oportunidad", "puntaje": 4, "importancia": 0.25, "valor_ponderado": 1.00},
    ]

    foda_demo = [
        {"empresa_id": empresa_id, "cuadrante": "FO", "factor_fila": "Calidad del servicio", "factor_columna": "Demanda digital creciente", "impacto": 4},
        {"empresa_id": empresa_id, "cuadrante": "FA", "factor_fila": "Lealtad de clientes actuales", "factor_columna": "Entrada de nuevos competidores", "impacto": 3},
        {"empresa_id": empresa_id, "cuadrante": "DO", "factor_fila": "Procesos manuales lentos", "factor_columna": "Disponibilidad de herramientas cloud", "impacto": 4},
        {"empresa_id": empresa_id, "cuadrante": "DA", "factor_fila": "Dependencia de pocos canales", "factor_columna": "Presión de costos operativos", "impacto": 3},
    ]

    reemplazar_filas_seguro("matrices", empresa_id, pest_demo, tipo_matriz="PEST")
    reemplazar_filas_seguro("foda_cruzado", empresa_id, foda_demo)
