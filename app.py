import streamlit as st

from services.supabase_service import (
    compartir_empresa,
    eliminar_empresa_segura,
    get_datos_empresa,
    get_empresas,
    get_usuarios_compartidos,
    supabase,
)
from ui.assistant import render_asistente_guia
from ui.agent_context import set_page_agent_context
from ui.auth import guardar_preferencias_privacidad, pantalla_acceso
from ui.context import set_active_context
from ui.progress_tracker import calcular_progreso_plan, render_barra_progreso
from ui.theme import inject_custom_css, render_company_header
from pages.centro_estrategico import render as render_centro
from pages.empresa import render as render_empresa
from pages.diagnostico import render as render_diagnostico_workspace
from pages.estrategia import render as render_estrategia_workspace
from pages.ejecucion import render as render_ejecucion
from pages.resultados import render as render_resultados
from pages.inteligencia_evolutiva import render as render_inteligencia_evolutiva

st.set_page_config(
    page_title="Estratega Pro 2.0",
    page_icon="♟️",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_custom_css()



def _render_page_with_agent(page_key, render_fn):
    """Renderiza el módulo a ancho completo y monta el Director flotante."""
    ctx = st.session_state.get("_app_ctx", {})

    # El módulo ocupa todo el ancho disponible; el Director no reserva una columna.
    render_fn()

    # Los controladores de submódulo seleccionan el contexto específico del agente.
    agent_page_key = st.session_state.pop("_director_page_key", page_key)
    page_context = set_page_agent_context(ctx, agent_page_key)
    st.session_state["_app_ctx"] = ctx

    user = st.session_state.get("user")
    render_asistente_guia(
        ctx["empresa_id"],
        ctx.get("empresa_seleccionada")
        or ctx.get("empresa_data", {}).get("nombre", "Empresa"),
        ctx.get("progreso_res", (0, [], ""))[0],
        ctx.get("progreso_res", (0, [], ""))[2],
        puede_editar=ctx.get("puede_editar", False),
        perfil_vista=ctx.get("perfil_vista", "Empresario"),
        screen_context=page_context,
        user_id=getattr(user, "id", None),
    )

def aplicacion_principal():
    # Cache temporal por render: evita repetir lecturas entre progreso, pantalla y Director.
    st.session_state["_ep_data_cache"] = {}
    with st.sidebar:
        st.header("♟️ Estratega Pro 2.0")

        # Selector de Perfil (Empresario vs Consultor)
        perfil_vista = st.radio(
            "Perfil de Vista",
            ["Empresario", "Consultor"],
            horizontal=True,
            key="perfil_vista_radio",
            help="Empresario prioriza resumen ejecutivo; Consultor muestra detalles técnicos y matrices.",
        )

        empresas_df = get_empresas()
        opciones_empresas = []
        empresa_info = {}

        if not empresas_df.empty:
            for _, row in empresas_df.iterrows():
                es_propietario = row.get("es_propietario", False)
                permiso = row.get("permiso", "lector")

                if es_propietario:
                    label = f"👑 {row['nombre']} (Propietario)"
                elif permiso == "editor":
                    label = f"✏️ {row['nombre']} (Editor)"
                else:
                    label = f"👁️ {row['nombre']} (Lector)"

                opciones_empresas.append(label)
                empresa_info[label] = {
                    "id": row["id"],
                    "nombre": row["nombre"],
                    "es_propietario": es_propietario,
                    "permiso": permiso,
                }

        empresa_seleccionada_label = st.selectbox(
            "Selecciona una Empresa",
            opciones_empresas,
            index=0 if opciones_empresas else None,
            placeholder="Elige una opción",
        )

        empresa_id = None
        empresa_seleccionada = None
        es_propietario = False
        permiso_actual = None

        if empresa_seleccionada_label and empresa_seleccionada_label in empresa_info:
            info = empresa_info[empresa_seleccionada_label]
            empresa_id = info["id"]
            empresa_seleccionada = info["nombre"]
            es_propietario = info["es_propietario"]
            permiso_actual = info["permiso"]

            if es_propietario:
                st.success("👑 Propietario de esta empresa")
            elif permiso_actual == "editor":
                st.info("✏️ Permiso de Editor")
            else:
                st.info("👁️ Permiso de Lector (solo ver)")

        st.divider()

        with st.expander("➕ Crear Nueva Empresa"):
            with st.form("new_empresa_form"):
                new_empresa_name = st.text_input("Nombre de la nueva empresa")
                if st.form_submit_button("Crear", type="primary"):
                    if new_empresa_name and supabase and st.session_state.get("user"):
                        try:
                            user_id = st.session_state.user.id
                            supabase.table("empresas").insert(
                                {"nombre": new_empresa_name, "propietario_id": user_id}
                            ).execute()
                            st.success(f"Empresa '{new_empresa_name}' creada.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al crear la empresa: {e}")
                    else:
                        st.warning("El nombre no puede estar vacío.")

        if empresa_id and es_propietario:
            with st.expander("🔗 Compartir Empresa"):
                with st.form("form_compartir"):
                    email_compartir = st.text_input("Email del usuario")
                    permiso_compartir = st.selectbox(
                        "Permiso",
                        ["lector", "editor"],
                        format_func=lambda x: "👁️ Lector (solo ver)"
                        if x == "lector"
                        else "✏️ Editor (puede modificar)",
                    )
                    if st.form_submit_button("Compartir"):
                        if email_compartir:
                            exito, mensaje = compartir_empresa(
                                empresa_id, email_compartir, permiso_compartir
                            )
                            if exito:
                                st.success(mensaje)
                                st.rerun()
                            else:
                                st.error(mensaje)
                        else:
                            st.warning("Ingresa un email")

                usuarios_comp = get_usuarios_compartidos(empresa_id)
                if usuarios_comp:
                    st.write("---")
                    st.markdown("**👥 Acceso compartido**")
                    for uc in usuarios_comp:
                        col1, col2, col3 = st.columns([4, 2, 1])
                        with col1:
                            icono = "✏️" if uc["permiso"] == "editor" else "👁️"
                            st.markdown(f"{icono} **{uc['email']}**")
                        with col2:
                            st.caption(uc["permiso"].upper())
                        with col3:
                            uid = uc["usuario_id"]
                            if st.button("🗑️", key=f"del_{uid}", help="Eliminar acceso"):
                                try:
                                    supabase.table("empresas_compartidas").delete().eq(
                                        "empresa_id", empresa_id
                                    ).eq("usuario_compartido_id", uid).execute()
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error: {str(e)[:50]}")

            confirmacion_key = "confirmar_eliminacion_empresa_id"
            empresa_en_confirmacion = st.session_state.get(confirmacion_key)

            # Una confirmación solo es válida para la empresa en la que se inició.
            if empresa_en_confirmacion and empresa_en_confirmacion != empresa_id:
                st.session_state.pop(confirmacion_key, None)
                empresa_en_confirmacion = None

            if empresa_en_confirmacion != empresa_id:
                if st.button("❌ Eliminar Empresa", key=f"solicitar_eliminar_{empresa_id}"):
                    st.session_state[confirmacion_key] = empresa_id
                    st.rerun()
            else:
                st.error(f"⚠️ ¿Eliminar '{empresa_seleccionada}' y sus datos asociados?")
                col_c1, col_c2 = st.columns(2)
                with col_c1:
                    if st.button(
                        "✅ SÍ, Eliminar",
                        key=f"confirmar_eliminar_{empresa_id}",
                        type="primary",
                        use_container_width=True,
                    ):
                        try:
                            # Revalidar propiedad justo antes de ejecutar una operación destructiva.
                            empresa_actual = get_datos_empresa(empresa_id)
                            usuario_actual = st.session_state.get("user")
                            if (
                                not empresa_actual
                                or not usuario_actual
                                or empresa_actual.get("propietario_id") != usuario_actual.id
                            ):
                                raise PermissionError(
                                    "No se pudo validar que seas propietario de esta empresa."
                                )

                            eliminar_empresa_segura(empresa_id)
                            st.session_state.pop(confirmacion_key, None)
                            st.success("Empresa eliminada.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"No se eliminó la empresa: {e}")
                with col_c2:
                    if st.button(
                        "❌ Cancelar",
                        key=f"cancelar_eliminar_{empresa_id}",
                        use_container_width=True,
                    ):
                        st.session_state.pop(confirmacion_key, None)
                        st.rerun()

    if not empresa_id:
        st.info("👈 Por favor, selecciona o crea una empresa en el menú lateral para comenzar.")
        st.stop()

    empresa_data = get_datos_empresa(empresa_id)
    if not empresa_data:
        st.error("No se pudieron cargar los datos de la empresa. Verifica tus permisos.")
        st.stop()

    es_propietario = empresa_data.get("propietario_id") == st.session_state.user.id
    if not es_propietario:
        try:
            res = (
                supabase.table("empresas_compartidas")
                .select("permiso")
                .eq("empresa_id", empresa_id)
                .eq("usuario_compartido_id", st.session_state.user.id)
                .single()
                .execute()
            )
            if not res.data:
                st.error("No tienes permiso para ver esta empresa.")
                st.stop()
            permiso_actual = res.data["permiso"]
            es_editor = permiso_actual == "editor"
        except Exception:
            st.error("No tienes permiso para ver esta empresa.")
            st.stop()
    else:
        es_editor = False
        permiso_actual = "propietario"

    puede_editar = es_propietario or es_editor
    progreso_res = calcular_progreso_plan(empresa_id, empresa_data)
    porcentaje_plan, _, mensaje_siguiente = progreso_res

    set_active_context(
        {
            "empresa_id": empresa_id,
            "empresa_seleccionada": empresa_seleccionada,
            "empresa_data": empresa_data,
            "es_propietario": es_propietario,
            "es_editor": es_editor,
            "puede_editar": puede_editar,
            "permiso_actual": permiso_actual,
            "perfil_vista": perfil_vista,
            "progreso_res": progreso_res,
        }
    )

    with st.sidebar:
        st.divider()
        st.divider()
        if st.session_state.get("user"):
            st.caption(f"👤 {st.session_state.user.email}")
            metadata = dict(getattr(st.session_state.user, "user_metadata", {}) or {})
            with st.expander("Privacidad y uso de IA"):
                with st.form("preferencias_privacidad_ia"):
                    acepta_aviso = st.checkbox(
                        "Mantener aceptado el Aviso de privacidad",
                        value=bool(metadata.get("privacy_policy_accepted")),
                    )
                    permite_ia = st.checkbox(
                        "Permitir nuevas solicitudes a Google Gemini",
                        value=bool(metadata.get("ai_data_processing_consent")),
                    )
                    st.caption(
                        "Al desactivar IA se bloquean nuevas llamadas al proveedor. "
                        "La revocación no elimina contenido enviado previamente."
                    )
                    if st.form_submit_button("Guardar preferencias"):
                        try:
                            actualizado = guardar_preferencias_privacidad(
                                acepta_aviso, permite_ia, user=st.session_state.user
                            )
                            st.session_state.user = actualizado
                            st.success("Preferencias de privacidad actualizadas.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"No se pudieron actualizar las preferencias: {exc}")
        if st.button("🚪 Cerrar Sesión", type="secondary", use_container_width=True):
            try:
                supabase.clear_session()
            except Exception:
                pass
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

    render_company_header(
        empresa_data,
        empresa_seleccionada,
        es_propietario,
        permiso_actual,
        porcentaje_plan,
    )
    render_barra_progreso(empresa_id, empresa_data, precomputed=progreso_res)

    pg = st.navigation(
        {
            "Dirección": [
                st.Page(
                    lambda: _render_page_with_agent("centro", render_centro),
                    title="Centro Estratégico",
                    icon="🏛️",
                    url_path="centro-estrategico",
                    default=True,
                ),
                st.Page(
                    lambda: _render_page_with_agent("introduccion", render_empresa),
                    title="Empresa",
                    icon="🏢",
                    url_path="empresa",
                ),
            ],
            "Análisis y planificación": [
                st.Page(
                    lambda: _render_page_with_agent(
                        "diagnostico", render_diagnostico_workspace
                    ),
                    title="Diagnóstico",
                    icon="🔍",
                    url_path="diagnostico",
                ),
                st.Page(
                    lambda: _render_page_with_agent(
                        "estrategia", render_estrategia_workspace
                    ),
                    title="Estrategia",
                    icon="🎯",
                    url_path="estrategia",
                ),
            ],
            "Seguimiento": [
                st.Page(
                    lambda: _render_page_with_agent("operativizacion", render_ejecucion),
                    title="Ejecución",
                    icon="⚙️",
                    url_path="ejecucion",
                ),
                st.Page(
                    lambda: _render_page_with_agent("dashboard", render_resultados),
                    title="Resultados",
                    icon="📈",
                    url_path="resultados",
                ),
                st.Page(
                    lambda: _render_page_with_agent("inteligencia", render_inteligencia_evolutiva),
                    title="Inteligencia evolutiva",
                    icon="🧭",
                    url_path="inteligencia-evolutiva",
                ),
            ],
        }
    )
    pg.run()


def main():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if not st.session_state.get("logged_in"):
        pantalla_acceso()
    else:
        aplicacion_principal()


if __name__ == "__main__":
    if supabase:
        main()
    else:
        st.error("La aplicación no puede iniciarse. Revisa la conexión con la base de datos (Supabase).")
