import pandas as pd
import streamlit as st

from services.automation_service import auditar_coherencia_plan
from services.supabase_service import get_datos_tabla
from ui.assistant import _modal_aprobar_accion
from ui.context import get_active_context
from utils.foda_utils import analizar_foda_peso


def _numero_seguro(valor, defecto=0.0):
    """Convierte valores numéricos sin interrumpir el dashboard."""
    try:
        if pd.isna(valor):
            return defecto
        return float(valor)
    except (TypeError, ValueError):
        return defecto


def _render_estado_modulos(hitos):
    """Muestra el avance por etapas usando los hitos calculados por la aplicación."""
    if not hitos:
        st.info("Todavía no hay hitos suficientes para calcular el avance.")
        return

    completados = sum(1 for hito in hitos if hito.get("ok"))
    total = len(hitos)
    st.progress(completados / total, text=f"{completados} de {total} etapas completadas")

    columnas = st.columns(2)
    for indice, hito in enumerate(hitos):
        with columnas[indice % 2]:
            estado = "Completado" if hito.get("ok") else "Pendiente"
            icono = "🟢" if hito.get("ok") else "⚪"
            st.markdown(f"{icono} **{hito.get('nombre', 'Etapa')}**")
            st.caption(estado)


def render_centro_estrategico():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_data = ctx["empresa_data"]
    perfil = ctx.get("perfil_vista", "Empresario")
    porcentaje, hitos, mensaje_siguiente = ctx["progreso_res"]
    nombre_empresa = ctx.get("empresa_seleccionada") or empresa_data.get("nombre", "Empresa")

    # Las métricas se calculan con información real; no se completan con valores ficticios.
    df_foda = get_datos_tabla("foda_cruzado", empresa_id)
    df_pest = get_datos_tabla("matrices", empresa_id, tipo_matriz_filter="PEST")
    df_est = get_datos_tabla("estrategias_generadas", empresa_id)
    df_oper = get_datos_tabla("operativizacion", empresa_id)
    df_pg = get_datos_tabla("perdida_ganancia", empresa_id)

    _, _, estrategia_principal, _ = analizar_foda_peso(df_foda)
    pest_score = (
        _numero_seguro(pd.to_numeric(df_pest["valor_ponderado"], errors="coerce").fillna(0).sum())
        if not df_pest.empty and "valor_ponderado" in df_pest.columns
        else 0.0
    )
    presupuesto_total = (
        _numero_seguro(pd.to_numeric(df_oper["costo"], errors="coerce").fillna(0).sum())
        if not df_oper.empty and "costo" in df_oper.columns
        else 0.0
    )
    utilidad_neta = (
        _numero_seguro(df_pg.iloc[0].get("utilidad_neta"))
        if not df_pg.empty
        else 0.0
    )

    # Encabezado del espacio de trabajo.
    st.markdown("## Centro estratégico")
    st.caption(f"Panel de dirección · {nombre_empresa} · Vista {perfil.lower()}")

    with st.container(border=True):
        col_intro, col_progress = st.columns([2.2, 1])
        with col_intro:
            st.markdown("### Tu empresa, en perspectiva")
            st.write(
                "Aquí puedes revisar el estado de tu planificación, identificar el siguiente paso "
                "y dar seguimiento a los principales resultados."
            )
            st.caption(f"Sector: {empresa_data.get('giro') or 'No especificado'}")
        with col_progress:
            st.metric("Avance del plan", f"{_numero_seguro(porcentaje):.0f}%")
            st.progress(max(0.0, min(1.0, _numero_seguro(porcentaje) / 100)))

    # Indicadores ejecutivos.
    st.markdown("### Indicadores principales")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Postura FODA", estrategia_principal or "Pendiente")
    with c2:
        st.metric(
            "Entorno PEST",
            f"{pest_score:.2f}" if not df_pest.empty else "Sin datos",
            help="Suma de los valores ponderados registrados en la matriz PEST.",
        )
    with c3:
        st.metric("Estrategias registradas", f"{len(df_est):,}")
    with c4:
        st.metric("Presupuesto planificado", f"${presupuesto_total:,.2f}")

    # Próxima acción y estado de las etapas.
    st.markdown("### Qué necesita atención")
    col_next, col_stages = st.columns([1.1, 1.4], gap="large")
    with col_next:
        with st.container(border=True):
            st.markdown("#### Siguiente paso recomendado")
            st.write(mensaje_siguiente or "Revisa el estado de los módulos para identificar el siguiente paso.")
            st.caption("La recomendación se obtiene del avance registrado en la planificación.")
    with col_stages:
        with st.container(border=True):
            st.markdown("#### Progreso por etapas")
            _render_estado_modulos(hitos)

    # Situación financiera con advertencias basadas en datos existentes.
    st.markdown("### Seguimiento financiero")
    with st.container(border=True):
        if not df_pg.empty:
            f1, f2, f3 = st.columns(3)
            with f1:
                st.metric("Utilidad neta registrada", f"${utilidad_neta:,.2f}")
            with f2:
                st.metric("Presupuesto planificado", f"${presupuesto_total:,.2f}")
            with f3:
                relacion = (presupuesto_total / utilidad_neta * 100) if utilidad_neta > 0 else None
                st.metric("Presupuesto / utilidad", f"{relacion:.1f}%" if relacion is not None else "No calculable")
            if utilidad_neta > 0 and presupuesto_total > utilidad_neta:
                st.warning("El presupuesto planificado supera la utilidad neta registrada. Revisa la disponibilidad de recursos.")
            elif utilidad_neta <= 0:
                st.info("La utilidad neta registrada no permite calcular una relación presupuestaria significativa.")
            else:
                st.success("El presupuesto planificado no supera la utilidad neta registrada. Esto no sustituye una evaluación de liquidez.")
        else:
            st.info("Aún no hay un estado de pérdidas y ganancias registrado. Completa la sección de Operativización y Finanzas para habilitar este análisis.")

    # Supervisión del Director Virtual y flujo de aprobación existente.
    st.markdown("### Director Virtual")
    pending_key = f"director_pending_{empresa_id}"
    pending_action = st.session_state.get(pending_key)
    with st.container(border=True):
        st.markdown("#### 🧭 Supervisión y recomendaciones")
        st.write(
            "El Director Virtual puede ayudarte a interpretar el estado del plan y preparar propuestas. "
            "Los cambios sobre la empresa requieren autorización de un usuario con permisos de edición."
        )
        if pending_action:
            st.warning(
                f"**Pendiente de aprobación:** {pending_action.get('titulo', 'Cambio propuesto')} — "
                f"{pending_action.get('resumen', '')}"
            )
            if st.button(
                "Revisar propuesta",
                key=f"centro_btn_aprobar_{empresa_id}",
                type="primary",
                use_container_width=False,
            ):
                _modal_aprobar_accion(empresa_id, pending_key, ctx["puede_editar"])
        else:
            st.info("No tienes propuestas pendientes. Puedes abrir el Director Virtual desde el panel lateral para conversar y solicitar recomendaciones.")

    # Vista técnica adicional para consultores, sin alterar permisos efectivos.
    if perfil == "Consultor":
        st.markdown("### Panel técnico de consultoría")
        df_made = get_datos_tabla("matriz_marketing", empresa_id, "MADE")
        df_madi = get_datos_tabla("matriz_marketing", empresa_id, "MADI")
        t1, t2, t3, t4 = st.columns(4)
        t1.metric("Factores MADE", len(df_made))
        t2.metric("Factores MADI", len(df_madi))
        t3.metric("Factores PEST", len(df_pest))
        t4.metric("Factores FODA", len(df_foda))
        st.caption(
            f"Actividades operativas: {len(df_oper)} · "
            f"Misión: {'Registrada' if empresa_data.get('mision') else 'Pendiente'} · "
            f"Visión: {'Registrada' if empresa_data.get('vision') else 'Pendiente'}"
        )

    # Coherencia calculada por reglas de negocio existentes.
    st.markdown("### Coherencia entre módulos")
    score_coh, alertas_coh = auditar_coherencia_plan(empresa_id, empresa_data=empresa_data)
    with st.container(border=True):
        col_score, col_alerts = st.columns([1, 3])
        with col_score:
            st.metric("Índice de coherencia", f"{score_coh}/100")
        with col_alerts:
            if not alertas_coh:
                st.success("No se registran observaciones de coherencia.")
            else:
                for alerta in alertas_coh:
                    mensaje = f"**{alerta['modulo']}:** {alerta['mensaje']}"
                    if alerta["nivel"] == "warning":
                        st.warning(mensaje)
                    elif alerta["nivel"] == "success":
                        st.success(mensaje)
                    else:
                        st.info(mensaje)
