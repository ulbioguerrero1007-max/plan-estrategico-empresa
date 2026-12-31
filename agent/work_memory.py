"""Memoria de trabajo explícita y local para el Director Virtual.

Los elementos se mantienen en la sesión de Streamlit y no se envían a proveedores
externos ni se presentan como hechos verificados.
"""
import re
import unicodedata
import uuid

MAX_ITEMS = 12
MAX_TEXT_LENGTH = 500
LABELS = {
    "objetivo": "OBJETIVO DECLARADO",
    "decision": "DECISIÓN DECLARADA",
    "pendiente": "PENDIENTE DECLARADO",
}


def procesar_comando_memoria(query, memoria, evidencia_operativa=None):
    """Procesa comandos explícitos; devuelve (respuesta, memoria_actualizada).

    Si el texto no es un comando de memoria reconocido, la respuesta es None.
    """
    items = [
        item for item in (memoria or [])
        if isinstance(item, dict)
        and item.get("tipo") in LABELS
        and isinstance(item.get("text"), str)
    ][-MAX_ITEMS:]
    text = str(query or "").strip()
    lowered = text.lower()

    if lowered == "limpiar memoria":
        return "La continuidad de trabajo de esta sesión se ha limpiado.", []

    if lowered in {"ver memoria", "ver continuidad", "mostrar memoria"}:
        if not items:
            return "Todavía no hay objetivos, decisiones ni pendientes guardados en esta sesión.", items
        lines = ["CONTINUIDAD DE TRABAJO · ELEMENTOS DECLARADOS"]
        for item in items:
            lines.append(
                f"- {item.get('id', '—')} · {LABELS[item['tipo']]}: {item['text']}"
            )
        lines.append("Estos elementos fueron registrados explícitamente y no representan resultados verificados.")
        return "\n".join(lines), items

    add_match = re.match(
        r"^(?:guardar|registrar)\s+(objetivo|decisi[oó]n|pendiente)\s*:\s*(.+)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if add_match:
        kind = add_match.group(1).lower()
        if kind == "decisión":
            kind = "decision"
        value = add_match.group(2).strip()
        if not value:
            return "Escribe el contenido después de los dos puntos.", items
        if len(value) > MAX_TEXT_LENGTH:
            return f"El texto supera el límite de {MAX_TEXT_LENGTH} caracteres. Resúmelo e inténtalo de nuevo.", items
        item_id = uuid.uuid4().hex[:6].upper()
        items.append({
            "id": item_id,
            "tipo": kind,
            "label": LABELS[kind],
            "text": value,
            "origen": "declarado_por_usuario",
            "estado_seguimiento": "registrado",
            "actividades_vinculadas": [],
        })
        items = items[-MAX_ITEMS:]
        return f"{LABELS[kind].capitalize()} guardado en esta sesión con código {item_id}. No se ha verificado su ejecución.", items

    if lowered in {"ver seguimiento", "seguimiento memoria", "ver continuidad"}:
        if not items:
            return "No hay elementos en la continuidad de esta sesión.", items
        labels = {"registrado": "Registrado", "en_progreso": "En progreso", "cierre_declarado": "Cierre declarado por el usuario"}
        lines = ["SEGUIMIENTO DE CONTINUIDAD · SESIÓN"]
        for item in items:
            state = labels.get(item.get("estado_seguimiento", "registrado"), "Registrado")
            lines.append(f"- {item.get('id')} · {item.get('tipo', 'nota').upper()} · {state}: {item.get('text', '')}")
            for activity in item.get("actividades_vinculadas", [])[:5]:
                lines.append(f"  Actividad vinculada: {activity}")
            if item.get("estado_seguimiento") == "cierre_declarado":
                lines.append("  Cierre declarado; no verificado automáticamente.")
            evidence_item = next((entry for entry in (evidencia_operativa or []) if entry.get("id") == str(item.get("id") or "")), None)
            for evidence in (evidence_item or {}).get("actividades", []):
                lines.append(f"  Evidencia: {evidence.get('actividad')} — {evidence.get('mensaje')}")
                if evidence.get("estado") == "registrada_en_operativizacion":
                    owner_state = "Sí" if evidence.get("responsable_registrado") else "No"
                    deadline_state = "Sí" if evidence.get("plazo_registrado") else "No"
                    lines.append(f"    Responsable registrado: {owner_state}; plazo registrado: {deadline_state}.")
        return "\n".join(lines), items

    link = re.match(r"^vincular memoria: ([A-Z0-9]{6}) a actividad: (.+)$", text, flags=re.IGNORECASE | re.DOTALL)
    if link:
        item = next((x for x in items if str(x.get("id", "")).upper() == link.group(1).upper()), None)
        activity = link.group(2).strip()
        if not item:
            return f"No encontré el código {link.group(1).upper()} en esta sesión.", items
        if not activity or len(activity) > MAX_TEXT_LENGTH:
            return f"La actividad debe tener entre 1 y {MAX_TEXT_LENGTH} caracteres.", items
        linked = item.setdefault("actividades_vinculadas", [])
        if activity.casefold() in {str(value).casefold() for value in linked}:
            return "Esa actividad ya está vinculada a este elemento.", items
        if len(linked) >= 5:
            return "Este elemento ya tiene el máximo de cinco actividades vinculadas.", items
        linked.append(activity)
        if item.get("estado_seguimiento", "registrado") == "registrado":
            item["estado_seguimiento"] = "en_progreso"
        return "Actividad vinculada. El vínculo es declarado y no confirma ejecución.", items

    status = re.match(r"^marcar (en progreso|atendido): ([A-Z0-9]{6})$", text, flags=re.IGNORECASE)
    if status:
        item = next((x for x in items if str(x.get("id", "")).upper() == status.group(2).upper()), None)
        if not item:
            return f"No encontré el código {status.group(2).upper()} en esta sesión.", items
        if status.group(1).lower() == "en progreso":
            item["estado_seguimiento"] = "en_progreso"
            return f"Elemento {item['id']} marcado en progreso por declaración del usuario.", items
        item["estado_seguimiento"] = "cierre_declarado"
        return f"Elemento {item['id']} marcado como cierre declarado; no se considera verificado.", items

    close_match = re.match(
        r"^(?:cerrar|eliminar)\s+memoria\s*:\s*([A-Z0-9]{6})$",
        text,
        flags=re.IGNORECASE,
    )
    if close_match:
        item_id = close_match.group(1).upper()
        remaining = [item for item in items if str(item.get("id", "")).upper() != item_id]
        if len(remaining) == len(items):
            return f"No encontré el código {item_id} en la memoria de esta sesión.", items
        return f"Elemento {item_id} retirado de la continuidad de esta sesión.", remaining

    return None, items



_STOPWORDS = {
    "para", "como", "desde", "hasta", "sobre", "entre", "donde", "cuando",
    "porque", "esta", "este", "estos", "estas", "todo", "toda", "todos",
    "todas", "algo", "cada", "hacer", "mejorar", "revisar", "definir",
    "registrar", "guardar", "objetivo", "decision", "pendiente", "empresa",
    "plan", "estrategico", "estrategia", "modulo", "sistema", "usuario",
    "con", "sin", "del", "las", "los", "una", "uno", "unos", "unas",
    "por", "que", "de", "la", "el", "y", "o", "en", "a", "un", "al",
}


def _tokens(text):
    normalized = unicodedata.normalize("NFKD", str(text or "").lower())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return {
        token for token in re.findall(r"[a-z0-9]{3,}", normalized)
        if token not in _STOPWORDS
    }


def relacionar_memoria_diagnostico(memoria, hallazgos, limite=8):
    """Relaciona notas declaradas con hallazgos por coincidencia textual explicable.

    No infiere causalidad ni valida resultados. Solo muestra términos compartidos
    y mantiene visibles los elementos sin coincidencia.
    """
    findings = [
        item for item in (hallazgos or [])
        if isinstance(item, dict)
    ]
    relations = []
    for note in [
        item for item in (memoria or [])
        if isinstance(item, dict)
        and item.get("tipo") in LABELS
        and isinstance(item.get("text"), str)
    ][-max(0, int(limite)):]:
        note_tokens = _tokens(note.get("text"))
        matches = []
        for finding in findings:
            searchable = " ".join(str(finding.get(field) or "") for field in (
                "titulo", "detalle", "evidencia", "recomendacion", "modulo"
            ))
            shared = sorted(note_tokens & _tokens(searchable))
            if len(shared) >= 2 or any(len(token) >= 8 for token in shared):
                matches.append({
                    "titulo": str(finding.get("titulo") or finding.get("id") or "Hallazgo")[:140],
                    "modulo": str(finding.get("modulo") or "Plan")[:80],
                    "terminos": shared[:5],
                    "id": str(finding.get("id") or ""),
                })
        relations.append({
            "id": str(note.get("id") or ""),
            "tipo": note.get("tipo"),
            "texto": str(note.get("text") or "")[:500],
            "coincidencias": matches[:3],
            "estado": "coincidencia_textual" if matches else "sin_coincidencia_textual",
        })
    return relations


def evaluar_evidencia_operativa(memoria, registros, disponible=True):
    """Contrasta actividades declaradas con filas reales de operativizacion.

    Confirma existencia y campos registrados, nunca ejecución ni cumplimiento.
    """
    if not disponible:
        return [
            {"id": str(item.get("id") or ""), "actividades": [
                {"actividad": str(activity)[:500], "estado": "fuente_no_disponible",
                 "mensaje": "No fue posible consultar la tabla operativizacion."}
                for activity in item.get("actividades_vinculadas", [])[:5]
            ]}
            for item in (memoria or []) if isinstance(item, dict)
        ]

    def normalize(value):
        value = unicodedata.normalize("NFKD", str(value or "").casefold())
        return " ".join("".join(ch for ch in value if not unicodedata.combining(ch)).split())

    rows = [row for row in (registros or []) if isinstance(row, dict)]
    results = []
    for item in (memoria or []):
        if not isinstance(item, dict):
            continue
        activity_results = []
        for activity in item.get("actividades_vinculadas", [])[:5]:
            target = normalize(activity)
            matches = [row for row in rows if target and normalize(row.get("descripcion_actividad")) == target]
            if not matches:
                activity_results.append({
                    "actividad": str(activity)[:500],
                    "estado": "sin_registro_coincidente",
                    "mensaje": "No se encontró una descripción idéntica en la tabla operativizacion consultada.",
                })
                continue
            row = matches[0]
            owner = str(row.get("responsable") or "").strip()
            deadline = str(row.get("plazo") or "").strip()
            activity_results.append({
                "actividad": str(activity)[:500],
                "estado": "registrada_en_operativizacion",
                "mensaje": "Coincidencia exacta encontrada en la tabla operativizacion.",
                "responsable_registrado": bool(owner),
                "plazo_registrado": bool(deadline),
                "responsable": owner[:160] if owner else None,
                "plazo": deadline[:120] if deadline else None,
                "estrategia": str(row.get("estrategia_nombre") or "")[:200],
                "plan": str(row.get("plan_asignado") or "")[:100],
            })
        results.append({"id": str(item.get("id") or ""), "actividades": activity_results})
    return results
