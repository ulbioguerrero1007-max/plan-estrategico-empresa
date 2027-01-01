import base64
import streamlit as st
import pandas as pd
from supabase import create_client, Client

class SessionSupabaseProxy:
    """
    Proxy global sin estado de autenticación compartido.
    Cada sesión de Streamlit conserva su propio cliente Supabase en session_state.
    """
    SESSION_KEY = "_supabase_client"

    def _get_client(self):
        client = st.session_state.get(self.SESSION_KEY)
        if client is None:
            url = st.secrets.get("supabase_url")
            key = st.secrets.get("supabase_key")
            if not url or not key:
                return None
            client = create_client(url, key)
            st.session_state[self.SESSION_KEY] = client
        return client

    def __getattr__(self, name):
        client = self._get_client()
        if client is None:
            raise RuntimeError(
                "Supabase no está configurado. Revisa supabase_url y supabase_key en st.secrets."
            )
        return getattr(client, name)

    def __bool__(self):
        return bool(st.secrets.get("supabase_url") and st.secrets.get("supabase_key"))

    def clear_session(self):
        client = st.session_state.get(self.SESSION_KEY)
        if client is not None:
            try:
                client.auth.sign_out()
            except Exception:
                pass
            st.session_state.pop(self.SESSION_KEY, None)

def init_supabase():
    # Un cliente independiente por sesión de Streamlit.
    return SessionSupabaseProxy()


supabase = init_supabase()

def get_datos_empresa(empresa_id):
    if supabase and empresa_id:
        try:
            response = supabase.table('empresas').select('*').eq('id', empresa_id).single().execute()
            return response.data
        except Exception as e:
            st.error(f"Error al cargar datos de la empresa: {e}")
    return {}

def invalidar_cache_empresa(empresa_id):
    """Invalida las lecturas de la empresa dentro del render actual."""
    cache = st.session_state.get("_ep_data_cache")
    if not isinstance(cache, dict):
        return
    empresa_key = str(empresa_id)
    for key in list(cache):
        if len(key) >= 2 and key[1] == empresa_key:
            cache.pop(key, None)


def get_datos_tabla(tabla, empresa_id, tipo_matriz_filter=None, strict=False):
    """Lee datos con memoización aislada por usuario, empresa y render."""
    if not (supabase and empresa_id):
        if strict:
            raise RuntimeError("Conexión o empresa_id inválido.")
        return pd.DataFrame()

    usuario = st.session_state.get("user")
    usuario_id = str(getattr(usuario, "id", "sin_usuario"))
    clave = (usuario_id, str(empresa_id), str(tabla), str(tipo_matriz_filter or ""))
    cache = st.session_state.get("_ep_data_cache")
    if isinstance(cache, dict) and clave in cache:
        return cache[clave].copy(deep=True)

    try:
        query = supabase.table(tabla).select('*').eq('empresa_id', empresa_id)
        if tipo_matriz_filter:
            query = query.eq('tipo_matriz', tipo_matriz_filter)
        response = query.execute()
        datos = pd.DataFrame(response.data) if response.data else pd.DataFrame()
        if isinstance(cache, dict):
            cache[clave] = datos.copy(deep=True)
        return datos
    except Exception as e:
        if strict:
            raise RuntimeError(
                f"No se pudieron leer los datos de {tabla}; se canceló la operación "
                "para proteger los registros existentes."
            ) from e
        st.error(f"Error al cargar datos de la tabla {tabla}: {e}")
        return pd.DataFrame()


