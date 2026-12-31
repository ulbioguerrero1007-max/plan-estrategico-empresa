"""Lógica y orquestación del Director Virtual; la presentación vive en director_widget.py."""
import hashlib
import json

import streamlit as st

from services.ai_service import consultar_director_virtual
from services.supabase_service import supabase
from agent.observations import detectar_observaciones
from agent.prioritization import priorizar_observaciones
from agent.recommendation_engine import generar_recomendaciones
from agent.executive_diagnosis import construir_diagnostico_ejecutivo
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
    user_id = str(user_id or "usuario-sesion")
    chat_key = _scope_key(user_id, empresa_id, page_key, "chat")
    pending_key = _scope_key(user_id, empresa_id, page_key, "pending")
    dismissed_key = _scope_key(user_id, empresa_id, page_key, "dismissed")
    position_key = _scope_key(user_id, empresa_id, "global", "position")
    open_key = _scope_key(user_id, empresa_id, "global", "open")

    module = screen_context.get("modulo", "Centro Estratégico")
    diagnosis = construir_diagnostico_ejecutivo(screen_context, porcentaje)
    welcome = (
        f"Estoy revisando {empresa_nombre} desde el perfil {perfil_vista}.\\n"
        + diagnosis["texto"]
        + "\\n\\nPuedo ayudarte a profundizar en cualquiera de estas prioridades."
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
    first_recommendation = recommendations[0] if recommendations else None
    suggestion_text = (
        str(first_recommendation.get("recomendacion") or first_recommendation.get("detalle") or "")
        if first_recommendation else diagnosis["titular"]
    )
    quick_questions = [
        ("Diagnóstico ejecutivo", "Prepara un diagnóstico ejecutivo actualizado del plan. Expón el estado general, las tres prioridades principales, sus evidencias y las limitaciones de los datos. No inventes indicadores ni porcentajes."),
    ] + (screen_context.get("preguntas_rapidas") or [
        ("¿Qué hago ahora?", "¿Qué debería priorizar en esta pantalla y por qué?"),
        ("Detectar mejoras", "Analiza los datos de este módulo y señala oportunidades de mejora."),
    ])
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
            "progress": int(porcentaje or 0),
            "suggestion": suggestion_text,
            "dismiss_id": first_recommendation.get("id") if first_recommendation else None,
            "messages": st.session_state[chat_key][-18:],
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

    query = getattr(result, "send", None)
    if isinstance(query, str) and query.strip():
        query = query.strip()[:3000]
        st.session_state[chat_key].append({"role": "user", "content": query})
        try:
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
