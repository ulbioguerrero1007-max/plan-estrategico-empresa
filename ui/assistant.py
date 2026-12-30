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


@st.dialog("🧭 Director Virtual", width="large")
def _dialog_director_virtual(
    empresa_id,
    empresa_nombre,
    porcentaje,
    siguiente_paso,
    puede_editar,
    perfil_vista,
    screen_context=None,
):
    """Ventana bajo demanda con contexto del módulo activo."""

    chat_key = f"guia_chat_{empresa_id}"
    pending_key = f"director_pending_{empresa_id}"

    mensaje_bienvenida = {
        "role": "assistant",
        "content": (
            f"¡Hola! Soy tu **Director Virtual** (perfil **{perfil_vista}**). "
            f"Estamos revisando **{empresa_nombre}** (avance: **{porcentaje}%**). "
            "Puedo resolver dudas o preparar propuestas para que tú decidas."
        ),
    }
    if chat_key not in st.session_state:
        st.session_state[chat_key] = [mensaje_bienvenida]

    screen_context = screen_context or {}
    modulo_actual = screen_context.get("modulo", "Centro Estratégico")
    tablas_contexto = screen_context.get("datos_pantalla", {})
    total_registros = sum(
        int(info.get("registros", 0))
        for info in tablas_contexto.values()
        if isinstance(info, dict)
    )
    st.caption(
        f"Contexto activo: **{modulo_actual}** · "
        f"{total_registros} registros consultados para esta empresa. "
        "Ningún cambio se guarda sin tu aprobación."
    )

    # Los contenedores se reservan antes del formulario para conservar el orden visual.
    propuesta_container = st.container()
    st.markdown("**Sugerencias para esta pantalla**")
    preguntas_rapidas = screen_context.get("preguntas_rapidas") or [
        ("¿Qué hago ahora?", "¿Qué paso me recomiendas hacer ahora según mi avance actual y por qué?"),
        ("Revisar mi plan", "¿Qué aspectos debería revisar para mejorar la coherencia de mi plan?"),
    ]
    cols = st.columns(2)
    pregunta_seleccionada = None
    for idx, (label, texto_q) in enumerate(preguntas_rapidas):
        with cols[idx % 2]:
            if st.button(label, key=f"dialog_quick_{empresa_id}_{idx}", use_container_width=True):
                pregunta_seleccionada = texto_q

    chat_container = st.container()
    with st.form(key=f"dialog_form_guia_{empresa_id}", clear_on_submit=True):
        pregunta_libre = st.text_input(
            "Escribe tu consulta",
            placeholder="Ej.: ¿Qué debería priorizar para mejorar mis ventas?",
        )
        enviar = st.form_submit_button("Enviar consulta", type="primary", use_container_width=True)

    consulta = pregunta_seleccionada or (
        pregunta_libre.strip() if enviar and pregunta_libre.strip() else None
    )
    if consulta:
        st.session_state[chat_key].append({"role": "user", "content": consulta})
        try:
            with st.spinner("Analizando la información de tu empresa..."):
                resultado = consultar_director_virtual(
                    consulta,
                    empresa_id,
                    porcentaje,
                    siguiente_paso,
                    st.session_state[chat_key],
                    perfil_vista=perfil_vista,
                    screen_context=screen_context,
                )
            respuesta = resultado.get("respuesta") or "No se recibió una respuesta del Director Virtual."
            st.session_state[chat_key].append({"role": "assistant", "content": respuesta})
            accion = resultado.get("accion_propuesta")
            if isinstance(accion, dict) and accion.get("tipo"):
                st.session_state[pending_key] = accion
        except Exception as exc:
            st.session_state[chat_key].append({
                "role": "assistant",
                "content": f"No pude completar la consulta. Detalle: {exc}",
            })

    # La propuesta se presenta después de procesar la consulta, sin forzar un rerun completo.
    accion_pendiente = st.session_state.get(pending_key)
    if accion_pendiente:
        with propuesta_container:
            st.warning(f"**Propuesta pendiente:** {accion_pendiente.get('titulo', 'Cambio propuesto')}")
            st.write(accion_pendiente.get("resumen", ""))
            with st.expander("Ver detalles de la propuesta"):
                st.json(accion_pendiente.get("datos", {}))
            if puede_editar:
                col_aprobar, col_rechazar = st.columns(2)
                with col_aprobar:
                    if st.button(
                        "Aprobar y aplicar",
                        key=f"dialog_approve_{empresa_id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        try:
                            mensaje = _aplicar_accion_aprobada(empresa_id, accion_pendiente)
                            st.session_state.pop(pending_key, None)
                            st.success(mensaje)
                        except Exception as exc:
                            st.error(f"No se pudo aplicar la propuesta: {exc}")
                with col_rechazar:
                    if st.button(
                        "Rechazar propuesta",
                        key=f"dialog_reject_{empresa_id}",
                        use_container_width=True,
                    ):
                        st.session_state.pop(pending_key, None)
            else:
                st.info("Tu permiso actual es de solo lectura. Puedes revisar la propuesta, pero no aprobar cambios.")

    limpiar = st.button("Limpiar conversación", key=f"dialog_clear_{empresa_id}")
    if limpiar:
        st.session_state[chat_key] = [mensaje_bienvenida]
        st.session_state.pop(pending_key, None)

    # Se dibuja al final dentro del espacio reservado, con los mensajes recién recibidos.
    with chat_container:
        for msg in st.session_state[chat_key][-8:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

def render_asistente_guia(
    empresa_id,
    empresa_nombre,
    porcentaje,
    siguiente_paso,
    puede_editar=True,
    perfil_vista="Empresario",
    screen_context=None,
):
    """Muestra un acceso compacto contextual; el chat aparece al solicitarlo."""
    pending_key = f"director_pending_{empresa_id}"
    pendiente = st.session_state.get(pending_key)
    etiqueta = "🧭 Director Virtual"
    if pendiente:
        etiqueta += " · 1 propuesta pendiente"

    col_btn, col_hint = st.columns([1, 3])
    with col_btn:
        abrir = st.button(
            etiqueta,
            key=f"open_director_virtual_{empresa_id}",
            type="secondary",
            help="Abrir el asistente estratégico",
        )
    with col_hint:
        st.caption("Asesoría estratégica disponible cuando la necesites.")
    if abrir:
        _dialog_director_virtual(
            empresa_id,
            empresa_nombre,
            porcentaje,
            siguiente_paso,
            puede_editar,
            perfil_vista,
            screen_context,
        )
