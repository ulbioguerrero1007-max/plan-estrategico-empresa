import streamlit as st

from services.ai_service import consultar_director_virtual
from services.supabase_service import supabase
from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones


def _aplicar_accion_aprobada(empresa_id, accion, puede_editar=False):
    """Ejecuta solo una acción permitida y aprobada por un usuario con edición."""
    if not puede_editar:
        raise PermissionError("Tu perfil no tiene permisos para modificar esta empresa.")
    if not supabase or not empresa_id:
        raise RuntimeError("No existe una conexión activa o el identificador de empresa es inválido.")
    if not isinstance(accion, dict):
        raise ValueError("La propuesta de acción no tiene un formato válido.")

    tipo = accion.get("tipo")
    datos = accion.get("datos")
    if not isinstance(datos, dict):
        raise ValueError("Los datos de la propuesta no tienen un formato válido.")

    if tipo == "actualizar_cultura":
        campos_permitidos = {"mision", "vision"}
        if not datos or set(datos) - campos_permitidos:
            raise ValueError("La propuesta contiene campos de cultura no permitidos.")
        update_payload = {}
        for campo, valor in datos.items():
            if not isinstance(valor, str) or not valor.strip() or len(valor) > 5000:
                raise ValueError(f"El campo {campo} debe ser texto válido de hasta 5000 caracteres.")
            update_payload[campo] = valor.strip()
        supabase.table("empresas").update(update_payload).eq("id", empresa_id).execute()
        return "Cultura organizacional actualizada en Supabase."

    if tipo == "agregar_estrategia":
        cuadrante = str(datos.get("cuadrante", "")).strip().upper()
        importancia = str(datos.get("importancia", "Alta")).strip()
        plan = str(datos.get("plan_asignado", "Plan Operativo")).strip()
        estrategia = datos.get("estrategia")
        actividades = datos.get("actividades", "")

        if cuadrante not in ("FO", "FA", "DO", "DA"):
            raise ValueError("El cuadrante debe ser FO, FA, DO o DA.")
        if importancia not in ("Alta", "Media Alta", "Media Baja", "Baja"):
            raise ValueError("El nivel de importancia no es válido.")
        planes_validos = {
            "Plan Administrativo", "Plan Operativo", "Plan Tecnológico",
            "Plan Financiero", "Plan de Monitoreo y control",
            "Plan de Mejora", "Plan de Contingencia",
        }
        if plan not in planes_validos:
            raise ValueError("El plan asignado no está permitido.")
        if not isinstance(estrategia, str) or not estrategia.strip() or len(estrategia) > 200:
            raise ValueError("La estrategia debe contener entre 1 y 200 caracteres.")
        if not isinstance(actividades, str) or len(actividades) > 3000:
            raise ValueError("Las actividades deben ser texto de hasta 3000 caracteres.")

        registro = {
            "empresa_id": empresa_id,
            "cuadrante": cuadrante,
            "estrategia": estrategia.strip(),
            "importancia": importancia,
            "actividades": actividades.strip(),
            "plan_asignado": plan,
        }
        supabase.table("estrategias_generadas").insert(registro).execute()
        return f"Estrategia [{cuadrante}] agregada correctamente."

    raise ValueError(f"Tipo de acción no soportado: {tipo}")


