import html

import pandas as pd
import streamlit as st

from services.automation_service import auditar_coherencia_plan
from services.supabase_service import get_datos_tabla
from ui.context import get_active_context
from utils.foda_utils import analizar_foda_peso


def _panel(titulo, subtitulo="", contenido=""):
    st.markdown(
        f"""
        <section class="ep-panel">
            <div class="ep-panel-title">{html.escape(str(titulo))}</div>
            <div class="ep-panel-sub">{html.escape(str(subtitulo))}</div>
            {contenido}
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_centro_estrategico():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_data = ctx["empresa_data"]
    perfil = ctx.get("perfil_vista", "Empresario")
    porcentaje, hitos, mensaje_siguiente = ctx["progreso_res"]

    st.markdown(
        """
        <div style="display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:4px 0 18px;">
            <div>
                <div class="ep-section-kicker">Business intelligence · visión ejecutiva</div>
                <h1 style="font-size:1.8rem;margin:0;">Centro Estratégico</h1>
                <div style="color:#718586;font-size:.88rem;margin-top:4px;">Una lectura clara del estado, las prioridades y los resultados del plan.</div>
            </div>
            <div style="background:#e4f1ec;border:1px solid #d5e7df;color:#176B68;padding:7px 12px;border-radius:999px;font-size:.76rem;font-weight:800;">VISTA {html.escape(str(perfil).upper())}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Se consultan las mismas fuentes existentes; no se crean ni alteran registros.
    df_foda = get_datos_tabla("foda_cruzado", empresa_id)
    df_pest = get_datos_tabla("matrices", empresa_id, tipo_matriz_filter="PEST")
    df_est = get_datos_tabla("estrategias_generadas", empresa_id)
    df_oper = get_datos_tabla("operativizacion", empresa_id)
    df_pg = get_datos_tabla("perdida_ganancia", empresa_id)

    _, _, estrategia_principal, _ = analizar_foda_peso(df_foda)
    pest_score = float(pd.to_numeric(df_pest.get("valor_ponderado", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if not df_pest.empty else 0.0
    presupuesto_total = float(pd.to_numeric(df_oper.get("costo", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if not df_oper.empty else 0.0
    utilidad_neta = float(pd.to_numeric(df_pg.get("utilidad_neta", pd.Series(dtype=float)), errors="coerce").fillna(0).iloc[0]) if not df_pg.empty else 0.0

    # Resumen de indicadores: tarjetas nativas con datos reales.
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.metric("Postura estratégica", estrategia_principal or "Pendiente")
    with k2:
        st.metric("Entorno externo · PEST", f"{pest_score:.2f}" if pest_score > 0 else "Sin datos",
                  delta="Favorable" if pest_score > 2.5 else ("Desafiante" if pest_score > 0 else None))
    with k3:
        st.metric("Estrategias registradas", f"{len(df_est)}")
    with k4:
        st.metric("Presupuesto operativo", f"${presupuesto_total:,.2f}" if not df_oper.empty else "Sin datos")

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.12, .88], gap="large")

    with left:
        st.markdown('<div class="ep-section-kicker">Prioridad inmediata</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="ep-callout"><div class="ep-callout-label">Siguiente mejor paso</div>'
            f'<div class="ep-callout-text">{html.escape(str(mensaje_siguiente).replace("**", "").replace("*", ""))}</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:15px'></div>", unsafe_allow_html=True)
        contenido = "".join(
            f'<div class="ep-step"><span class="ep-step-name">{html.escape(str(h["nombre"]))}</span>'
            f'<span class="ep-status {"ep-status-ok" if h["ok"] else "ep-status-pending"}">'
            f'{"COMPLETADO" if h["ok"] else "PENDIENTE"}</span></div>'
            for h in hitos
        )
        _panel("Avance por etapas", f"{sum(1 for h in hitos if h['ok'])} de {len(hitos)} etapas completadas", contenido)

    with right:
        st.markdown('<div class="ep-section-kicker">Control de resultados</div>', unsafe_allow_html=True)
        if utilidad_neta != 0:
            ratio = (presupuesto_total / utilidad_neta) * 100 if utilidad_neta else 0
            estado_fin = "El presupuesto supera la utilidad neta registrada." if presupuesto_total > utilidad_neta else f"El presupuesto equivale al {ratio:.1f}% de la utilidad neta."
            color_fin = "#B47B28" if presupuesto_total > utilidad_neta else "#176B68"
            finanzas_html = (
                f'<div class="ep-number">${utilidad_neta:,.2f}</div>'
                f'<div class="ep-muted">Utilidad neta registrada</div>'
                f'<div style="height:13px"></div><div style="background:#edf3f0;border-radius:99px;height:8px;overflow:hidden;">'
                f'<div style="width:{max(0,min(100,ratio)):.1f}%;height:8px;background:#16A394;border-radius:99px;"></div></div>'
                f'<div style="color:{color_fin};font-size:.82rem;font-weight:700;margin-top:10px;">{html.escape(estado_fin)}</div>'
            )
        else:
            finanzas_html = '<div class="ep-number">Sin datos</div><div class="ep-muted">Registra el Estado de Pérdidas y Ganancias para habilitar este indicador.</div>'
        _panel("Salud financiera", "Lectura basada en los registros disponibles", finanzas_html)

        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        coherencia_score, alertas_coherencia = auditar_coherencia_plan(empresa_id, empresa_data=empresa_data)
        estado_coherencia = "Revisión necesaria" if any(a.get("nivel") == "warning" for a in alertas_coherencia) else "Sin alertas críticas"
        color_coherencia = "#B47B28" if estado_coherencia == "Revisión necesaria" else "#176B68"
        coherencia_html = (
            f'<div style="display:flex;align-items:baseline;gap:8px;"><span class="ep-number">{coherencia_score}</span>'
            f'<span class="ep-muted">/ 100 puntos</span></div>'
            f'<div style="background:#edf3f0;border-radius:99px;height:8px;overflow:hidden;margin:9px 0 10px;">'
            f'<div style="width:{max(0,min(100,int(coherencia_score)))}%;height:8px;background:#16A394;border-radius:99px;"></div></div>'
            f'<div style="color:{color_coherencia};font-size:.82rem;font-weight:700;">{estado_coherencia}</div>'
        )
        _panel("Coherencia del plan", "Consistencia entre los módulos estratégicos", coherencia_html)

    if alertas_coherencia:
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.markdown('<div class="ep-section-kicker">Observaciones del sistema</div>', unsafe_allow_html=True)
        for alerta in alertas_coherencia:
            mensaje = f"**{alerta['modulo']}:** {alerta['mensaje']}"
            if alerta["nivel"] == "warning":
                st.warning(mensaje)
            elif alerta["nivel"] == "success":
                st.success(mensaje)
            else:
                st.info(mensaje)

    if perfil == "Consultor":
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.markdown('<div class="ep-section-kicker">Herramientas profesionales</div>', unsafe_allow_html=True)
        df_made = get_datos_tabla("matriz_marketing", empresa_id, "MADE")
        df_madi = get_datos_tabla("matriz_marketing", empresa_id, "MADI")
        c1, c2, c3 = st.columns(3)
        c1.metric("Factores PEST", len(df_pest))
        c2.metric("Factores FODA", len(df_foda))
        c3.metric("Matriz MADE / MADI", f"{len(df_made)} / {len(df_madi)}")
