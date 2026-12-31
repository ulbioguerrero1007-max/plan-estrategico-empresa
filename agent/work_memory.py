"""Memoria de trabajo explícita y local para el Director Virtual.

Los elementos se mantienen en la sesión de Streamlit y no se envían a proveedores
externos ni se presentan como hechos verificados.
"""
import re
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
