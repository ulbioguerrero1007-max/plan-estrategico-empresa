import io
import re
import time
import unicodedata
from io import BytesIO, StringIO

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from exports.pdf_export import generar_pdf_completo_mejorado
from exports.word_export import generar_word_completo_mejorado
from services.ai_service import (
    construir_contexto_empresa,
    generar_analisis,
    generar_analisis_ia,
    generar_cuadro_de_mando_ia,
    generar_estrategias_ia,
    generar_planes_maestros_ia,
    generar_planes_por_plantilla,
    generar_respuesta_ia,
    get_ia_client,
)
from services.supabase_service import (
    get_datos_empresa,
    get_datos_tabla,
    guardar_analisis_db,
    mostrar_imagen_bd,
    reemplazar_filas_seguro,
    save_image,
    supabase,
)
from ui.components import (
    init_lista_session_state,
    mostrar_ultimo_analisis_guardado,
    render_lista_dinamica,
)
from ui.context import get_active_context
from ui.progress_tracker import cargar_plantilla_diagnostico_demo
from utils.charts import generar_grafico_foda_radar_peso
from utils.foda_utils import analizar_foda, analizar_foda_peso


def render_introduccion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

        st.header("Introducción y Cultura Organizacional")

        # Función auxiliar para contar palabras
        def contar_palabras(texto):
            return len(texto.split()) if texto else 0

        # Función para crear label con contador integrado
        def label_con_contador(texto_actual, limite, label_base):
            palabras = contar_palabras(texto_actual)
            color = "🟢" if palabras <= limite else "🔴"
            return f"{label_base} {color} ({palabras}/{limite})"

        # DATOS GENERALES (form tradicional)
        with st.form("form_basicos"):
            col1, col2 = st.columns(2)
            with col1:
                # Nombre de la empresa - 5 palabras
                nombre_valor = empresa_data.get('nombre', '')
                nombre_label = label_con_contador(nombre_valor, 5, "Nombre de la Empresa")
                nombre = st.text_input(
                    nombre_label, 
                    nombre_valor, 
                    disabled=not puede_editar
                )
                # Actualizar label dinámicamente no es posible en form, validamos al final

                # Objetivo del plan - 30 palabras
                obj_plan_valor = empresa_data.get('objetivo_plan', '')
                obj_plan_label = label_con_contador(obj_plan_valor, 30, "Objetivo del Plan")
                objetivo_plan = st.text_area(
                    obj_plan_label, 
                    obj_plan_valor, 
                    disabled=not puede_editar, 
                    height=80
                )

            with col2:
                # Giro del negocio - 15 palabras
                giro_valor = empresa_data.get('giro', '')
                giro_label = label_con_contador(giro_valor, 15, "Giro del Negocio")
                giro = st.text_input(
                    giro_label, 
                    giro_valor, 
                    disabled=not puede_editar
                )

            # Logo
            st.divider()
            logo_actual = empresa_data.get('logo')
            if logo_actual:
                try:
                    import base64
                    st.image(base64.b64decode(logo_actual), width=150, caption="Logo actual")
                except:
                    pass
            logo_file = st.file_uploader("Cambiar Logo", type=['png', 'jpg', 'jpeg'], disabled=not puede_editar)

            if st.form_submit_button("💾 Guardar Datos Básicos", disabled=not puede_editar):
                # Validar límites
                errores = []
                if contar_palabras(nombre) > 5:
                    errores.append(f"Nombre: {contar_palabras(nombre)}/5 palabras")
                if contar_palabras(giro) > 15:
                    errores.append(f"Giro: {contar_palabras(giro)}/15 palabras")
                if contar_palabras(objetivo_plan) > 30:
                    errores.append(f"Objetivo del Plan: {contar_palabras(objetivo_plan)}/30 palabras")

                if errores:
                    st.error("❌ Límites excedidos:")
                    for error in errores:
                        st.error(f"   • {error}")
                else:
                    update = {"nombre": nombre, "giro": giro, "objetivo_plan": objetivo_plan}
                    if logo_file:
                        import base64
                        update['logo'] = base64.b64encode(logo_file.getvalue()).decode('utf-8')
                    supabase.table('empresas').update(update).eq('id', empresa_id).execute()
                    st.success("Guardado!")
                    st.rerun()

        # CULTURA ORGANIZACIONAL - Listas dinámicas
        st.divider()
        st.header("📋 Cultura Organizacional")

        # Misión y Visión (texto simple en expanders)
        col_mision, col_vision = st.columns(2)

        with col_mision:
            with st.expander("🎯 Misión", expanded=False):
                # Usar session state para actualización en tiempo real
                mision_key = "mision_temp"
                if mision_key not in st.session_state:
                    st.session_state[mision_key] = empresa_data.get('mision', '')

                # Contador en el label
                mision_label = label_con_contador(st.session_state[mision_key], 65, "Misión")

                mision = st.text_area(
                    mision_label, 
                    st.session_state[mision_key], 
                    height=150, 
                    disabled=not puede_editar,
                    key="mision_input"
                )

                # Actualizar session state para que el contador cambie
                st.session_state[mision_key] = mision

                # Mostrar advertencia si excede
                if contar_palabras(mision) > 65:
                    st.error(f"🔴 {contar_palabras(mision)}/65 palabras - ¡Excede el límite!")

                if st.button("💾 Guardar Misión", disabled=not puede_editar):
                    if contar_palabras(mision) > 65:
                        st.error("No se puede guardar. Excede el límite de 65 palabras.")
                    else:
                        supabase.table('empresas').update({"mision": mision}).eq('id', empresa_id).execute()
                        st.success("Guardado!")
                        st.rerun()

        with col_vision:
            with st.expander("👁️ Visión", expanded=False):
                vision_key = "vision_temp"
                if vision_key not in st.session_state:
                    st.session_state[vision_key] = empresa_data.get('vision', '')

                vision_label = label_con_contador(st.session_state[vision_key], 45, "Visión")

                vision = st.text_area(
                    vision_label, 
                    st.session_state[vision_key], 
                    height=120, 
                    disabled=not puede_editar,
                    key="vision_input"
                )

                st.session_state[vision_key] = vision

                if contar_palabras(vision) > 45:
                    st.error(f"🔴 {contar_palabras(vision)}/45 palabras - ¡Excede el límite!")

                if st.button("💾 Guardar Visión", disabled=not puede_editar):
                    if contar_palabras(vision) > 45:
                        st.error("No se puede guardar. Excede el límite de 45 palabras.")
                    else:
                        supabase.table('empresas').update({"vision": vision}).eq('id', empresa_id).execute()
                        st.success("Guardado!")
                        st.rerun()

        # LISTAS DINÁMICAS CON CONTADOR EN TIEMPO REAL
        st.divider()

        # Función auxiliar para listas dinámicas con contador integrado
        def render_lista_dinamica_contador(nombre_campo, label, empresa_data, empresa_id, puede_editar, limite_palabras):
            session_key = f"lista_{nombre_campo}"
            temp_key = f"temp_{nombre_campo}"
            edit_key = f"edit_{nombre_campo}"

            if edit_key not in st.session_state:
                st.session_state[edit_key] = -1

            if session_key not in st.session_state:
                datos = empresa_data.get(nombre_campo, '')
                if datos:
                    items = [i.strip() for i in str(datos).split('\n') if i.strip()]
                    st.session_state[session_key] = items
                else:
                    st.session_state[session_key] = []

            items = st.session_state[session_key]

            st.subheader(label)
            st.caption(f"Límite: {limite_palabras} palabras por item")

            # Mostrar items existentes
            if items:
                for idx, item in enumerate(items):
                    cols = st.columns([8, 1, 1])

                    with cols[0]:
                        if st.session_state[edit_key] == idx:
                            # Modo edición - contador en tiempo real
                            edit_temp_key = f"edit_temp_{nombre_campo}_{idx}"
                            if edit_temp_key not in st.session_state:
                                st.session_state[edit_temp_key] = item

                            # Label con contador dinámico
                            label_edit = label_con_contador(st.session_state[edit_temp_key], limite_palabras, f"Editar item {idx+1}")

                            nuevo_valor = st.text_input(
                                label_edit,
                                st.session_state[edit_temp_key],
                                label_visibility="visible",
                                key=f"input_edit_{nombre_campo}_{idx}"
                            )

                            # Actualizar para que el contador cambie
                            st.session_state[edit_temp_key] = nuevo_valor

                            # Validar
                            palabras_nuevo = contar_palabras(nuevo_valor)
                            if palabras_nuevo > limite_palabras:
                                st.error(f"🔴 {palabras_nuevo}/{limite_palabras} - Excede el límite")
                        else:
                            # Modo visualización
                            st.markdown(f"**{idx + 1}.** {item}")
                            # Contador del item guardado
                            st.caption(f"{contar_palabras(item)}/{limite_palabras} palabras")

                    with cols[1]:
                        if puede_editar:
                            if st.session_state[edit_key] == idx:
                                palabras_actuales = contar_palabras(st.session_state.get(f"edit_temp_{nombre_campo}_{idx}", item))
                                if palabras_actuales <= limite_palabras:
                                    if st.button("✓", key=f"save_{nombre_campo}_{idx}", help="Guardar"):
                                        st.session_state[session_key][idx] = st.session_state[f"edit_temp_{nombre_campo}_{idx}"]
                                        st.session_state[edit_key] = -1
                                        del st.session_state[f"edit_temp_{nombre_campo}_{idx}"]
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

                # Contador en tiempo real para nuevo item
                if temp_key not in st.session_state:
                    st.session_state[temp_key] = ""

                # Label con contador dinámico
                label_nuevo = label_con_contador(st.session_state[temp_key], limite_palabras, f"Nuevo {label.lower()}")

                cols = st.columns([4, 1])
                with cols[0]:
                    nuevo = st.text_input(
                        label_nuevo,
                        st.session_state[temp_key],
                        placeholder=f"Escribe aquí (máx {limite_palabras} palabras)...",
                        key=f"new_{nombre_campo}",
                        label_visibility="visible"
                    )

                    # Actualizar para contador en tiempo real
                    st.session_state[temp_key] = nuevo

                    # Validar
                    palabras_nuevo = contar_palabras(nuevo)
                    excede = palabras_nuevo > limite_palabras

                    if excede:
                        st.error(f"🔴 {palabras_nuevo}/{limite_palabras} palabras - ¡Excede el límite!")

                with cols[1]:
                    if st.button("➕ Agregar", key=f"add_{nombre_campo}", use_container_width=True, disabled=excede or not nuevo.strip()):
                        if nuevo.strip() and palabras_nuevo <= limite_palabras:
                            st.session_state[session_key].append(nuevo.strip())
                            st.session_state[temp_key] = ""
                            st.rerun()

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

        # Objetivo General - 35 palabras
        render_lista_dinamica_contador(
            "obj_general", 
            "🎯 Objetivo General", 
            empresa_data, 
            empresa_id, 
            puede_editar,
            35
        )

        st.divider()

        # Objetivos Específicos - 30 palabras
        render_lista_dinamica_contador(
            "obj_especificos", 
            "📌 Objetivos Específicos", 
            empresa_data, 
            empresa_id, 
            puede_editar,
            30
        )

        st.divider()

        # Políticas - 15 palabras
        render_lista_dinamica_contador(
            "politicas", 
            "📜 Políticas", 
            empresa_data, 
            empresa_id, 
            puede_editar,
            15
        )

        st.divider()

        # Valores - 10 palabras
        render_lista_dinamica_contador(
            "valores", 
            "💎 Valores", 
            empresa_data, 
            empresa_id, 
            puede_editar,
            10
        )

        # Organigrama
        st.divider()
        st.header("🗂️ Organigrama")
        org_actual = empresa_data.get('organigrama')
        if org_actual:
            try:
                import base64
                st.image(base64.b64decode(org_actual), width=500, caption="Organigrama actual")
            except:
                st.info("Sin organigrama")

        with st.form("form_org"):
            org_file = st.file_uploader("Subir Organigrama", type=['png', 'jpg', 'jpeg'], disabled=not puede_editar)
            if st.form_submit_button("💾 Guardar Organigrama", disabled=not puede_editar):
                if org_file:
                    import base64
                    org_data = base64.b64encode(org_file.getvalue()).decode('utf-8')
                    supabase.table('empresas').update({"organigrama": org_data}).eq('id', empresa_id).execute()
                    st.success("Guardado!")
                    st.rerun()

    # --- PESTAÑA 2: DIAGNÓSTICO SITUACIONAL ---