def registrar_historial_director(empresa_id, usuario_id, hallazgos):
    """Sincroniza hallazgos sin sobrescribir su estado de seguimiento."""
    if not (supabase and empresa_id and usuario_id):
        return 0
    import hashlib
    import json
    from datetime import datetime, timezone
    filas = []
    for item in hallazgos or []:
        if not isinstance(item, dict):
            continue
        hallazgo_id = str(item.get("id") or "").strip()
        if not hallazgo_id:
            continue
        titulo = str(item.get("titulo") or "Hallazgo del plan").strip()[:180]
        evidencia = str(item.get("evidencia") or "").strip()[:1200]
        huella = hashlib.sha256(json.dumps([hallazgo_id, titulo, evidencia], ensure_ascii=False).encode("utf-8")).hexdigest()
        filas.append({
            "empresa_id": str(empresa_id), "usuario_id": str(usuario_id),
            "huella": huella, "hallazgo_id": hallazgo_id, "titulo": titulo,
            "detalle": str(item.get("detalle") or "")[:1200],
            "evidencia": evidencia, "recomendacion": str(item.get("recomendacion") or "")[:1200],
            "modulo": str(item.get("modulo") or "")[:100],
            "severidad": str(item.get("severidad") or "media")[:20],
            "confianza": str(item.get("confianza_evidencia") or "baja")[:20],
            "ultima_deteccion": datetime.now(timezone.utc).isoformat(),
        })
    if not filas:
        return 0
    supabase.table("director_historial").upsert(filas, on_conflict="empresa_id,usuario_id,huella").execute()
    return len(filas)


def obtener_historial_director(empresa_id, usuario_id, limite=30):
    """Devuelve el historial privado del usuario en la empresa activa."""
    if not (supabase and empresa_id and usuario_id):
        return []
    respuesta = (
        supabase.table("director_historial").select(
            "id,huella,hallazgo_id,titulo,detalle,evidencia,recomendacion,modulo,severidad,confianza,estado,primera_deteccion,ultima_deteccion"
        ).eq("empresa_id", str(empresa_id)).eq("usuario_id", str(usuario_id))
        .order("ultima_deteccion", desc=True).limit(max(1, min(int(limite), 1000))).execute()
    )
    return respuesta.data or []


def actualizar_estado_historial_director(empresa_id, usuario_id, registro_id, estado):
    """Actualiza estados permitidos y confirma el cambio persistido."""
    if estado not in {"pendiente", "en_revision", "atendida", "descartada"}:
        raise ValueError("Estado de seguimiento no permitido.")
    if not (supabase and empresa_id and usuario_id and registro_id):
        raise RuntimeError("No hay contexto suficiente para actualizar el historial.")
    from datetime import datetime, timezone
    respuesta = (
        supabase.table("director_historial").update({
            "estado": estado, "actualizado_en": datetime.now(timezone.utc).isoformat()
        })
        .eq("id", str(registro_id)).eq("empresa_id", str(empresa_id))
        .eq("usuario_id", str(usuario_id)).select("id,estado").execute()
    )
    filas = respuesta.data or []
    if len(filas) != 1 or filas[0].get("estado") != estado:
        raise RuntimeError("Supabase no confirmó la actualización del seguimiento.")
    return filas[0]


def guardar_analisis_db(empresa_id, tipo_analisis, contenido):
    if not (supabase and empresa_id):
        st.error("No se pudo guardar: falta la conexión o la empresa activa.")
        return False
    try:
        campo = f"analisis_{tipo_analisis}"
        respuesta = (
            supabase.table("empresas")
            .update({campo: contenido})
            .eq("id", str(empresa_id))
            .select(f"id, {campo}")
            .execute()
        )
        filas = respuesta.data or []
        if len(filas) != 1 or filas[0].get(campo) != contenido:
            raise RuntimeError(
                "Supabase no confirmó la actualización. Verifica los permisos de edición."
            )
        invalidar_cache_empresa(empresa_id)
        st.success(f"✅ Análisis de {tipo_analisis.upper()} guardado y verificado.")
        st.rerun()
        return True
    except Exception as e:
        st.error(f"Error al guardar análisis: {e}")
        return False


