import pandas as pd
import streamlit as st

from services.automation_service import auditar_coherencia_plan
from services.supabase_service import get_datos_tabla
from ui.assistant import _modal_aprobar_accion
from ui.context import get_active_context
from utils.foda_utils import analizar_foda_peso


def render_centro_estrategico():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_data = ctx["empresa_data"]
    perfil = ctx.get("perfil_vista", "Empresario")
    progreso_res = ctx["progreso_res"]
    porcentaje, hitos, mensaje_siguiente = progreso_res

    st.header("🏛️ Centro Estratégico")
    st.caption(
        f"Vista **{perfil}** · Resumen ejecutivo en tiempo real de **{ctx['empresa_seleccionada']}**"
    )

    # Cargar métricas reales de Supabase
    df_foda = get_datos_tabla("foda_cruzado", empresa_id)
    df_pest = get_datos_tabla("matrices", empresa_id, tipo_matriz_filter="PEST")
    df_est = get_datos_tabla("estrategias_generadas", empresa_id)
    df_oper = get_datos_tabla("operativizacion", empresa_id)
    df_pg = get_datos_tabla("perdida_ganancia", empresa_id)

    _, _, estrategia_principal, _ = analizar_foda_peso(df_foda)
    pest_score = float(df_pest["valor_ponderado"].sum()) if not df_pest.empty else 0.0
    presupuesto_total = (
        float(pd.to_numeric(df_oper["costo"], errors="coerce").fillna(0).sum())
        if not df_oper.empty
        else 0.0
    )
    utilidad_neta = (
        float(df_pg.iloc[0].get("utilidad_neta") or 0) if not df_pg.empty else 0.0
    )

    # KPIs principales
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("🎯 Postura FODA", estrategia_principal or "Pendiente")
    with c2:
        st.metric(
            "🌍 Entorno PEST",
            f"{pest_score:.2f}" if pest_score > 0 else "Sin datos",
            delta="Favorable" if pest_score > 2.5 else ("Desafiante" if pest_score > 0 else None),
        )
    with c3:
        st.metric("📋 Estrategias Activas", len(df_est))
    with c4:
        st.metric("💰 Presupuesto Plan", f"${presupuesto_total:,.2f}")

    st.divider()

    col_left, col_right = st.columns([1.4, 1])

    with col_left:
        st.subheader("🧭 Ruta de Acción Recomendada")
        st.info(mensaje_siguiente)

        # Mapa visual de estado por módulo
        st.subheader("📊 Estado de Módulos")
        cols_m = st.columns(2)
        for idx, h in enumerate(hitos):
            with cols_m[idx % 2]:
                estado = "✅ Completo" if h["ok"] else "⏳ Pendiente"
                st.markdown(f"**{h['nombre']}** — {estado}")

    with col_right:
        st.subheader("⚡ Salud Financiera y Ejecución")
        if utilidad_neta > 0:
            ratio = (presupuesto_total / utilidad_neta) * 100 if utilidad_neta else 0
            st.metric("Utilidad Neta (Último Año)", f"${utilidad_neta:,.2f}")
            if presupuesto_total > utilidad_neta:
                st.warning(
                    f"El presupuesto operativo (${presupuesto_total:,.0f}) supera la utilidad neta actual."
                )
            else:
                st.success(
                    f"El presupuesto representa el {ratio:.1f}% de la utilidad neta anual."
                )
        else:
            st.caption("Carga el Estado de P&G en **Operativización y Finanzas** para ver la salud financiera.")

        if perfil == "Consultor":
            st.divider()
            st.subheader("🧠 Panel Técnico (Consultor)")
            df_made = get_datos_tabla("matriz_marketing", empresa_id, "MADE")
            df_madi = get_datos_tabla("matriz_marketing", empresa_id, "MADI")
            st.write(f"- Filas MADE: **{len(df_made)}** | MADI: **{len(df_madi)}**")
            st.write(f"- Factores PEST: **{len(df_pest)}** | FODA: **{len(df_foda)}**")
            st.write(f"- Actividades operativas: **{len(df_oper)}**")
            st.write(
                f"- Cult. Org.: Misión {'✅' if empresa_data.get('mision') else '❌'} · "
                f"Visión {'✅' if empresa_data.get('vision') else '❌'}"
            )

    st.divider()
    st.subheader("🤖 Supervisión del Director Virtual")
    pending_key = f"director_pending_{empresa_id}"
    pending_action = st.session_state.get(pending_key)
    if pending_action:
        col_a1, col_a2 = st.columns([3, 1])
        with col_a1:
            st.warning(
                f"⏳ **Acción pendiente de aprobación:** {pending_action.get('titulo', 'Cambio propuesto')} — "
                f"{pending_action.get('resumen', '')}"
            )
        with col_a2:
            if st.button("🛡️ Revisar y Aprobar", key="centro_btn_aprobar", type="primary", use_container_width=True):
                _modal_aprobar_accion(empresa_id, pending_key, ctx["puede_editar"])
    else:
        st.caption(
            "Sin acciones pendientes. Abre **🤖 Director Virtual (Guía y Aprobaciones)** en el menú lateral "
            "para pedir recomendaciones o proponer mejoras aprobables."
        )

    st.divider()
    score_coh, alertas_coh = auditar_coherencia_plan(empresa_id, empresa_data=empresa_data)
    st.subheader(f"🔗 Coherencia entre Módulos ({score_coh}/100)")
    for al in alertas_coh:
        msg = f"**{al['modulo']}:** {al['mensaje']}"
        if al["nivel"] == "warning":
            st.warning(msg)
        elif al["nivel"] == "success":
            st.success(msg)
        else:
            st.info(msg)