def render_asistente_guia(
    empresa_id,
    empresa_nombre,
    porcentaje,
    siguiente_paso,
    puede_editar=True,
    perfil_vista="Empresario",
    screen_context=None,
):
    """Panel contextual del Director Virtual integrado en el espacio de trabajo."""
    chat_key = f"guia_chat_{empresa_id}"
    pending_key = f"director_pending_{empresa_id}"
    screen_context = screen_context or {}

    modulo_actual = screen_context.get("modulo", "Centro Estratégico")
    tablas_contexto = screen_context.get("datos_pantalla", {})
    total_registros = sum(
        int(info.get("registros", 0))
        for info in tablas_contexto.values()
        if isinstance(info, dict)
    )

    mensaje_bienvenida = {
        "role": "assistant",
        "content": (
            f"Estoy revisando **{empresa_nombre}** desde el perfil **{perfil_vista}**. "
            f"El avance registrado del plan es **{porcentaje}%**. "
            "Puedo ayudarte a interpretar esta pantalla y preparar propuestas."
        ),
    }
    if chat_key not in st.session_state:
        st.session_state[chat_key] = [mensaje_bienvenida]

    st.markdown("### 🧭 Director Virtual")
    st.caption(f"Contexto: **{modulo_actual}** · {total_registros} registros consultados")
    st.caption("Las propuestas que modifican información requieren tu aprobación.")

    st.markdown("**Prioridad de trabajo**")
    st.info(siguiente_paso or "Revisa los resultados y define el siguiente objetivo.")

    # El motor local detecta hechos verificables sin llamar a Gemini en cada rerun.
    observaciones = detectar_observaciones(screen_context)
    observaciones = priorizar_observaciones(observaciones, limite=5)
    recomendaciones = generar_recomendaciones(observaciones, limite=3)
    dismissed_key = f"director_dismissed_{empresa_id}_{screen_context.get('page_key', 'centro')}"
    descartadas = set(st.session_state.get(dismissed_key, []))
    recomendaciones_visibles = [
        item for item in recomendaciones if item["id"] not in descartadas
    ]

    st.markdown("**Observaciones y recomendaciones**")
    if recomendaciones_visibles:
        for item in recomendaciones_visibles:
            nivel = item.get("severidad", "media")
            with st.container(border=True):
                st.caption(
                    f"{'Prioridad alta' if nivel == 'alta' else 'Prioridad media'}"
                    f" · {item.get('modulo', modulo_actual)}"
                    f" · Puntuación {item.get('prioridad', 0)}"
                )
                st.markdown(f"**{item['titulo']}**")
                st.write(item["detalle"])
                st.info(item["recomendacion"])
                st.caption(item["explicacion"])
                if st.button(
                    "Descartar por ahora",
                    key=f"director_dismiss_{empresa_id}_{screen_context.get('page_key', 'centro')}_{item['id']}",
                ):
                    descartadas.add(item["id"])
                    st.session_state[dismissed_key] = sorted(descartadas)
                    st.rerun()
    else:
        st.success(
            "No hay observaciones prioritarias nuevas en los datos consultados. "
            "Puedes pedir un análisis más profundo en la conversación."
        )

    accion_pendiente = st.session_state.get(pending_key)
    if accion_pendiente:
        st.warning(
            f"**Propuesta pendiente:** "
            f"{accion_pendiente.get('titulo', 'Cambio propuesto')}"
        )
        st.write(accion_pendiente.get("resumen", ""))
        with st.expander("Revisar detalles"):
            st.json(accion_pendiente.get("datos", {}))

        if puede_editar:
            col_aprobar, col_rechazar = st.columns(2)
            with col_aprobar:
                if st.button(
                    "Aprobar",
                    key=f"director_approve_{empresa_id}",
                    type="primary",
                    use_container_width=True,
                ):
                    try:
                        mensaje = _aplicar_accion_aprobada(
                            empresa_id, accion_pendiente, puede_editar=puede_editar
                        )
                        st.session_state.pop(pending_key, None)
                        st.success(mensaje)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se pudo aplicar la propuesta: {exc}")
            with col_rechazar:
                if st.button(
                    "Descartar",
                    key=f"director_reject_{empresa_id}",
                    use_container_width=True,
                ):
                    st.session_state.pop(pending_key, None)
                    st.rerun()
        else:
            st.caption("Tu permiso es de lectura: puedes revisar, pero no aprobar cambios.")

    st.markdown("**Conversación**")
    for mensaje in st.session_state[chat_key][-6:]:
        with st.chat_message(mensaje["role"]):
            st.markdown(mensaje["content"])

    preguntas_rapidas = screen_context.get("preguntas_rapidas") or [
        ("¿Qué hago ahora?", "¿Qué debería priorizar en esta pantalla y por qué?"),
        ("Detectar mejoras", "Analiza los datos de este módulo y señala oportunidades de mejora."),
    ]
    st.markdown("**Preguntas sugeridas**")
    pregunta_seleccionada = None
    for idx, (etiqueta, consulta_sugerida) in enumerate(preguntas_rapidas[:4]):
        if st.button(
            etiqueta,
            key=f"director_quick_{empresa_id}_{modulo_actual}_{idx}",
            use_container_width=True,
        ):
            pregunta_seleccionada = consulta_sugerida

    with st.form(key=f"director_form_{empresa_id}", clear_on_submit=True):
        pregunta_libre = st.text_input(
            "Consulta al Director",
            placeholder="Pregunta sobre este módulo o tu plan...",
        )
        enviar = st.form_submit_button(
            "Enviar consulta",
            type="primary",
            use_container_width=True,
        )

    consulta = pregunta_seleccionada or (
        pregunta_libre.strip() if enviar and pregunta_libre.strip() else None
    )
    if consulta:
        st.session_state[chat_key].append(
            {"role": "user", "content": consulta}
        )
        try:
            with st.spinner("Analizando el contexto de tu empresa..."):
                resultado = consultar_director_virtual(
                    consulta,
                    empresa_id,
                    porcentaje,
                    siguiente_paso,
                    st.session_state[chat_key],
                    perfil_vista=perfil_vista,
                    screen_context=screen_context,
                )
            respuesta = (
                resultado.get("respuesta")
                or "No se recibió una respuesta del Director Virtual."
            )
            st.session_state[chat_key].append(
                {"role": "assistant", "content": respuesta}
            )
            accion = resultado.get("accion_propuesta")
            if isinstance(accion, dict) and accion.get("tipo"):
                st.session_state[pending_key] = accion
        except Exception as exc:
            st.session_state[chat_key].append(
                {
                    "role": "assistant",
                    "content": f"No pude completar la consulta: {exc}",
                }
            )
        st.rerun()

    if st.button(
        "Limpiar conversación",
        key=f"director_clear_{empresa_id}",
        use_container_width=True,
    ):
        st.session_state[chat_key] = [mensaje_bienvenida]
        st.session_state.pop(pending_key, None)
        st.rerun()