def _valores_coinciden(esperado, guardado, tolerancia=0.000001):
    """Compara valores persistidos, tolerando diferencias numéricas de representación."""
    if isinstance(esperado, (int, float)) and not isinstance(esperado, bool):
        try:
            return abs(float(esperado) - float(guardado)) <= tolerancia
        except (TypeError, ValueError):
            return False
    return esperado == guardado


def guardar_estado_resultados(empresa_id, datos):
    """Guarda el estado de resultados y verifica exactamente los valores persistidos."""
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")
    payload = dict(datos)
    payload["empresa_id"] = str(empresa_id)
    supabase.table("perdida_ganancia").upsert(
        payload, on_conflict="empresa_id"
    ).execute()
    filas = (
        supabase.table("perdida_ganancia").select("*")
        .eq("empresa_id", str(empresa_id)).limit(2).execute().data or []
    )
    if len(filas) != 1:
        raise RuntimeError("No se confirmó un único estado de resultados guardado.")
    guardado = filas[0]
    diferencias = [
        campo for campo, valor in payload.items()
        if campo != "empresa_id"
        and not _valores_coinciden(valor, guardado.get(campo))
    ]
    if diferencias:
        raise RuntimeError(
            "La verificación del estado de resultados detectó diferencias en: "
            + ", ".join(diferencias)
        )
    invalidar_cache_empresa(empresa_id)
    return guardado


def guardar_paquete_financiero(empresa_id, proyecciones, analisis):
    """Guarda proyecciones y análisis C-B atómicamente y verifica su persistencia."""
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")
    if not proyecciones:
        raise ValueError("La proyección debe contener al menos un año.")

    proyecciones_payload = [
        {
            "anio": int(row["anio"]),
            "ingresos_proyectados": float(row["ingresos_proyectados"]),
            "costos_proyectados": float(row["costos_proyectados"]),
            "utilidad_neta_proyectada": float(row["utilidad_neta_proyectada"]),
        }
        for row in proyecciones
    ]
    analisis_payload = {k: v for k, v in analisis.items() if k != "empresa_id"}

    respuesta = supabase.rpc(
        "guardar_paquete_financiero",
        {
            "p_empresa_id": str(empresa_id),
            "p_proyecciones": proyecciones_payload,
            "p_analisis": analisis_payload,
        },
    ).execute()
    resultado = respuesta.data or {}
    if not resultado.get("analisis_guardado"):
        raise RuntimeError("Supabase no confirmó el guardado del análisis financiero.")

    filas_proyeccion = (
        supabase.table("proyeccion_financiera")
        .select("anio, ingresos_proyectados, costos_proyectados, utilidad_neta_proyectada")
        .eq("empresa_id", str(empresa_id)).execute().data or []
    )
    por_anio = {int(row["anio"]): row for row in filas_proyeccion}
    for esperado in proyecciones_payload:
        real = por_anio.get(esperado["anio"])
        if real is None or any(
            not _valores_coinciden(valor, real.get(campo))
            for campo, valor in esperado.items() if campo != "anio"
        ):
            raise RuntimeError(
                f"No se pudo verificar la proyección del año {esperado['anio']}."
            )

    filas_cb = (
        supabase.table("analisis_costo_beneficio").select("*")
        .eq("empresa_id", str(empresa_id)).limit(2).execute().data or []
    )
    if len(filas_cb) != 1:
        raise RuntimeError("No se encontró un único análisis costo-beneficio guardado.")
    campos_cb = (
        "inversion_total", "vpn_total", "relacion_costo_beneficio_dolares",
        "payback_periodo_anios", "unidades_proyectadas", "beneficio_por_unidad",
        "costo_por_unidad", "relacion_cb_unidades", "tasa_descuento", "tasa_impuesto",
    )
    if any(
        not _valores_coinciden(analisis_payload.get(campo), filas_cb[0].get(campo))
        for campo in campos_cb
    ):
        raise RuntimeError("La verificación del análisis costo-beneficio detectó diferencias.")

    invalidar_cache_empresa(empresa_id)
    return {"proyecciones_guardadas": len(proyecciones_payload), "analisis_guardado": True}


