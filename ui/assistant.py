"""Lógica y orquestación del Director Virtual; la presentación vive en director_widget.py."""
import hashlib
import json
import uuid

import streamlit as st

from services.ai_service import consultar_director_virtual
from services.supabase_service import (supabase, get_datos_tabla, registrar_historial_director, obtener_historial_director, actualizar_estado_historial_director)
from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones
from agent.learning import construir_perfil_aprendizaje, enriquecer_recomendaciones
from agent.executive_diagnosis import construir_diagnostico_ejecutivo
from agent.work_memory import procesar_comando_memoria, relacionar_memoria_diagnostico, evaluar_evidencia_operativa
from ui.director_widget import render_director_component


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
        result = (
            supabase.table("empresas")
            .update(update_payload)
            .eq("id", empresa_id)
            .select("id,mision,vision")
            .single()
            .execute()
        )
        persisted = getattr(result, "data", None)
        if not isinstance(persisted, dict) or any(
            persisted.get(field) != value for field, value in update_payload.items()
        ):
            raise RuntimeError("Supabase no confirmó la persistencia de la cultura organizacional.")
        return "Cultura organizacional actualizada y verificada en Supabase."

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
        result = (
            supabase.table("estrategias_generadas")
            .insert(registro)
            .select("empresa_id,cuadrante,estrategia")
            .single()
            .execute()
        )
        persisted = getattr(result, "data", None)
        if not isinstance(persisted, dict) or any(
            persisted.get(field) != registro[field]
            for field in ("empresa_id", "cuadrante", "estrategia")
        ):
            raise RuntimeError("Supabase no confirmó la persistencia de la estrategia.")
        return f"Estrategia [{cuadrante}] agregada y verificada correctamente."

    raise ValueError(f"Tipo de acción no soportado: {tipo}")


def _scope_key(user_id, empresa_id, page_key, kind):
    raw = f"{user_id}|{empresa_id}|{page_key}|{kind}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return f"ep_director_{kind}_{digest}"



