import streamlit as st

from services.ai_service import construir_contexto_empresa, generar_respuesta_ia


def _responder_guia(pregunta, empresa_id, porcentaje, siguiente_paso, historial):
    contexto_empresa = construir_contexto_empresa(empresa_id)
    historial_texto = "\n".join(
        f"{'Usuario' if m['role'] == 'user' else 'Guía'}: {m['content']}"
        for m in historial[-6:]
    )

    system_inst = (
        "Eres 'Estratega Guía', un mentor estratégico amigable, cercano y práctico dentro de la app "
        "Estratega Pro UG-UCE. Tu objetivo es ayudar al usuario paso a paso sin abrumarlo, "
        "explicar conceptos (MADE, MADI, PEST, FODA Cruzado, CMI, Semaforización, P&G, VPN, C-B) "
        "en lenguaje sencillo y darle ejemplos concretos adaptados a su empresa. "
        "Sé cálido, claro y conciso (máximo 160 palabras salvo que pidan más detalle)."
    )

    prompt = f"""CONTEXTO DE LA EMPRESA ACTUAL:
{contexto_empresa}

PROGRESO ACTUAL DEL PLAN: {porcentaje}%
{siguiente_paso}

HISTORIAL RECIENTE:
{historial_texto}

PREGUNTA DEL USUARIO:
{pregunta}

Responde de forma amigable, útil y aterrizada al caso real de esta empresa."""

    return generar_respuesta_ia(prompt, system_instruction=system_inst, temperature=0.5)


def render_asistente_guia(empresa_id, empresa_nombre, porcentaje, siguiente_paso):
    """Renderiza el asistente guía amigable en un panel colapsable del sidebar."""
    chat_key = f"guia_chat_{empresa_id}"
    if chat_key not in st.session_state:
        st.session_state[chat_key] = [
            {
                "role": "assistant",
                "content": (
                    f"¡Hola! Soy tu **Estratega Guía** 👋. Veo que estás trabajando en "
                    f"**{empresa_nombre}** (avance: **{porcentaje}%**). "
                    "Pregúntame cualquier duda sobre qué llenar, cómo interpretar un gráfico o cómo mejorar tus resultados."
                ),
            }
        ]

    with st.expander("🤖 Estratega Guía (Asistente)", expanded=False):
        st.caption("Tu copiloto amigable para completar el plan estratégico.")

        # Preguntas rápidas (1 clic)
        preguntas_rapidas = [
            ("📍 ¿Qué hago ahora?", "¿Qué paso me recomiendas hacer ahora según mi avance actual y por qué?"),
            ("📊 ¿MADE vs MADI?", "Explícame de forma sencilla la diferencia entre MADE, MADI y PEST con ejemplos de mi giro."),
            ("🎯 Estrategias reales", "¿Cómo puedo hacer que mis estrategias FODA y el CMI sean más realistas para mi empresa?"),
            ("💰 VPN y C-B", "¿Cómo interpreto el VPN, la relación Costo-Beneficio y el Payback en la pestaña 7?"),
        ]

        col_q1, col_q2 = st.columns(2)
        pregunta_seleccionada = None
        for idx, (label, texto_q) in enumerate(preguntas_rapidas):
            target_col = col_q1 if idx % 2 == 0 else col_q2
            with target_col:
                if st.button(label, key=f"quick_q_{empresa_id}_{idx}", use_container_width=True):
                    pregunta_seleccionada = texto_q

        # Historial reciente
        for msg in st.session_state[chat_key][-6:]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # Formulario de pregunta libre
        with st.form(key=f"form_guia_{empresa_id}", clear_on_submit=True):
            pregunta_libre = st.text_input(
                "Escribe tu duda",
                placeholder="Ej: ¿Qué KPI pongo en mi plan?",
                label_visibility="collapsed",
            )
            col_b1, col_b2 = st.columns([3, 1])
            with col_b1:
                enviar = st.form_submit_button("Enviar", type="primary", use_container_width=True)
            with col_b2:
                limpiar = st.form_submit_button("🧹", help="Limpiar conversación", use_container_width=True)

        if limpiar:
            st.session_state.pop(chat_key, None)
            st.rerun()

        consulta = pregunta_seleccionada or (pregunta_libre.strip() if enviar and pregunta_libre.strip() else None)
        if consulta:
            st.session_state[chat_key].append({"role": "user", "content": consulta})
            with st.spinner("Pensando..."):
                respuesta = _responder_guia(
                    consulta,
                    empresa_id,
                    porcentaje,
                    siguiente_paso,
                    st.session_state[chat_key],
                )
            st.session_state[chat_key].append({"role": "assistant", "content": respuesta})
            st.rerun()