def reemplazar_operativizacion_transaccional(empresa_id, filas):
    """Reemplaza el cuadro completo mediante una única transacción PostgreSQL."""
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")
    payload = [dict(fila, empresa_id=str(empresa_id)) for fila in filas]
    respuesta = supabase.rpc(
        "reemplazar_operativizacion_seguro",
        {"p_empresa_id": str(empresa_id), "p_filas": payload},
    ).execute()
    resultado = respuesta.data or {}
    if int(resultado.get("actividades_guardadas", -1)) != len(payload):
        raise RuntimeError("La cantidad de actividades guardadas no coincide con la enviada.")
    invalidar_cache_empresa(empresa_id)
    return resultado


def get_empresas():
    """Obtiene empresas propias y compartidas en un máximo de tres consultas."""
    if not (supabase and st.session_state.get("user")):
        return pd.DataFrame(columns=["id", "nombre", "es_propietario", "permiso"])
    try:
        user_id = st.session_state.user.id
        propias = (
            supabase.table("empresas")
            .select("id, nombre, propietario_id")
            .eq("propietario_id", user_id)
            .execute().data or []
        )
        compartidas = (
            supabase.table("empresas_compartidas")
            .select("empresa_id, permiso")
            .eq("usuario_compartido_id", user_id)
            .execute().data or []
        )

        permisos = {
            str(row["empresa_id"]): row.get("permiso", "lector")
            for row in compartidas
        }
        ids_compartidas = [row["empresa_id"] for row in compartidas]
        detalles_compartidas = []
        if ids_compartidas:
            detalles_compartidas = (
                supabase.table("empresas")
                .select("id, nombre, propietario_id")
                .in_("id", ids_compartidas)
                .execute().data or []
            )

        resultado = []
        ids_propias = set()
        for empresa in propias:
            fila = dict(empresa)
            fila.update({"es_propietario": True, "permiso": "propietario"})
            resultado.append(fila)
            ids_propias.add(str(empresa["id"]))

        for empresa in detalles_compartidas:
            if str(empresa["id"]) in ids_propias:
                continue
            fila = dict(empresa)
            fila.update({
                "es_propietario": False,
                "permiso": permisos.get(str(empresa["id"]), "lector"),
            })
            resultado.append(fila)

        return pd.DataFrame(resultado) if resultado else pd.DataFrame(
            columns=["id", "nombre", "es_propietario", "permiso"]
        )
    except Exception as e:
        st.error(f"Error al cargar empresas: {e}")
        return pd.DataFrame(columns=["id", "nombre", "es_propietario", "permiso"])

def compartir_empresa(empresa_id, email_usuario, permiso='lector'):
    """
    Comparte una empresa mediante una RPC que valida en la base de datos
    que el usuario autenticado sea propietario. El UUID del destinatario
    nunca se expone al cliente.
    """
    if not (supabase and empresa_id and email_usuario):
        return False, "Datos incompletos"

    if permiso not in ("lector", "editor"):
        return False, "El permiso debe ser lector o editor."

    try:
        respuesta = supabase.rpc(
            "compartir_empresa_segura",
            {
                "p_empresa_id": str(empresa_id),
                "p_email": email_usuario.strip().lower(),
                "p_permiso": permiso,
            },
        ).execute()

        resultado = respuesta.data or {}
        return bool(resultado.get("ok")), resultado.get(
            "message", "No se pudo confirmar el cambio de permisos."
        )
    except Exception as e:
        return False, f"Error al compartir: {e}"

def eliminar_compartir(empresa_id, usuario_compartido_id):
    """Elimina el acceso compartido a un usuario."""
    if supabase and empresa_id and usuario_compartido_id:
        try:
            supabase.table('empresas_compartidas').delete().eq('empresa_id', empresa_id).eq('usuario_compartido_id', usuario_compartido_id).execute()
            return True, "Acceso eliminado"
        except Exception as e:
            return False, f"Error: {e}"
    return False, "Datos incompletos"

