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


def procesar_comando_memoria(query, memoria):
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
        })
        items = items[-MAX_ITEMS:]
        return f"{LABELS[kind].capitalize()} guardado en esta sesión con código {item_id}. No se ha verificado su ejecución.", items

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
