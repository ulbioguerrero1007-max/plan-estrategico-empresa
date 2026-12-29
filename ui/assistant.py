import streamlit as st

from services.ai_service import consultar_director_virtual
from services.supabase_service import supabase


def _aplicar_accion_aprobada(empresa_id, accion):
    """Ejecuta en Supabase una acción previamente aprobada por el usuario."""
    tipo = accion.get("tipo")
    datos = accion.get("datos") or {}

    if tipo == "actualizar_cultura":
        update_payload = {}
        if datos.get("mision"):
            update_payload["mision"] = str(datos["mision"]).strip()
        if datos.get("vision"):
            update_payload["vision"] = str(datos["vision"]).strip()
        if not update_payload:
            raise ValueError("No hay campos de cultura válidos para actualizar.")
        supabase.table("empresas").update(update_payload).eq("id", empresa_id).execute()
        return "Cultura organizacional actualizada en Supabase."

    if tipo == "agregar_estrategia":
        cuad = str(datos.get("cuadrante", "FO")).strip().upper()
        if cuad not in ("FO", "FA", "DO", "DA"):
            cuad = "FO"
        registro = {
            "empresa_id": empresa_id,
            "cuadrante": cuad,
            "estrategia": str(datos.get("estrategia", "")).strip()[:200],
            "importancia": str(datos.get("importancia", "Alta")).strip(),
            "actividades": str(datos.get("actividades", "Implementar; Medir; Ajustar; Capacitar; Reportar")).strip(),
            "plan_asignado": str(datos.get("plan_asignado", "Plan Operativo")).strip(),
        }
        if not registro["estrategia"]:
            raise ValueError("La estrategia propuesta está vacía.")
        supabase.table("estrategias_generadas").insert(registro).execute()
        return f"Estrategia [{cuad}] agregada correctamente."

    raise ValueError(f"Tipo de acción no soportado: {tipo}")


@st.dialog("🛡️ Aprobar Acción del Director Virtual")
def _modal_aprobar_accion(empresa_id, pending_key, puede_editar):
    accion = st.session_state.get(pending_key)
    if not accion:
        st.info("No hay acciones pendientes.")
        return

    st.subheader(accion.get("titulo", "Acción propuesta"))
    st.write(accion.get("resumen", ""))
    st.json(accion.get("datos", {}))

    if not puede_editar:
        st.warning("Tu rol actual es **Lector**. Solo un Propietario o Editor puede aprobar cambios.")
        if st.button("Cerrar", use_container_width=True):
            st.rerun()
        return

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Aprobar y Aplicar", type="primary", use_container_width=True):
            try:
                msg = _aplicar_accion_aprobada(empresa_id, accion)
                st.session_state.pop(pending_key, None)
                st.success(msg)
                st.rerun()
            except Exception as e:
                st.error(f"Error al aplicar acción: {e}")
    with col2:
        if st.button("❌ Rechazar", use_container_width=True):
            st.session_state.pop(pending_key, None)
            st.rerun()


def render_asistente_guia(
    empresa_id,
    empresa_nombre,
    porcentaje,
    siguiente_paso,
    puede_editar=True,
    perfil_vista="Empresario",
):
    """Renderiza el Director Virtual con memoria de sesión y flujo de aprobaciones."""
    chat_key = f"guia_chat_{empresa_id}"
    pending_key = f"director_pending_{empresa_id}"

    if chat_key not in st.session_state:
        st.session_state[chat_key] = [
            {
                "role": "assistant",
                "content": (
                    f"¡Hola! Soy tu **Director Virtual** 👋 (perfil **{perfil_vista}**). "
                    f"Estamos revisando **{empresa_nombre}** (avance: **{porcentaje}%**). "
                    "Puedo resolver dudas o proponerte mejoras listas para tu aprobación."
                ),
            }
        ]

    with st.expander("🤖 Director Virtual (Guía y Aprobaciones)", expanded=False):
        st.caption("Supervisión inteligente: sugiere ajustes y pide tu autorización antes de guardar.")

        if st.session_state.get(pending_key):
            st.warning(f"⏳ Acción pendiente: **{st.session_state[pending_key].get('titulo', 'Cambio propuesto')}**")
            if st.button("🛡️ Revisar y Aprobar", key=f"btn_open_modal_{empresa_id}", type="primary", use_container_width=True):
                _modal_aprobar_accion(empresa_id, pending_key, puede_editar)

        preguntas_rapidas = [
            ("📍 ¿Qué hago ahora?", "¿Qué paso me recomiendas hacer ahora según mi avance actual y por qué?"),
            ("✨ Mejorar Misión/Visión", "Redacta una propuesta realista de Misión y Visión mejoradas para mi empresa y envíamela para aprobar."),
            ("🎯 Sugerir 1 estrategia", "Propón una estrategia concreta de alto impacto para mi empresa y envíamela para aprobar."),
            ("💰 VPN y C-B", "¿Cómo interpreto el VPN, la relación Costo-Beneficio y el Payback en mi plan?"),
        ]

        col_q1, col_q2 = st.columns(2)
        pregunta_seleccionada = None
        for idx, (label, texto_q) in enumerate(preguntas_rapidas):
            target_col = col_q1 if idx % 2 == 0 else col_q2
            with target_col:
                if st.button(label, key=f"quick_q_{empresa_id}_{idx}", use_container_width=True):
                    pregunta_seleccionada = texto_q

        for msg in st.session_state[chat_key][-6:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        with st.form(key=f"form_guia_{empresa_id}", clear_on_submit=True):
            pregunta_libre = st.text_input(
                "Escribe tu consulta al Director Virtual",
                placeholder="Ej: Propón un KPI realista para ventas...",
                label_visibility="collapsed",
            )
            col_b1, col_b2 = st.columns([3, 1])
            with col_b1:
                enviar = st.form_submit_button("Enviar", type="primary", use_container_width=True)
            with col_b2:
                limpiar = st.form_submit_button("🧹", help="Limpiar conversación", use_container_width=True)

        if limpiar:
            st.session_state.pop(chat_key, None)
            st.session_state.pop(pending_key, None)
            st.rerun()

        consulta = pregunta_seleccionada or (pregunta_libre.strip() if enviar and pregunta_libre.strip() else None)
        if consulta:
            st.session_state[chat_key].append({"role": "user", "content": consulta})
            with st.spinner("Director Virtual analizando..."):
                res = consultar_director_virtual(
                    consulta,
                    empresa_id,
                    porcentaje,
                    siguiente_paso,
                    st.session_state[chat_key],
                    perfil_vista=perfil_vista,
                )
            st.session_state[chat_key].append({"role": "assistant", "content": res["respuesta"]})
            if isinstance(res.get("accion_propuesta"), dict) and res["accion_propuesta"].get("tipo"):
                st.session_state[pending_key] = res["accion_propuesta"]
            st.rerun()