def _filtrar_recomendaciones_atendidas(recommendations, history):
    """Oculta solo recomendaciones cuya misma evidencia ya fue atendida o descartada."""
    handled = {
        item.get("huella") for item in history or []
        if item.get("estado") in {"atendida", "descartada"} and item.get("huella")
    }
    pending = []
    for item in recommendations or []:
        fingerprint = hashlib.sha256(
            json.dumps(
                [str(item.get("id") or ""), str(item.get("titulo") or "Hallazgo del plan").strip()[:180],
                 str(item.get("evidencia") or "").strip()[:1200]],
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()
        if fingerprint not in handled:
            pending.append(item)
    return pending

def _get_recommendations(screen_context):
    """Obtiene recomendaciones deterministas; nunca llama al modelo para dibujar la mascota."""
    try:
        observations = detectar_observaciones(screen_context or {})
        observations = priorizar_observaciones(
            observations, limite=5, page_key=(screen_context or {}).get("page_key")
        )
        return generar_recomendaciones(observations, limite=3)
    except Exception:
        return []


def render_asistente_guia(
    empresa_id,
    empresa_nombre,
    porcentaje,
    siguiente_paso,
    puede_editar=True,
    perfil_vista="Empresario",
    screen_context=None,
    user_id=None,
):
    """Monta el Director flotante y procesa eventos en el backend Python."""
    screen_context = screen_context or {}
    page_key = screen_context.get("page_key", "centro")
    session_user = st.session_state.get("user")
    authenticated_user_id = str(getattr(session_user, "id", "") or user_id or "")
    try:
        uuid.UUID(authenticated_user_id)
    except (TypeError, ValueError, AttributeError):
        authenticated_user_id = None
    user_id = str(user_id or authenticated_user_id or "usuario-sesion")
    chat_key = _scope_key(user_id, empresa_id, page_key, "chat")
    pending_key = _scope_key(user_id, empresa_id, page_key, "pending")
    dismissed_key = _scope_key(user_id, empresa_id, page_key, "dismissed")
    position_key = _scope_key(user_id, empresa_id, "global", "position")
    open_key = _scope_key(user_id, empresa_id, "global", "open")
    memory_key = _scope_key(user_id, empresa_id, "global", "work_memory")
    st.session_state.setdefault(memory_key, [])

    module = screen_context.get("modulo", "Centro Estratégico")
    diagnosis = construir_diagnostico_ejecutivo(screen_context, porcentaje)
    memory_links = relacionar_memoria_diagnostico(
        st.session_state[memory_key], diagnosis.get("prioridades", [])
    )
    operational_rows = []
    operational_data_available = False
    if authenticated_user_id and empresa_id and any(
        item.get("actividades_vinculadas")
        for item in st.session_state[memory_key] if isinstance(item, dict)
    ):
        try:
            df_operational = get_datos_tabla("operativizacion", empresa_id, strict=True)
            operational_rows = df_operational.to_dict(orient="records") if df_operational is not None else []
            operational_data_available = df_operational is not None
        except Exception:
            operational_data_available = False
    memory_evidence = evaluar_evidencia_operativa(
        st.session_state[memory_key], operational_rows, disponible=operational_data_available
    )
    history_error = None
    history = []
    if authenticated_user_id and empresa_id:
        try:
            findings = priorizar_observaciones(detectar_observaciones(screen_context), limite=20, page_key=page_key)
            registrar_historial_director(empresa_id, authenticated_user_id, generar_recomendaciones(findings, limite=20))
            history = obtener_historial_director(empresa_id, authenticated_user_id, limite=30)
            screen_context = dict(screen_context)
            screen_context["historial_seguimiento"] = [
                {
                    "titulo": item.get("titulo"),
                    "hallazgo_id": item.get("hallazgo_id"),
                    "huella": item.get("huella"),
                    "estado": item.get("estado"),
                    "modulo": item.get("modulo"),
                    "evidencia": item.get("evidencia"),
                    "recomendacion": item.get("recomendacion"),
                }
                for item in history[:30]
            ]
            screen_context["perfil_aprendizaje"] = construir_perfil_aprendizaje(history)
        except Exception as exc:
            history_error = str(exc)
    welcome = (
        f"Estoy revisando {empresa_nombre} desde el perfil {perfil_vista}.\n"
        + diagnosis["texto"]
        + "\n\nPuedo ayudarte a profundizar en cualquiera de estas prioridades."
    )
    st.session_state.setdefault(chat_key, [{"role": "assistant", "content": welcome}])
    if not any(item.get("role") == "user" for item in st.session_state[chat_key]):
        st.session_state[chat_key][0] = {"role": "assistant", "content": welcome}
    st.session_state.setdefault(position_key, None)
    st.session_state.setdefault(open_key, False)

    dismissed = set(st.session_state.get(dismissed_key, []))
    recommendations = [
        item for item in _get_recommendations(screen_context)
        if str(item.get("id")) not in dismissed
    ]
    recommendations = _filtrar_recomendaciones_atendidas(recommendations, history)
    recommendations = enriquecer_recomendaciones(recommendations, history)
    first_recommendation = recommendations[0] if recommendations else None
    # El diagnóstico general también necesita un identificador estable para poder
    # descartar su aviso cuando no existe una recomendación concreta.
    dismiss_id = (
        str(first_recommendation.get("id"))
        if first_recommendation
        else f"estado-modulo:{page_key}"
    )
    if first_recommendation:
        recommendation_title = str(first_recommendation.get("titulo") or "Prioridad detectada").strip()
        recommendation_action = str(
            first_recommendation.get("recomendacion") or first_recommendation.get("detalle") or ""
        ).strip()
        evidence = str(first_recommendation.get("evidencia") or "Evidencia no especificada").strip()
        confidence = str(first_recommendation.get("confianza_evidencia") or "no determinada").strip()
        historical_context = str(
            first_recommendation.get("contexto_historico") or ""
        ).strip()
        suggestion_text = (
            f"{recommendation_title}. {recommendation_action} "
            f"Evidencia: {evidence} Confianza: {confidence}."
        )
        if historical_context:
            suggestion_text += f" Contexto histórico: {historical_context}"
        priority_label = f"PRIORIDAD {str(first_recommendation.get('severidad') or 'EN REVISIÓN').upper()}"
    else:
        # No sustituir una recomendación descartada por un aviso genérico
        # inmediatamente después del cierre.
        suggestion_text = "" if dismissed else diagnosis["titular"]
        priority_label = "ESTADO DEL MÓDULO"

    # Primero se muestran preguntas específicas de la pantalla activa.
    # El diagnóstico general y el seguimiento siguen disponibles como accesos secundarios.
    quick_questions = (screen_context.get("preguntas_rapidas") or [
        ("¿Qué hago ahora?", "¿Qué debería priorizar en esta pantalla y por qué?"),
        ("Detectar mejoras", "Analiza los datos de este módulo y señala oportunidades de mejora."),
    ]) + [
        ("Diagnóstico ejecutivo", "Prepara un diagnóstico ejecutivo actualizado del plan. Expón el estado general, las tres prioridades principales, sus evidencias y las limitaciones de los datos. No inventes indicadores ni porcentajes."),
        ("Seguimiento", "seguimiento"),
    ]
    pending_action = st.session_state.get(pending_key)
    pending_view = None
    if isinstance(pending_action, dict):
        pending_view = {
            "title": str(pending_action.get("titulo") or "Propuesta pendiente")[:160],
            "summary": str(pending_action.get("resumen") or "Revisa los detalles antes de aprobar.")[:500],
            "details": json.dumps(pending_action.get("datos", {}), ensure_ascii=False, indent=2)[:3000],
        }

    component_key = _scope_key(user_id, empresa_id, "global", "component")
    result = render_director_component(
        {
            "company": str(empresa_nombre or "Empresa"),
            "module": str(module),
            "route_label": " → ".join(screen_context.get("ruta_reciente", [])[-4:]),
            "progress": int(porcentaje or 0),
            "suggestion": suggestion_text,
            "priority_label": priority_label,
            "diagnosis_status": str(diagnosis.get("estado") or "Estado no disponible"),
            "dismiss_id": dismiss_id,
            "messages": st.session_state[chat_key][-18:],
            "work_memory": st.session_state[memory_key][-8:],
            "memory_links": memory_links,
            "memory_evidence": memory_evidence,
            "suggestions": [
                {"label": str(label)[:45], "prompt": str(prompt)[:1000]}
                for label, prompt in quick_questions[:3]
            ],
            "pending": pending_view,
            "can_edit": bool(puede_editar),
            "position": st.session_state[position_key],
            "open": st.session_state[open_key],
        },
        key=component_key,
    )

    if getattr(result, "position", None):
        position = result.position
        if isinstance(position, dict) and "x" in position and "y" in position:
            st.session_state[position_key] = {
                "x": max(0, min(float(position["x"]), 10000)),
                "y": max(0, min(float(position["y"]), 10000)),
            }
    if getattr(result, "open", None) is not None:
        st.session_state[open_key] = bool(result.open)

    clear_event = getattr(result, "clear", None)
    if clear_event:
        st.session_state[chat_key] = [{"role": "assistant", "content": welcome}]
        st.session_state.pop(pending_key, None)
        st.rerun()

    dismiss_event = getattr(result, "dismiss", None)
    if dismiss_event:
        dismissed.add(str(dismiss_event))
        st.session_state[dismissed_key] = sorted(dismissed)
        st.session_state[_scope_key(user_id, empresa_id, page_key, "toast_hidden")] = True
        st.rerun()

    reject_event = getattr(result, "reject", None)
    if reject_event:
        st.session_state.pop(pending_key, None)
        st.rerun()

    approve_event = getattr(result, "approve", None)
    if approve_event:
        if not puede_editar:
            st.session_state[chat_key].append({
                "role": "assistant",
                "content": "Tu permiso actual es de lectura. No puedo aplicar cambios desde este perfil.",
            })
        elif pending_action:
            try:
                message = _aplicar_accion_aprobada(
                    empresa_id, pending_action, puede_editar=puede_editar
                )
                st.session_state[chat_key].append({"role": "assistant", "content": message})
                st.session_state.pop(pending_key, None)
            except Exception as exc:
                st.session_state[chat_key].append({
                    "role": "assistant",
                    "content": f"No se pudo aplicar la propuesta: {exc}",
                })
        st.rerun()

    send_event = getattr(result, "send", None)
    request_id = None
    query = send_event
    if isinstance(send_event, dict):
        request_id = str(send_event.get("request_id") or "")
        query = send_event.get("prompt")
    if isinstance(query, str) and query.strip():
        query = query.strip()[:3000]
        # Evita procesar dos veces el mismo evento si Streamlit repite un rerun.
        last_request_key = _scope_key(user_id, empresa_id, page_key, "last_request")
        if request_id and st.session_state.get(last_request_key) == request_id:
            return
        if request_id:
            st.session_state[last_request_key] = request_id
        st.session_state[chat_key].append({"role": "user", "content": query})
        memory_answer, updated_memory = procesar_comando_memoria(
            query, st.session_state[memory_key], memory_evidence
        )
        if memory_answer is not None:
            st.session_state[memory_key] = updated_memory
            st.session_state[chat_key].append({
                "role": "assistant", "content": memory_answer
            })
            st.session_state[chat_key] = st.session_state[chat_key][-30:]
            st.session_state[open_key] = True
            st.rerun()
        try:
            normalized_query = query.strip()
            if normalized_query.lower() in {"seguimiento", "ver historial", "historial", "consultar seguimiento"}:
                if not authenticated_user_id:
                    answer = "Para consultar un historial persistente debes iniciar sesión con una cuenta válida."
                elif history_error:
                    answer = "No pude consultar el historial. Verifica que se haya aplicado la migración SQL 05_director_historial.sql y que los permisos estén configurados."
                elif not history:
                    answer = "Todavía no hay recomendaciones registradas en el historial de esta empresa y usuario."
                else:
                    groups = {"pendiente": [], "en_revision": [], "atendida": [], "descartada": []}
                    for entry in history:
                        groups.setdefault(entry.get("estado", "pendiente"), []).append(entry)
                    lines = ["SEGUIMIENTO DEL DIRECTOR VIRTUAL"]
                    for state, label in (("pendiente", "Pendientes"), ("en_revision", "En revisión"), ("atendida", "Atendidas"), ("descartada", "Descartadas")):
                        lines.append(f"\n{label}: {len(groups.get(state, []))}")
                        for entry in groups.get(state, [])[:8]:
                            lines.append(f"- Código {entry.get('id')}: {entry.get('titulo')} · {entry.get('modulo') or 'Plan'}")
                    lines.append("\nPara cambiar un estado, escribe: estado [código] atendida, estado [código] en_revision o estado [código] descartada.")
                    answer = "\n".join(lines)
                st.session_state[chat_key].append({"role": "assistant", "content": answer})
                st.session_state[chat_key] = st.session_state[chat_key][-30:]
                st.session_state[open_key] = True
                st.rerun()
            if normalized_query.lower().startswith("estado "):
                parts = normalized_query.split()
                if len(parts) == 3 and authenticated_user_id:
                    try:
                        updated = actualizar_estado_historial_director(empresa_id, authenticated_user_id, parts[1], parts[2].lower())
                        answer = f"Seguimiento actualizado: {updated['estado']}."
                    except Exception as exc:
                        answer = f"No pude actualizar el seguimiento: {exc}"
                else:
                    answer = "Formato no válido. Usa: estado [código] atendida, estado [código] en_revision o estado [código] descartada."
                st.session_state[chat_key].append({"role": "assistant", "content": answer})
                st.session_state[chat_key] = st.session_state[chat_key][-30:]
                st.session_state[open_key] = True
                st.rerun()
            response = consultar_director_virtual(
                query,
                empresa_id,
                porcentaje,
                siguiente_paso,
                st.session_state[chat_key],
                perfil_vista=perfil_vista,
                screen_context=screen_context,
            )
            answer = (
                response.get("respuesta")
                if isinstance(response, dict) else None
            ) or "No se recibió una respuesta del Director Virtual."
            st.session_state[chat_key].append({"role": "assistant", "content": str(answer)})
            proposed_action = response.get("accion_propuesta") if isinstance(response, dict) else None
            if isinstance(proposed_action, dict) and proposed_action.get("tipo"):
                st.session_state[pending_key] = proposed_action
        except Exception as exc:
            st.session_state[chat_key].append({
                "role": "assistant",
                "content": f"No pude completar la consulta: {exc}",
            })
        st.session_state[chat_key] = st.session_state[chat_key][-30:]
        st.session_state[open_key] = True
        st.rerun()
