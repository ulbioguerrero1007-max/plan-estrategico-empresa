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


def render_diagnostico():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

        st.header("Diagnóstico Situacional (Análisis de Matrices)")

        if puede_editar:
            df_pest_chk = get_datos_tabla('matrices', empresa_id, 'PEST')
            df_foda_chk = get_datos_tabla('foda_cruzado', empresa_id)
            if df_pest_chk.empty and df_foda_chk.empty:
                with st.expander("✨ ¿Primera vez aquí? Cargar plantilla inicial de ejemplo (PEST + FODA)", expanded=True):
                    st.caption("Carga datos base realistas en PEST y FODA Cruzado para probar o editar sin empezar desde cero.")
                    if st.button("🚀 Cargar Plantilla Inicial", key="btn_cargar_demo_diag", type="primary"):
                        cargar_plantilla_diagnostico_demo(empresa_id)
                        st.success("✅ Plantilla inicial cargada. Ya puedes editar los valores en las pestañas PEST y FODA Cruzado.")
                        st.rerun()

        def procesar_made_madi(data_str, tipo):
            if isinstance(data_str, pd.DataFrame):
                df = data_str.copy()
            else:
                try:
                    df = pd.read_csv(StringIO(data_str), sep='\t', header=0)
                except Exception as e:
                    st.error(f"Error al leer los datos pegados. Error: {e}")
                    return pd.DataFrame()
            def normalizar_nombre(nombre):
                nombre_sin_tildes = unicodedata.normalize('NFKD', str(nombre)).encode('ascii', 'ignore').decode('utf-8')
                return nombre_sin_tildes.lower().replace(' ', '_').replace('%', '_percent').replace('°', '')
            df.columns = [normalizar_nombre(c) for c in df.columns]
            mapeo_columnas = {
                'n': 'n_temp', 'variable': 'variable', 'factor': 'factor', 'producto': 'producto',
                'precio': 'precio', 'plaza': 'plaza', 'promocion': 'promocion', 'rating': 'rating',
                'weight__percent': 'weight_percent', 'weight_percent': 'weight_percent', 
                'valor': 'valor', 'total': 'total'
            }
            df.rename(columns=mapeo_columnas, inplace=True)
            numeric_cols = ['rating', 'weight_percent', 'valor', 'total']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
            df.replace({np.nan: None}, inplace=True)
            columnas_finales_bd = ['variable', 'factor', 'producto', 'precio', 'plaza', 'promocion', 'rating', 'weight_percent', 'valor', 'total']
            for col in columnas_finales_bd:
                if col not in df.columns:
                    df[col] = None
            return df[columnas_finales_bd]

        def display_and_edit_matrix(tipo_matriz, analisis_propio_data):
            df_db = get_datos_tabla('matriz_marketing', empresa_id, tipo_matriz_filter=tipo_matriz)
            if not df_db.empty:
                st.info("Puedes editar los datos directamente en la tabla.")
                df_display = df_db.rename(columns={
                    'variable': 'Variable', 'factor': 'Factor', 'producto': 'Producto', 'precio': 'Precio',
                    'plaza': 'Plaza', 'promocion': 'Promoción', 'rating': 'Rating', 'weight_percent': 'Weight %',
                    'valor': 'Valor', 'total': 'Total'
                })
                columnas_a_mostrar = [c for c in df_display.columns if c not in ['id', 'empresa_id', 'tipo_matriz']]
                edited_df_display = st.data_editor(df_display[columnas_a_mostrar], key=f"editor_{tipo_matriz}", num_rows="dynamic", use_container_width=True, disabled=not puede_editar)
                if st.button(f"💾 Guardar Cambios en {tipo_matriz}", disabled=not puede_editar, key=f"save_{tipo_matriz}"):
                    try:
                        df_to_save = edited_df_display.rename(columns={
                            'Variable': 'variable', 'Factor': 'factor', 'Producto': 'producto', 'Precio': 'precio',
                            'Plaza': 'plaza', 'Promoción': 'promocion', 'Rating': 'rating', 'Weight %': 'weight_percent',
                            'Valor': 'valor', 'Total': 'total'
                        })
                        df_to_save = procesar_made_madi(df_to_save.to_csv(sep='\t', index=False), tipo_matriz)
                        supabase.table('matriz_marketing').delete().eq('empresa_id', empresa_id).eq('tipo_matriz', tipo_matriz).execute()
                        df_to_save['empresa_id'] = empresa_id
                        df_to_save['tipo_matriz'] = tipo_matriz
                        supabase.table('matriz_marketing').insert(df_to_save.to_dict(orient='records')).execute()
                        st.success(f"Cambios en {tipo_matriz} guardados."); 
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al guardar {tipo_matriz}: {e}")
                total_score = pd.to_numeric(df_db['total'], errors='coerce').sum()
                st.metric(f"Puntaje Total {tipo_matriz}", f"{total_score}")
            else:
                st.info(f"Aún no hay datos para la Matriz {tipo_matriz}. Pega los datos desde Excel para comenzar.")

        diag_tab1, diag_tab2, diag_tab3, diag_tab4, diag_tab5 = st.tabs([
            "Matriz MADE", "Matriz MADI", "Matriz de Posicionamiento", "Matriz PEST", "Matriz FODA Numérico"
        ])

        # --- MADE ---
        with diag_tab1:
            st.subheader("MADE")
            # 1. Entrada de datos
            with st.expander("📋 Pegar datos de MADE desde Excel"):
                made_paste_data = st.text_area("Pega tus datos de MADE aquí", height=200, key="paste_MADE")
                if st.button("Procesar y Guardar Datos de MADE", key="process_made", disabled=not puede_editar):
                    if made_paste_data:
                        try:
                            df_made = procesar_made_madi(made_paste_data, 'MADE')
                            supabase.table('matriz_marketing').delete().eq('empresa_id', empresa_id).eq('tipo_matriz', 'MADE').execute()
                            df_made['empresa_id'] = empresa_id
                            df_made['tipo_matriz'] = 'MADE'
                            supabase.table('matriz_marketing').insert(df_made.to_dict(orient='records')).execute()
                            st.success(f"¡{len(df_made)} filas importadas a MADE exitosamente!"); 
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al procesar datos de MADE: {e}")
            # 2. Mostrar datos existentes
            df_made_actual = get_datos_tabla('matriz_marketing', empresa_id, tipo_matriz_filter='MADE')
            if not df_made_actual.empty:
                st.write("**Datos Actuales:**")
                st.dataframe(df_made_actual.drop(columns=['id', 'empresa_id', 'tipo_matriz'], errors='ignore'), use_container_width=True)

            st.divider()
            # 3. Análisis con IA
            st.subheader("📊 Análisis de MADE")
            if st.button("🤖 Generar Análisis MADE con IA", key="gen_made_ia", disabled=not puede_editar):
                with st.spinner("Analizando Marketing Interno..."):
                    contexto = df_made_actual.to_string() if not df_made_actual.empty else "Sin datos numéricos"
                    analisis_generado = generar_analisis_ia("MADE (Marketing Interno)", contexto, empresa_id=empresa_id)
                    st.session_state['made_analisis_temp'] = analisis_generado
                    st.rerun()

            # 4. Formulario para guardar análisis
            with st.form("form_analisis_made"):
                analisis_made_val = st.session_state.get('made_analisis_temp', empresa_data.get('analisis_made', ''))
                analisis_made_text = st.text_area("Análisis de Marketing Interno (MADE)", value=analisis_made_val, height=200, disabled=not puede_editar)
                if st.form_submit_button("💾 Guardar Análisis MADE", disabled=not puede_editar):
                    guardar_analisis_db(empresa_id, 'made', analisis_made_text)

            # 5. Mostrar último análisis
            mostrar_ultimo_analisis_guardado(empresa_data, 'made')

            # --- MADI ---
        with diag_tab2:
            st.subheader("MADI")
            with st.expander("📋 Pegar datos de MADI desde Excel"):
                madi_paste_data = st.text_area("Pega tus datos de MADI aquí", height=200, key="paste_MADI")
                if st.button("Procesar y Guardar Datos de MADI", key="process_madi", disabled=not puede_editar):
                    if madi_paste_data:
                        try:
                            df_madi = procesar_made_madi(madi_paste_data, 'MADI')
                            supabase.table('matriz_marketing').delete().eq('empresa_id', empresa_id).eq('tipo_matriz', 'MADI').execute()
                            df_madi['empresa_id'] = empresa_id
                            df_madi['tipo_matriz'] = 'MADI'
                            supabase.table('matriz_marketing').insert(df_madi.to_dict(orient='records')).execute()
                            st.success(f"¡{len(df_madi)} filas importadas a MADI exitosamente!"); 
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al procesar datos de MADI: {e}")
                    else:
                        st.warning("El área de texto está vacía. Pega tus datos para procesar.")

            # Mostrar datos existentes (fuera del expander)
            df_madi_actual = get_datos_tabla('matriz_marketing', empresa_id, tipo_matriz_filter='MADI')
            if not df_madi_actual.empty:
                st.write("**Datos Actuales:**")
                st.dataframe(df_madi_actual.drop(columns=['id', 'empresa_id', 'tipo_matriz'], errors='ignore'), use_container_width=True)

            st.divider()
            # Análisis con IA
            st.subheader("📊 Análisis de MADI")
            if st.button("🤖 Generar Análisis MADI con IA", key="gen_madi_ia", disabled=not puede_editar):
                with st.spinner("Analizando Marketing Externo..."):
                    contexto = df_madi_actual.to_string() if not df_madi_actual.empty else "Sin datos numéricos"
                    analisis_generado = generar_analisis_ia("MADI (Marketing Externo)", contexto, empresa_id=empresa_id)
                    st.session_state['madi_analisis_temp'] = analisis_generado
                    st.rerun()

            with st.form("form_analisis_madi"):
                analisis_madi_val = st.session_state.get('madi_analisis_temp', empresa_data.get('analisis_madi', ''))
                analisis_madi_text = st.text_area("Análisis de Marketing Externo (MADI)", value=analisis_madi_val, height=200, disabled=not puede_editar)
                if st.form_submit_button("💾 Guardar Análisis MADI", disabled=not puede_editar):
                    guardar_analisis_db(empresa_id, 'madi', analisis_madi_text)

            mostrar_ultimo_analisis_guardado(empresa_data, 'madi')

        # --- POSICIONAMIENTO ---
        with diag_tab3:
            st.subheader("Matriz de Posicionamiento")
            coord_x_val = float(empresa_data.get('posicionamiento_x') or 0)
            coord_y_val = float(empresa_data.get('posicionamiento_y') or 0)

            # 1. Entrada de datos
            with st.form("form_posicionamiento"):
                coord_x = st.number_input("Coordenada X", value=coord_x_val, disabled=not puede_editar)
                coord_y = st.number_input("Coordenada Y", value=coord_y_val, disabled=not puede_editar)
                if st.form_submit_button("Guardar Coordenadas", disabled=not puede_editar):
                    try:
                        supabase.table('empresas').update({
                            "posicionamiento_x": coord_x, 
                            "posicionamiento_y": coord_y
                        }).eq('id', empresa_id).execute()
                        st.success("Coordenadas guardadas."); 
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al guardar coordenadas: {e}")

            # 2. Visualización
            fig, ax = plt.subplots()
            ax.axhline(0, color='gray', lw=1); ax.axvline(0, color='gray', lw=1)
            ax.plot(coord_x_val, coord_y_val, 'ro', markersize=10)
            ax.set_title("Matriz de Posicionamiento"); ax.set_xlabel("Eje X"); ax.set_ylabel("Eje Y")
            ax.grid(True, which='both', linestyle='--', linewidth=0.5)
            st.pyplot(fig)

            st.divider()
            # 3. Análisis IA
            st.subheader("📊 Análisis de Posicionamiento")
            if st.button("🤖 Generar Análisis de Posicionamiento con IA", key="gen_pos_ia", disabled=not puede_editar):
                with st.spinner("Analizando posición competitiva..."):
                    contexto = f"Coordenadas X: {coord_x_val}, Y: {coord_y_val}"
                    analisis_generado = generar_analisis_ia("Posicionamiento Competitivo", contexto, empresa_id=empresa_id)
                    st.session_state['posicionamiento_analisis_temp'] = analisis_generado
                    st.rerun()

            with st.form("form_analisis_pos"):
                analisis_pos_val = st.session_state.get('posicionamiento_analisis_temp', empresa_data.get('analisis_posicionamiento', ''))
                analisis_pos_text = st.text_area("Análisis de Posicionamiento Competitivo", value=analisis_pos_val, height=200, disabled=not puede_editar)
                if st.form_submit_button("💾 Guardar Análisis", disabled=not puede_editar):
                    guardar_analisis_db(empresa_id, 'posicionamiento', analisis_pos_text)

            mostrar_ultimo_analisis_guardado(empresa_data, 'posicionamiento')

        # --- PEST ---
        with diag_tab4:
            st.subheader("Análisis PEST")
            with st.expander("📋 Pegar datos desde Excel"):
                pest_paste_data = st.text_area("Pega tus datos PEST aquí (columnas: categoria, factor, tipo_foda, puntaje, importancia)", height=200, key="pest_input")
                if st.button("Procesar y Guardar Datos PEST", key="process_pest", disabled=not puede_editar):
                    if pest_paste_data:
                        try:
                            df_pasted = pd.read_csv(StringIO(pest_paste_data), sep='\t', header=0)
                            df_pasted.columns = ['categoria', 'factor', 'tipo_foda', 'puntaje', 'importancia']
                            df_pasted['valor_ponderado'] = pd.to_numeric(df_pasted['puntaje'], errors='coerce') * (pd.to_numeric(df_pasted['importancia'], errors='coerce') / 100.0)
                            df_pasted['empresa_id'] = empresa_id
                            df_pasted['tipo_matriz'] = 'PEST'
                            supabase.table('matrices').delete().eq('empresa_id', empresa_id).eq('tipo_matriz', 'PEST').execute()
                            supabase.table('matrices').insert(df_pasted.to_dict(orient='records')).execute()
                            st.success(f"¡{len(df_pasted)} filas importadas a PEST exitosamente!"); 
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al procesar los datos: {e}.")

            df_pest = get_datos_tabla('matrices', empresa_id, tipo_matriz_filter='PEST')
            if not df_pest.empty:
                st.write("**Datos PEST Actuales:**")
                edited_pest = st.data_editor(df_pest.drop(columns=['id', 'empresa_id', 'tipo_matriz'], errors='ignore'), num_rows="dynamic", key="editor_pest", use_container_width=True, disabled=not puede_editar)
                if st.button("💾 Guardar Cambios en PEST", key="save_pest_changes", disabled=not puede_editar):
                    try:
                        supabase.table('matrices').delete().eq('empresa_id', empresa_id).eq('tipo_matriz', 'PEST').execute()
                        if not edited_pest.empty:
                            edited_pest['empresa_id'] = empresa_id
                            edited_pest['tipo_matriz'] = 'PEST'
                            supabase.table('matrices').insert(edited_pest.to_dict(orient='records')).execute()
                        st.success("Cambios en PEST guardados."); 
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al guardar PEST: {e}")
                total_ponderado = pd.to_numeric(df_pest['valor_ponderado'], errors='coerce').sum()
                st.metric("Puntaje Ponderado Total PEST", f"{total_ponderado:.2f}")

            st.divider()
            st.subheader("📊 Análisis PEST")
            if st.button("🤖 Generar Análisis PEST con IA", key="gen_pest_ia", disabled=not puede_editar):
                with st.spinner("Analizando entorno PEST..."):
                    contexto = df_pest.to_string() if not df_pest.empty else "Sin datos numéricos"
                    analisis_generado = generar_analisis_ia("PEST (Político, Económico, Social, Tecnológico)", contexto, empresa_id=empresa_id)
                    st.session_state['pest_analisis_temp'] = analisis_generado
                    st.rerun()

            with st.form("form_analisis_pest"):
                analisis_pest_val = st.session_state.get('pest_analisis_temp', empresa_data.get('analisis_pest', ''))
                analisis_pest_text = st.text_area("Análisis del Entorno PEST", value=analisis_pest_val, height=200, disabled=not puede_editar)
                if st.form_submit_button("💾 Guardar Análisis PEST", disabled=not puede_editar):
                    guardar_analisis_db(empresa_id, 'pest', analisis_pest_text)

            mostrar_ultimo_analisis_guardado(empresa_data, 'pest')

        # --- FODA ---
        with diag_tab5:
            st.subheader("Análisis FODA Cruzado (Numérico)")

            with st.expander("📋 Pegar datos de FODA Cruzado desde Excel"):
                st.info("💡 Solo se procesarán los items con **impacto ≥ 3**")
                foda_paste_data = st.text_area(
                    "Pega tus datos de FODA aquí (columnas: cuadrante, factor_fila, factor_columna, impacto)", 
                    height=200, 
                    key="foda_paste"
                )

                if st.button("Procesar y Guardar Datos FODA", key="process_foda", disabled=not puede_editar):
                    if foda_paste_data:
                        try:
                            import io

                            # Leer datos pegados
                            df_foda_pasted = pd.read_csv(io.StringIO(foda_paste_data), sep='\t', header=0)
                            df_foda_pasted.columns = ['cuadrante', 'factor_fila', 'factor_columna', 'impacto']

                            # Convertir impacto a numérico
                            df_foda_pasted['impacto'] = pd.to_numeric(df_foda_pasted['impacto'], errors='coerce')

                            # FILTRAR: Solo impacto >= 3
                            df_foda_filtrado = df_foda_pasted[df_foda_pasted['impacto'] >= 3].copy()

                            # Contar cuántos se eliminaron
                            total_original = len(df_foda_pasted)
                            total_filtrado = len(df_foda_filtrado)
                            eliminados = total_original - total_filtrado

                            if eliminados > 0:
                                st.warning(f"⚠️ Se eliminaron **{eliminados} items** con impacto < 3")
                                st.info(f"✅ Se procesarán **{total_filtrado} items** con impacto ≥ 3")

                            if df_foda_filtrado.empty:
                                st.error("❌ No hay items con impacto ≥ 3 para procesar")
                            else:
                                # CALCULAR PESO EN PORCENTAJE
                                suma_total_impacto = df_foda_filtrado['impacto'].sum()
                                df_foda_filtrado['peso_porcentaje'] = (df_foda_filtrado['impacto'] / suma_total_impacto * 100).round(2)

                                # Convertir impacto a entero
                                df_foda_filtrado['impacto'] = df_foda_filtrado['impacto'].fillna(0).astype(int)
                                df_foda_filtrado['empresa_id'] = empresa_id

                                # Seleccionar solo columnas que existen en la BD (sin peso_porcentaje)
                                columnas_bd = ['cuadrante', 'factor_fila', 'factor_columna', 'impacto', 'empresa_id']
                                df_guardar = df_foda_filtrado[columnas_bd].copy()

                                # Mostrar preview con peso calculado (solo en UI)
                                with st.expander("👁️ Vista previa de datos a guardar"):
                                    st.dataframe(
                                        df_foda_filtrado[['cuadrante', 'factor_fila', 'factor_columna', 'impacto', 'peso_porcentaje']], 
                                        use_container_width=True
                                    )
                                    st.info(f"Suma total de impactos: {suma_total_impacto}")

                                # Eliminar datos anteriores y guardar nuevos
                                supabase.table('foda_cruzado').delete().eq('empresa_id', empresa_id).execute()
                                supabase.table('foda_cruzado').insert(df_guardar.to_dict(orient='records')).execute()

                                st.success(f"¡{len(df_guardar)} filas importadas! (Peso % calculado para análisis)")
                                st.rerun()

                        except Exception as e:
                            st.error(f"Error al procesar los datos: {e}.")
                            st.info("Asegúrate de que el formato sea: cuadrante | factor_fila | factor_columna | impacto")

            # Mostrar datos existentes
            df_foda = get_datos_tabla('foda_cruzado', empresa_id)
            if not df_foda.empty:
                st.write("**Datos FODA Actuales:**")

                # Calcular peso en porcentaje dinámicamente (no guardar en BD)
                suma_total = pd.to_numeric(df_foda['impacto'], errors='coerce').sum()
                if suma_total > 0:
                    df_foda['peso_porcentaje'] = (df_foda['impacto'] / suma_total * 100).round(2)
                else:
                    df_foda['peso_porcentaje'] = 0

                # Reordenar columnas para mostrar peso después de impacto
                cols_orden = ['cuadrante', 'factor_fila', 'factor_columna', 'impacto', 'peso_porcentaje']
                cols_existentes = [c for c in cols_orden if c in df_foda.columns]
                otras_cols = [c for c in df_foda.columns if c not in cols_orden and c not in ['id', 'empresa_id']]
                df_mostrar = df_foda[cols_existentes + otras_cols]

                edited_foda = st.data_editor(
                    df_mostrar.drop(columns=['id', 'empresa_id'], errors='ignore'), 
                    num_rows="dynamic", 
                    key="editor_foda", 
                    use_container_width=True, 
                    disabled=not puede_editar
                )

                if st.button("💾 Guardar Cambios en FODA", key="save_foda_changes", disabled=not puede_editar):
                    try:
                        # Guardar solo columnas de la BD (sin peso_porcentaje)
                        columnas_bd = ['cuadrante', 'factor_fila', 'factor_columna', 'impacto']
                        for col in columnas_bd:
                            if col not in edited_foda.columns:
                                edited_foda[col] = None

                        df_guardar = edited_foda[columnas_bd].copy()
                        df_guardar['empresa_id'] = empresa_id

                        supabase.table('foda_cruzado').delete().eq('empresa_id', empresa_id).execute()
                        if not df_guardar.empty:
                            supabase.table('foda_cruzado').insert(df_guardar.to_dict(orient='records')).execute()
                        st.success("Cambios en FODA guardados.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al guardar FODA: {e}")

                # Análisis con PESO EN PORCENTAJE
                analisis_df, resumen_foda, estrategia_principal, pesos_foda = analizar_foda_peso(df_foda)

                if analisis_df is not None:
                    st.subheader("🎯 Postura Competitiva Sugerida (por Peso %)")
                    st.info(f"Estrategia Principal: {estrategia_principal}")

                    col1, col2 = st.columns(2)
                    with col1:
                        # Mostrar tabla con PESO %
                        st.dataframe(analisis_df, use_container_width=True)

                        # Mostrar suma total de pesos
                        total_peso = analisis_df['Peso % Total'].sum()
                        st.caption(f"Suma total de pesos: {total_peso:.2f}%")

                    with col2:
                        # Gráfico con pesos
                        grafico_foda = generar_grafico_foda_radar_peso(pesos_foda)
                        if grafico_foda: 
                            st.image(grafico_foda)

            st.divider()
            st.subheader("📊 Análisis FODA")

            if st.button("🤖 Generar Análisis FODA con IA", key="gen_foda_ia", disabled=not puede_editar):
                with st.spinner("Analizando matrices FODA..."):
                    contexto = df_foda.to_string() if not df_foda.empty else "Sin datos numéricos"
                    analisis_generado = generar_analisis_ia("FODA Cruzado", contexto, empresa_id=empresa_id)
                    st.session_state['foda_analisis_temp'] = analisis_generado
                    st.rerun()

            with st.form("form_analisis_foda"):
                analisis_foda_val = st.session_state.get('foda_analisis_temp', empresa_data.get('analisis_foda', ''))
                analisis_foda_text = st.text_area("Análisis FODA Cruzado", value=analisis_foda_val, height=200, disabled=not puede_editar)
                if st.form_submit_button("💾 Guardar Análisis FODA", disabled=not puede_editar):
                    guardar_analisis_db(empresa_id, 'foda', analisis_foda_text)

            mostrar_ultimo_analisis_guardado(empresa_data, 'foda')

    # --- PESTAÑA 3: ESTRATEGIA (CORREGIDA CON GENERACIÓN IA) ---