def get_usuarios_compartidos(empresa_id):
    """Obtiene la lista de usuarios con quienes se compartió la empresa."""
    if supabase and empresa_id:
        try:
            resp = supabase.table('empresas_compartidas').select('*').eq('empresa_id', empresa_id).execute()
            
            if resp.data:
                usuarios = []
                for comp in resp.data:
                    try:
                        usuario_id = comp.get('usuario_compartido_id', 'unknown')
                        permiso = comp.get('permiso', 'lector')
                        
                        # PRIORIDAD 1: Usar email_compartido si existe
                        # PRIORIDAD 2: Usar email si existe  
                        # PRIORIDAD 3: Mostrar ID truncado como fallback
                        email = comp.get('email_compartido') or comp.get('email') or f"ID: {str(usuario_id)[:8]}..."
                        
                        usuarios.append({
                            'usuario_id': usuario_id,
                            'email': email,
                            'permiso': permiso
                        })
                    except Exception as e:
                        print(f"Error procesando registro: {e}")
                        continue
                return usuarios
        except Exception as e:
            st.error(f"Error al cargar usuarios compartidos: {e}")
    return []

def save_image(uploaded_file):
    """
    Guarda una imagen subida y retorna los bytes listos para guardar en BD.
    """
    if uploaded_file is not None:
        try:
            # Leer los bytes directamente
            bytes_data = uploaded_file.getvalue()
            return bytes_data  # Retornar bytes directamente
        except Exception as e:
            st.error(f"Error al procesar imagen: {e}")
            return None
    return None

def mostrar_imagen_bd(imagen_data, caption="Imagen", width=None):
    """Muestra imagen guardada en base64"""
    if not imagen_data:
        return False
    try:
        import base64
        if isinstance(imagen_data, str):
            img_bytes = base64.b64decode(imagen_data)
            st.image(img_bytes, caption=caption, width=width)
            return True
    except Exception as e:
        pass
    return False


def reemplazar_filas_seguro(tabla, empresa_id, nuevas_filas, tipo_matriz=None):
    """Reemplaza tablas autorizadas mediante una RPC PostgreSQL transaccional."""
    tablas_permitidas = {"matrices", "foda_cruzado", "matriz_marketing", "estrategias_generadas"}
    if tabla not in tablas_permitidas:
        raise ValueError("Tabla no autorizada para reemplazo seguro.")
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")
    if tabla == "matriz_marketing" and tipo_matriz not in {"MADE", "MADI"}:
        raise ValueError("La matriz de marketing debe ser MADE o MADI.")
    if tabla == "matrices" and tipo_matriz != "PEST":
        raise ValueError("La tabla matrices solo permite reemplazar el tipo PEST.")
    if tabla in {"foda_cruzado", "estrategias_generadas"} and tipo_matriz is not None:
        raise ValueError("La tabla seleccionada no admite tipo_matriz.")

    payload = [dict(fila, empresa_id=str(empresa_id)) for fila in (nuevas_filas or [])]
    if tabla == "matriz_marketing":
        for fila in payload:
            fila["tipo_matriz"] = tipo_matriz

    respuesta = supabase.rpc(
        "reemplazar_filas_empresa_seguro",
        {
            "p_tabla": tabla,
            "p_empresa_id": str(empresa_id),
            "p_filas": payload,
            "p_tipo_matriz": tipo_matriz,
        },
    ).execute()
    resultado = respuesta.data or {}
    if int(resultado.get("registros_guardados", -1)) != len(payload):
        raise RuntimeError("La cantidad de registros reemplazados no coincide con la enviada.")
    invalidar_cache_empresa(empresa_id)
    return resultado


