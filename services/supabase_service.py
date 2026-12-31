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

def get_datos_tabla(tabla, empresa_id, tipo_matriz_filter=None, strict=False):
    if not (supabase and empresa_id):
        if strict:
            raise RuntimeError("Conexión o empresa_id inválido.")
        return pd.DataFrame()
    try:
        query = supabase.table(tabla).select('*').eq('empresa_id', empresa_id)
        if tipo_matriz_filter:
            query = query.eq('tipo_matriz', tipo_matriz_filter)
        response = query.execute()
        return pd.DataFrame(response.data) if response.data else pd.DataFrame()
    except Exception as e:
        if strict:
            raise RuntimeError(
                f"No se pudieron leer los datos de {tabla}; se canceló la operación "
                "para proteger los registros existentes."
            ) from e
        st.error(f"Error al cargar datos de la tabla {tabla}: {e}")
        return pd.DataFrame()

def guardar_analisis_db(empresa_id, tipo_analisis, contenido):
    if supabase and empresa_id:
        try:
            supabase.table('empresas').update({f'analisis_{tipo_analisis}': contenido}).eq('id', empresa_id).execute()
            st.success(f"✅ Análisis de {tipo_analisis.upper()} guardado en la nube.")
            st.rerun()
        except Exception as e:
            st.error(f"Error al guardar análisis: {e}")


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
    return resultado


def get_empresas():
    """
    Obtiene las empresas del usuario actual:
    - Empresas creadas por el usuario
    - Empresas compartidas con el usuario (como lector o editor)
    """
    if supabase and st.session_state.get("user"):
        try:
            user_id = st.session_state.user.id

            # 1. Obtener empresas creadas por el usuario
            response_propias = supabase.table('empresas').select('id, nombre, propietario_id').eq('propietario_id', user_id).execute()
            empresas_propias = response_propias.data if response_propias.data else []

            # 2. Obtener empresas compartidas con el usuario
            response_compartidas = supabase.table('empresas_compartidas').select('empresa_id, permiso').eq('usuario_compartido_id', user_id).execute()
            compartidas = response_compartidas.data if response_compartidas.data else []

            # 3. Obtener detalles de las empresas compartidas
            empresas_compartidas_list = []
            for comp in compartidas:
                try:
                    resp_emp = supabase.table('empresas').select('id, nombre, propietario_id').eq('id', comp['empresa_id']).single().execute()
                    if resp_emp.data:
                        emp_data = resp_emp.data
                        emp_data['permiso_compartido'] = comp['permiso']  # 'lector' o 'editor'
                        empresas_compartidas_list.append(emp_data)
                except:
                    continue

            # 4. Combinar y marcar propiedad
            todas_empresas = []

            # Agregar propias
            for emp in empresas_propias:
                emp['es_propietario'] = True
                emp['permiso'] = 'propietario'
                todas_empresas.append(emp)

            # Agregar compartidas (evitar duplicados si es propietario y compartida)
            ids_existentes = {e['id'] for e in todas_empresas}
            for emp in empresas_compartidas_list:
                if emp['id'] not in ids_existentes:
                    emp['es_propietario'] = False
                    emp['permiso'] = emp.get('permiso_compartido', 'lector')
                    todas_empresas.append(emp)

            return pd.DataFrame(todas_empresas) if todas_empresas else pd.DataFrame(columns=['id', 'nombre', 'es_propietario', 'permiso'])

        except Exception as e:
            st.error(f"Error al cargar empresas: {e}")
    return pd.DataFrame(columns=['id', 'nombre', 'es_propietario', 'permiso'])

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
    """
    Reemplaza filas de una tabla por empresa_id de forma segura:
    respalda las filas actuales antes de borrar y las restaura si el insert falla.
    """
    if not supabase or not empresa_id:
        raise RuntimeError("Conexión o empresa_id inválido.")

    # 1. Respaldo previo
    q_sel = supabase.table(tabla).select("*").eq("empresa_id", empresa_id)
    if tipo_matriz:
        q_sel = q_sel.eq("tipo_matriz", tipo_matriz)
    respaldo = q_sel.execute().data or []

    # 2. Borrado controlado
    q_del = supabase.table(tabla).delete().eq("empresa_id", empresa_id)
    if tipo_matriz:
        q_del = q_del.eq("tipo_matriz", tipo_matriz)
    q_del.execute()

    # 3. Inserción con restauración automática ante fallo
    if nuevas_filas:
        try:
            supabase.table(tabla).insert(nuevas_filas).execute()
        except Exception as err:
            if respaldo:
                filas_restaurar = [
                    {k: v for k, v in row.items() if k not in ("id", "created_at")}
                    for row in respaldo
                ]
                try:
                    supabase.table(tabla).insert(filas_restaurar).execute()
                except Exception as restore_err:
                    raise RuntimeError(
                        f"Falló la inserción en '{tabla}' y también la restauración "
                        f"del respaldo de la empresa {empresa_id}. "
                        "Se requiere revisar la tabla antes de volver a guardar."
                    ) from restore_err
            raise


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
            {"p_empresa_id": empresa_id},
        ).execute()
    except Exception as err:
        raise RuntimeError(
            "No se pudo ejecutar la eliminación transaccional. "
            "No se realizó el borrado alternativo de tablas. "
            "Verifica que la función eliminar_empresa_completa exista en Supabase "
            "y que el usuario tenga autorización."
        ) from err

    return True
