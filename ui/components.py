import streamlit as st
from services.supabase_service import supabase

def init_lista_session_state(nombre_campo, empresa_data):
    """Inicializa session state para listas dinámicas"""
    session_key = f"lista_{nombre_campo}"
    if session_key not in st.session_state:
        datos = empresa_data.get(nombre_campo, '')
        if datos:
            items = [i.strip() for i in str(datos).split('\n') if i.strip()]
            st.session_state[session_key] = items
        else:
            st.session_state[session_key] = []
    return st.session_state[session_key]

def render_lista_dinamica(nombre_campo, label, empresa_data, empresa_id, puede_editar):
    """Renderiza componente de lista dinámica completo con CRUD"""
    session_key = f"lista_{nombre_campo}"
    edit_key = f"edit_{nombre_campo}"
    
    if edit_key not in st.session_state:
        st.session_state[edit_key] = -1
    
    items = init_lista_session_state(nombre_campo, empresa_data)
    
    st.subheader(label)
    
    # Mostrar items existentes
    if items:
        for idx, item in enumerate(items):
            cols = st.columns([8, 1, 1])
            
            with cols[0]:
                if st.session_state[edit_key] == idx:
                    nuevo_valor = st.text_input(
                        f"edit_{nombre_campo}_{idx}",
                        value=item,
                        label_visibility="collapsed",
                        key=f"input_edit_{nombre_campo}_{idx}"
                    )
                else:
                    st.markdown(f"**{idx + 1}.** {item}")
            
            with cols[1]:
                if puede_editar:
                    if st.session_state[edit_key] == idx:
                        if st.button("✓", key=f"save_{nombre_campo}_{idx}", help="Guardar"):
                            st.session_state[session_key][idx] = nuevo_valor
                            st.session_state[edit_key] = -1
                            st.rerun()
                    else:
                        if st.button("✏️", key=f"edit_{nombre_campo}_{idx}", help="Editar"):
                            st.session_state[edit_key] = idx
                            st.rerun()
            
            with cols[2]:
                if puede_editar and st.session_state[edit_key] != idx:
                    if st.button("🗑️", key=f"del_{nombre_campo}_{idx}", help="Eliminar"):
                        st.session_state[session_key].pop(idx)
                        st.rerun()
    else:
        st.info(f"No hay {label.lower()} guardados")
    
    # Agregar nuevo item
    if puede_editar and st.session_state[edit_key] == -1:
        st.divider()
        cols = st.columns([4, 1])
        with cols[0]:
            nuevo = st.text_input(
                f"Nuevo {label.lower()}",
                placeholder=f"Escribe un {label.lower()}...",
                key=f"new_{nombre_campo}",
                label_visibility="collapsed"
            )
        with cols[1]:
            if st.button("➕ Agregar", key=f"add_{nombre_campo}", use_container_width=True):
                if nuevo.strip():
                    st.session_state[session_key].append(nuevo.strip())
                    st.rerun()
                else:
                    st.warning("Campo vacío")
        
        # Botón guardar en BD
        if st.session_state[session_key]:
            if st.button(f"💾 Guardar {label}", key=f"save_db_{nombre_campo}", type="primary"):
                try:
                    texto = "\n".join(st.session_state[session_key])
                    supabase.table('empresas').update({nombre_campo: texto}).eq('id', empresa_id).execute()
                    st.success(f"✅ {label} guardado!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")

def mostrar_ultimo_analisis_guardado(empresa_data, tipo_analisis):
    """
    Muestra el último análisis guardado desde el diccionario de datos de la empresa.
    """
    contenido = empresa_data.get(f'analisis_{tipo_analisis}')
    if contenido and str(contenido).strip():
        st.markdown("---")
        st.markdown(f"**📄 Último análisis de {tipo_analisis.upper()} guardado:**")
        if tipo_analisis == 'cmi' and '|' in str(contenido):
            try:
                df_view = pd.read_csv(io.StringIO(contenido), sep="|")
                st.table(df_view)
            except Exception as e:
                st.text_area(f"contenido_guardado_{tipo_analisis}", value=contenido, height=200, disabled=True, label_visibility="collapsed")
        else:
            st.text_area(f"contenido_guardado_{tipo_analisis}", value=contenido, height=200, disabled=True, label_visibility="collapsed")