def guardar_seguimiento_kpi(empresa_id, filas):
    """Guarda y vuelve a leer las mediciones KPI para confirmar su persistencia."""
    from datetime import datetime, timezone
    from math import isfinite

    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")
    usuario = st.session_state.get("user")
    if not usuario or not getattr(usuario, "id", None):
        raise PermissionError("Debes iniciar sesión para guardar mediciones.")

    payload = []
    for fila in filas:
        sentido = str(fila.get("sentido") or "").strip()
        if sentido not in {"mayor_es_mejor", "menor_es_mejor"}:
            raise ValueError("El sentido del indicador no es válido.")
        item = {
            "empresa_id": str(empresa_id),
            "estrategia": str(fila.get("estrategia") or "").strip(),
            "perspectiva": str(fila.get("perspectiva") or "").strip(),
            "indicador": str(fila.get("indicador") or "").strip(),
            "formula": str(fila.get("formula") or "").strip(),
            "frecuencia": str(fila.get("frecuencia") or "").strip(),
            "limite_inferior": float(fila["limite_inferior"]),
            "limite_control": float(fila["limite_control"]),
            "limite_superior": float(fila["limite_superior"]),
            "sentido": sentido,
            "valor_actual": float(fila["valor_actual"]),
            "updated_by": str(usuario.id),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        numeric_fields = ("limite_inferior", "limite_control", "limite_superior", "valor_actual")
        if not item["estrategia"] or not item["indicador"]:
            raise ValueError("Cada medición debe identificar estrategia e indicador.")
        if not all(isfinite(item[key]) for key in numeric_fields):
            raise ValueError("Los umbrales y el valor actual deben ser números finitos.")
        if not item["limite_inferior"] <= item["limite_control"] <= item["limite_superior"]:
            raise ValueError("Los límites deben cumplir LI ≤ LC ≤ LS.")
        payload.append(item)

    if not payload:
        raise ValueError("No hay mediciones completas para guardar.")

    supabase.table("seguimiento_kpi").upsert(
        payload, on_conflict="empresa_id,estrategia,indicador"
    ).execute()
    almacenadas = (
        supabase.table("seguimiento_kpi")
        .select("empresa_id,estrategia,indicador,limite_inferior,limite_control,limite_superior,sentido,valor_actual")
        .eq("empresa_id", str(empresa_id)).execute().data or []
    )
    por_clave = {
        (str(row.get("estrategia") or ""), str(row.get("indicador") or "")): row
        for row in almacenadas
    }
    campos = ("limite_inferior", "limite_control", "limite_superior", "valor_actual")
    for esperado in payload:
        real = por_clave.get((esperado["estrategia"], esperado["indicador"]))
        if real is None or real.get("sentido") != esperado["sentido"]:
            raise RuntimeError("Supabase no confirmó una medición KPI.")
        for campo in campos:
            try:
                coincide = abs(float(real.get(campo)) - esperado[campo]) <= 0.000001
            except (TypeError, ValueError):
                coincide = False
            if not coincide:
                raise RuntimeError(f"La verificación detectó diferencias en {campo}.")
    invalidar_cache_empresa(empresa_id)
    return {"mediciones_guardadas": len(payload)}


def eliminar_empresa_segura(empresa_id):
    """
    Elimina una empresa mediante una función RPC transaccional.
    No ejecuta borrados parciales como alternativa: si la RPC no existe o falla,
    la operación se detiene y el error se comunica al usuario.
    """
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")

    try:
        respuesta = supabase.rpc(
            "eliminar_empresa_completa",
            {"p_empresa_id": str(empresa_id)},
        ).execute()
        resultado = respuesta.data or {}
        if not resultado.get("eliminada"):
            raise RuntimeError("Supabase no confirmó la eliminación de la empresa.")
        invalidar_cache_empresa(empresa_id)
        return True
    except Exception as err:
        raise RuntimeError(
            "No se pudo confirmar la eliminación transaccional. "
            "La operación no debe considerarse completada."
        ) from err
