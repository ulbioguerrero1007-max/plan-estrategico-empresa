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


def render_dashboard():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

            st.header("📊 Dashboard Ejecutivo - Business Intelligence")
            st.markdown("*Análisis interactivo tipo Power BI con filtros dinámicos y visualizaciones en tiempo real*")

            # ============================================================
            # 1. CARGA DE TODOS LOS DATOS DISPONIBLES
            # ============================================================

            @st.cache_data(ttl=300)
            def cargar_todos_los_datos(empresa_id):
                datos = {}
                datos['empresa'] = get_datos_empresa(empresa_id)
                datos['estrategias'] = get_datos_tabla('estrategias_generadas', empresa_id)
                datos['foda'] = get_datos_tabla('foda_cruzado', empresa_id)
                datos['pest'] = get_datos_tabla('matrices', empresa_id, tipo_matriz_filter='PEST')
                datos['operativizacion'] = get_datos_tabla('operativizacion', empresa_id)
                datos['pg'] = get_datos_tabla('perdida_ganancia', empresa_id)
                datos['proyeccion'] = get_datos_tabla('proyeccion_financiera', empresa_id)
                datos['cmi'] = get_datos_tabla('estrategias_generadas', empresa_id)
                return datos

            # Verificar que empresa_id existe
            if not empresa_id:
                st.error("No se ha seleccionado una empresa")
                st.stop()

            datos = cargar_todos_los_datos(empresa_id)

            # ============================================================
            # 2. PANEL DE FILTROS GLOBALES (Tipo Power BI)
            # ============================================================

            st.subheader("🎛️ Filtros Globales")

            col_f1, col_f2, col_f3, col_f4 = st.columns(4)

            with col_f1:
                # Filtro por Cuadrante FODA
                if not datos['estrategias'].empty and 'cuadrante' in datos['estrategias'].columns:
                    cuadrantes = ['Todos'] + datos['estrategias']['cuadrante'].unique().tolist()
                else:
                    cuadrantes = ['Todos']
                filtro_cuadrante = st.selectbox("📍 Cuadrante FODA", cuadrantes, key="dash_cuadrante")

            with col_f2:
                # Filtro por Plan Funcional
                if not datos['estrategias'].empty and 'plan_asignado' in datos['estrategias'].columns:
                    planes = ['Todos'] + datos['estrategias']['plan_asignado'].unique().tolist()
                else:
                    planes = ['Todos']
                filtro_plan = st.selectbox("📋 Plan Funcional", planes, key="dash_plan")

            with col_f3:
                # Filtro por Importancia
                if not datos['estrategias'].empty and 'importancia' in datos['estrategias'].columns:
                    importancias = ['Todas'] + datos['estrategias']['importancia'].unique().tolist()
                else:
                    importancias = ['Todas']
                filtro_importancia = st.selectbox("⚡ Importancia", importancias, key="dash_importancia")

            with col_f4:
                # Filtro por Categoría PEST
                if not datos['pest'].empty and 'categoria' in datos['pest'].columns:
                    categorias_pest = ['Todas'] + datos['pest']['categoria'].unique().tolist()
                else:
                    categorias_pest = ['Todas']
                filtro_pest = st.selectbox("🌍 Categoría PEST", categorias_pest, key="dash_pest")

            # Filtros adicionales expandibles
            with st.expander("🔍 Filtros Avanzados"):
                col_f5, col_f6 = st.columns(2)
                with col_f5:
                    # Rango de impacto FODA
                    if not datos['foda'].empty and 'impacto' in datos['foda'].columns:
                        impacto_max_val = int(datos['foda']['impacto'].max()) if not datos['foda']['impacto'].isna().all() else 10
                        impacto_min_val = int(datos['foda']['impacto'].min()) if not datos['foda']['impacto'].isna().all() else 0
                        impacto_min, impacto_max = st.slider(
                            "Rango de Impacto FODA", 
                            min_value=impacto_min_val, 
                            max_value=max(impacto_max_val, 10), 
                            value=(impacto_min_val, impacto_max_val),
                            key="dash_impacto"
                        )
                    else:
                        impacto_min, impacto_max = 0, 10
                        st.slider("Rango de Impacto FODA", 0, 10, (0, 10), key="dash_impacto_disabled", disabled=True)

                with col_f6:
                    # Filtro por texto
                    filtro_texto = st.text_input("🔎 Buscar en estrategias", placeholder="Escribe palabra clave...", key="dash_texto")

            # Botón para aplicar filtros (simula refresh de Power BI)
            col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
            with col_btn1:
                aplicar_filtros = st.button("🔄 Aplicar Filtros", type="primary", key="dash_aplicar")
            with col_btn2:
                if st.button("❌ Limpiar Filtros", key="dash_limpiar"):
                    st.rerun()

            st.divider()

            # ============================================================
            # 3. APLICACIÓN DE FILTROS Y CÁLCULO DE MÉTRICAS
            # ============================================================

            # Filtrar estrategias
            df_estrategias_filtrado = datos['estrategias'].copy() if not datos['estrategias'].empty else pd.DataFrame()

            if not df_estrategias_filtrado.empty:
                if filtro_cuadrante != 'Todos' and 'cuadrante' in df_estrategias_filtrado.columns:
                    df_estrategias_filtrado = df_estrategias_filtrado[df_estrategias_filtrado['cuadrante'] == filtro_cuadrante]

                if filtro_plan != 'Todos' and 'plan_asignado' in df_estrategias_filtrado.columns:
                    df_estrategias_filtrado = df_estrategias_filtrado[df_estrategias_filtrado['plan_asignado'] == filtro_plan]

                if filtro_importancia != 'Todas' and 'importancia' in df_estrategias_filtrado.columns:
                    df_estrategias_filtrado = df_estrategias_filtrado[df_estrategias_filtrado['importancia'] == filtro_importancia]

                if filtro_texto and 'estrategia' in df_estrategias_filtrado.columns:
                    mask = df_estrategias_filtrado['estrategia'].str.contains(filtro_texto, case=False, na=False)
                    df_estrategias_filtrado = df_estrategias_filtrado[mask]

            # Filtrar PEST
            df_pest_filtrado = datos['pest'].copy() if not datos['pest'].empty else pd.DataFrame()

            if not df_pest_filtrado.empty:
                if filtro_pest != 'Todas' and 'categoria' in df_pest_filtrado.columns:
                    df_pest_filtrado = df_pest_filtrado[df_pest_filtrado['categoria'] == filtro_pest]

            # ============================================================
            # 4. KPIs PRINCIPALES (Tarjetas tipo Power BI)
            # ============================================================

            st.subheader("📈 Indicadores Clave de Desempeño (KPIs)")

            col_kpi1, col_kpi2, col_kpi3, col_kpi4, col_kpi5 = st.columns(5)

            # KPI 1: Total Estrategias Filtradas
            with col_kpi1:
                total_est = len(df_estrategias_filtrado) if not df_estrategias_filtrado.empty else 0
                total_est_original = len(datos['estrategias']) if not datos['estrategias'].empty else 0
                delta_est = total_est_original - total_est
                st.metric(
                    label="🎯 Estrategias",
                    value=total_est,
                    delta=f"-{delta_est} filtradas" if delta_est > 0 else "Todas",
                    delta_color="off"
                )

            # KPI 2: Inversión Total Operativizada
            with col_kpi2:
                inversion_total = 0
                if not datos['operativizacion'].empty and 'costo' in datos['operativizacion'].columns:
                    df_op = datos['operativizacion'].copy()
                    if filtro_plan != 'Todos' and 'plan_asignado' in df_op.columns:
                        df_op = df_op[df_op['plan_asignado'] == filtro_plan]
                    inversion_total = pd.to_numeric(df_op['costo'], errors='coerce').sum()
                st.metric(
                    label="💰 Inversión Total",
                    value=f"${inversion_total:,.0f}",
                    delta="Presupuesto" if inversion_total > 0 else "Sin datos"
                )

            # KPI 3: Score PEST Promedio
            with col_kpi3:
                score_pest = 0
                if not df_pest_filtrado.empty and 'valor_ponderado' in df_pest_filtrado.columns:
                    score_pest = pd.to_numeric(df_pest_filtrado['valor_ponderado'], errors='coerce').sum()
                st.metric(
                    label="🌍 Score PEST",
                    value=f"{score_pest:.2f}",
                    delta="Favorable" if score_pest > 2.5 else "Desafiante",
                    delta_color="normal" if score_pest > 2.5 else "inverse"
                )

            # KPI 4: Estrategias de Alta Importancia
            with col_kpi4:
                altas = 0
                if not df_estrategias_filtrado.empty and 'importancia' in df_estrategias_filtrado.columns:
                    altas = len(df_estrategias_filtrado[df_estrategias_filtrado['importancia'] == 'Alta'])
                st.metric(
                    label="⚡ Alta Prioridad",
                    value=altas,
                    delta="Requieren atención" if altas > 0 else "Sin alertas",
                    delta_color="inverse" if altas > 5 else "normal"
                )

            # KPI 5: Rentabilidad Esperada
            with col_kpi5:
                utilidad_total = 0
                if not datos['proyeccion'].empty and 'utilidad_neta_proyectada' in datos['proyeccion'].columns:
                    utilidad_total = pd.to_numeric(datos['proyeccion']['utilidad_neta_proyectada'], errors='coerce').sum()
                st.metric(
                    label="📈 Utilidad Proy.",
                    value=f"${utilidad_total:,.0f}",
                    delta="5 años" if utilidad_total > 0 else "Sin proyección"
                )

            st.divider()

            # ============================================================
            # 5. GRÁFICOS PRINCIPALES (Layout tipo Power BI)
            # ============================================================

            # Fila 1: Gráficos grandes
            col_graf1, col_graf2 = st.columns([2, 1])

            with col_graf1:
                st.subheader("🎯 Distribución de Estrategias")

                if not df_estrategias_filtrado.empty and 'cuadrante' in df_estrategias_filtrado.columns and 'plan_asignado' in df_estrategias_filtrado.columns:
                    try:
                        fig_burbuja = px.scatter(
                            df_estrategias_filtrado,
                            x='cuadrante',
                            y='plan_asignado',
                            color='cuadrante',
                            hover_data=['estrategia'] if 'estrategia' in df_estrategias_filtrado.columns else None,
                            size_max=60,
                            title="Mapa de Estrategias por Cuadrante y Plan"
                        )
                        fig_burbuja.update_layout(height=400)
                        st.plotly_chart(fig_burbuja, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error al generar gráfico: {e}")
                else:
                    st.info("No hay datos suficientes de estrategias")

            with col_graf2:
                st.subheader("📊 Matriz de Importancia")

                if not df_estrategias_filtrado.empty and 'importancia' in df_estrategias_filtrado.columns:
                    try:
                        imp_count = df_estrategias_filtrado['importancia'].value_counts()
                        fig_pastel = px.pie(
                            values=imp_count.values,
                            names=imp_count.index,
                            title="Distribución por Prioridad",
                            hole=0.4
                        )
                        fig_pastel.update_layout(height=400)
                        st.plotly_chart(fig_pastel, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error al generar gráfico: {e}")
                else:
                    st.info("No hay datos de importancia")

            st.divider()

            # Fila 2: Análisis PEST y FODA
            col_graf3, col_graf4 = st.columns(2)

            with col_graf3:
                st.subheader("🌍 Análisis PEST Interactivo")

                if not df_pest_filtrado.empty and 'categoria' in df_pest_filtrado.columns and 'valor_ponderado' in df_pest_filtrado.columns:
                    try:
                        pest_agrupado = df_pest_filtrado.groupby('categoria')['valor_ponderado'].sum().reset_index()
                        fig_pest = px.bar(
                            pest_agrupado,
                            x='categoria',
                            y='valor_ponderado',
                            color='categoria',
                            title="Impacto por Categoría PEST"
                        )
                        fig_pest.update_layout(height=350, showlegend=False)
                        st.plotly_chart(fig_pest, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error al generar gráfico PEST: {e}")
                else:
                    st.info("No hay datos PEST disponibles")

            with col_graf4:
                st.subheader("⚔️ Análisis FODA Cruzado")

                if not datos['foda'].empty and 'cuadrante' in datos['foda'].columns and 'impacto' in datos['foda'].columns:
                    try:
                        foda_pivot = datos['foda'].groupby('cuadrante')['impacto'].sum().reset_index()

                        colores_foda = {'FO': '#2ecc71', 'FA': '#e74c3c', 'DO': '#3498db', 'DA': '#f39c12'}
                        colores_barras = [colores_foda.get(c, '#95a5a6') for c in foda_pivot['cuadrante']]

                        fig_foda = go.Figure(data=go.Bar(
                            x=foda_pivot['cuadrante'],
                            y=foda_pivot['impacto'],
                            marker_color=colores_barras,
                            text=foda_pivot['impacto'],
                            textposition='auto'
                        ))
                        fig_foda.update_layout(
                            title="Puntaje por Cuadrante FODA",
                            height=350
                        )
                        st.plotly_chart(fig_foda, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error al generar gráfico FODA: {e}")
                else:
                    st.info("No hay datos FODA disponibles")

            st.divider()

            # ============================================================
            # 6. TABLA DINÁMICA TIPO EXCEL/POWER BI
            # ============================================================

            st.subheader("📋 Tabla Dinámica de Estrategias")

            if not df_estrategias_filtrado.empty:
                # Seleccionar columnas disponibles
                columnas_disponibles = []
                for col in ['cuadrante', 'estrategia', 'plan_asignado', 'importancia', 'actividades']:
                    if col in df_estrategias_filtrado.columns:
                        columnas_disponibles.append(col)

                if columnas_disponibles:
                    st.dataframe(
                        df_estrategias_filtrado[columnas_disponibles],
                        use_container_width=True,
                        hide_index=True
                    )

                    # Botones de exportación
                    col_exp1, col_exp2 = st.columns(2)
                    with col_exp1:
                        try:
                            csv = df_estrategias_filtrado.to_csv(index=False).encode('utf-8')
                            st.download_button(
                                label="📥 Descargar CSV",
                                data=csv,
                                file_name=f"estrategias_{empresa_id}.csv",
                                mime="text/csv",
                                key="dash_csv"
                            )
                        except Exception as e:
                            st.error(f"Error al generar CSV: {e}")

                    with col_exp2:
                        try:
                            buffer = io.BytesIO()
                            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                                df_estrategias_filtrado.to_excel(writer, sheet_name='Estrategias', index=False)

                            st.download_button(
                                label="📊 Descargar Excel",
                                data=buffer.getvalue(),
                                file_name=f"estrategias_{empresa_id}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                key="dash_excel"
                            )
                        except Exception as e:
                            st.warning("Instala 'openpyxl' para exportar a Excel: pip install openpyxl")
                else:
                    st.warning("No hay columnas disponibles para mostrar")
            else:
                st.warning("No hay estrategias que coincidan con los filtros")

            st.divider()

            # ============================================================
            # 7. ANÁLISIS DE PRESUPUESTO Y COSTOS
            # ============================================================

            if not datos['operativizacion'].empty and 'costo' in datos['operativizacion'].columns:
                st.subheader("💰 Análisis de Presupuesto")

                col_pres1, col_pres2 = st.columns(2)

                with col_pres1:
                    if 'plan_asignado' in datos['operativizacion'].columns:
                        try:
                            presupuesto_plan = datos['operativizacion'].groupby('plan_asignado')['costo'].sum().reset_index()
                            fig_pres = px.bar(
                                presupuesto_plan,
                                x='plan_asignado',
                                y='costo',
                                color='plan_asignado',
                                title="Inversión por Plan Funcional"
                            )
                            fig_pres.update_layout(height=350, showlegend=False)
                            st.plotly_chart(fig_pres, use_container_width=True)
                        except Exception as e:
                            st.error(f"Error: {e}")

                with col_pres2:
                    if 'descripcion_actividad' in datos['operativizacion'].columns:
                        try:
                            top_actividades = datos['operativizacion'].nlargest(10, 'costo')
                            if 'plan_asignado' in top_actividades.columns:
                                fig_top = px.bar(
                                    top_actividades,
                                    y='descripcion_actividad',
                                    x='costo',
                                    orientation='h',
                                    color='plan_asignado',
                                    title="Top 10 Actividades más Costosas"
                                )
                                fig_top.update_layout(height=350)
                                st.plotly_chart(fig_top, use_container_width=True)
                        except Exception as e:
                            st.error(f"Error: {e}")

            # ============================================================
            # 8. PROYECCIÓN FINANCIERA
            # ============================================================

            if not datos['proyeccion'].empty:
                cols_necesarios = ['anio', 'ingresos_proyectados', 'costos_proyectados', 'utilidad_neta_proyectada']
                if all(col in datos['proyeccion'].columns for col in cols_necesarios):
                    st.subheader("📈 Proyección Financiera")

                    try:
                        fig_proy = go.Figure()

                        fig_proy.add_trace(go.Scatter(
                            x=datos['proyeccion']['anio'],
                            y=datos['proyeccion']['ingresos_proyectados'],
                            mode='lines+markers',
                            name='Ingresos',
                            line=dict(color='#2ecc71', width=3)
                        ))

                        fig_proy.add_trace(go.Scatter(
                            x=datos['proyeccion']['anio'],
                            y=datos['proyeccion']['costos_proyectados'],
                            mode='lines+markers',
                            name='Costos',
                            line=dict(color='#e74c3c', width=3)
                        ))

                        fig_proy.add_trace(go.Scatter(
                            x=datos['proyeccion']['anio'],
                            y=datos['proyeccion']['utilidad_neta_proyectada'],
                            mode='lines+markers',
                            name='Utilidad Neta',
                            line=dict(color='#3498db', width=4)
                        ))

                        fig_proy.update_layout(
                            title="Proyección a 5 Años",
                            xaxis_title="Año",
                            yaxis_title="Monto ($)",
                            height=450,
                            hovermode='x unified'
                        )

                        st.plotly_chart(fig_proy, use_container_width=True)
                    except Exception as e:
                        st.error(f"Error en proyección: {e}")

            # ============================================================
            # 9. INSIGHTS CON IA
            # ============================================================

            st.divider()
            st.subheader("🤖 Insights y Recomendaciones")

            if st.button("💡 Generar Análisis con IA", key="dash_ia"):
                with st.spinner("Analizando datos..."):
                    # Preparar resumen
                    resumen_datos = f"""
    Estrategias: {total_est}
    Inversión: ${inversion_total:,.0f}
    Score PEST: {score_pest:.2f}
    Alta prioridad: {altas}
    """

                    contexto_emp_dash = construir_contexto_empresa(empresa_id)
                    prompt_insights = f"""Como Director Ejecutivo, analiza estos datos reales de la empresa y genera:
    1. INSIGHT PRINCIPAL (hallazgo clave)
    2. ALERTAS (máximo 2, concretas)
    3. OPORTUNIDADES (máximo 2, concretas)
    4. RECOMENDACIÓN PRIORITARIA (acción a 30 días)

    Empresa:
    {contexto_emp_dash}

    Métricas actuales: {resumen_datos}

    Sé directo, realista y accionable. Máximo 220 palabras."""

                    try:
                        insights = generar_respuesta_ia(prompt_insights, temperature=0.35)
                        st.markdown("### 📋 Análisis Generado:")
                        st.info(insights)
                    except Exception as e:
                        st.error(f"Error al generar análisis: {e}")    

        # --- PESTAÑA 9: RESUMEN Y CONCLUSIONES ---
