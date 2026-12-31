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

from ui.theme import render_page_header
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
    guardar_estado_resultados,
    guardar_paquete_financiero,
    reemplazar_operativizacion_transaccional,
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
from services.finance_calculations import generar_proyecciones, calcular_indicadores


def render_operativizacion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

    render_page_header("Operativización y presupuesto", "Traduce las estrategias en actividades, responsables, plazos y recursos.", "EJECUCIÓN Y CONTROL")
    
    # Obtener estrategias generadas
    df_estrategias_oper = get_datos_tabla('estrategias_generadas', empresa_id)
    
    if df_estrategias_oper.empty:
        st.warning("No hay estrategias disponibles. Genera estrategias primero en la pestaña 'Estrategia'.")
        st.stop()
    
    st.info(f"📋 Se encontraron {len(df_estrategias_oper)} estrategias para operativizar.")
    
    # Botón para generar/poblar el cuadro de operativización automáticamente
    col1, col2 = st.columns([1, 2])
    with col1:
        if st.button("🔄 Generar/Actualizar Cuadro de Operativización", type="primary", disabled=not puede_editar):
            with st.spinner("Desglosando estrategias en actividades..."):
                try:
                    # Obtener operativización existente para preservar datos ya ingresados
                    df_oper_existente = get_datos_tabla('operativizacion', empresa_id, strict=True)
                    datos_existentes = {}
                    if not df_oper_existente.empty:
                        for _, row in df_oper_existente.iterrows():
                            key = f"{row.get('estrategia_id', '')}_{row.get('numero_actividad', '')}"
                            datos_existentes[key] = {
                                'plazo': row.get('plazo', ''),
                                'responsable': row.get('responsable', ''),
                                'costo': row.get('costo', 0)
                            }
                    
                    # Preparar el nuevo cuadro sin borrar el existente.
                    # El reemplazo se ejecuta atómicamente en PostgreSQL.
                    nuevas_actividades = []
                    
                    for _, estrategia in df_estrategias_oper.iterrows():
                        # Dividir las actividades de la estrategia
                        actividades_texto = estrategia.get('actividades', '')
                        import re
                        lista_actividades = re.split(r'[,;\n]+', actividades_texto)
                        lista_actividades = [act.strip() for act in lista_actividades if act.strip()]
                        
                        if not lista_actividades:
                            lista_actividades = ["Implementación general de la estrategia"]
                        
                        for num_act, actividad in enumerate(lista_actividades, 1):
                            key = f"{estrategia['id']}_{num_act}"
                            datos_previos = datos_existentes.get(key, {})
                            
                            nueva_act = {
                                'empresa_id': empresa_id,
                                'estrategia_id': estrategia['id'],
                                'cuadrante': estrategia['cuadrante'],
                                'estrategia_nombre': estrategia['estrategia'],
                                'plan_asignado': estrategia['plan_asignado'],
                                'numero_actividad': num_act,
                                'descripcion_actividad': actividad,
                                'plazo': datos_previos.get('plazo', ''),
                                'responsable': datos_previos.get('responsable', ''),
                                'costo': datos_previos.get('costo', 0),
                                'importancia': estrategia.get('importancia', 'Media')
                            }
                            nuevas_actividades.append(nueva_act)
                    
                    if nuevas_actividades:
                        resultado = reemplazar_operativizacion_transaccional(
                            empresa_id, nuevas_actividades
                        )
                        if resultado.get("actividades_guardadas") != len(nuevas_actividades):
                            raise RuntimeError("La cantidad de actividades guardadas no coincide.")
                        st.success(f"✅ {len(nuevas_actividades)} actividades generadas de {len(df_estrategias_oper)} estrategias.")
                        st.rerun()
                
                except Exception as e:
                    st.error(f"Error al generar operativización: {e}")
    
    with col2:
        st.caption("Este botón desglosa cada estrategia en sus actividades específicas para que solo edites plazo, responsable y costo.")
    
    st.divider()
    
    # Mostrar y editar el cuadro de operativización
    st.subheader("📋 Cuadro de Operativización por Actividades")
    
    df_oper = get_datos_tabla('operativizacion', empresa_id)
    
    if not df_oper.empty:
        # Calcular totales
        total_costo = pd.to_numeric(df_oper['costo'], errors='coerce').fillna(0).sum()
        total_actividades = len(df_oper)
        
        # Métricas resumen
        col_met1, col_met2, col_met3, col_met4 = st.columns(4)
        with col_met1:
            st.metric("💰 Costo Total", f"${total_costo:,.2f}")
        with col_met2:
            st.metric("📊 Total Actividades", total_actividades)
        with col_met3:
            st.metric("🎯 Estrategias", df_oper['estrategia_id'].nunique())
        with col_met4:
            promedio_costo = total_costo / total_actividades if total_actividades > 0 else 0
            st.metric("💵 Promedio por Actividad", f"${promedio_costo:,.2f}")

        df_pg_chk = get_datos_tabla('perdida_ganancia', empresa_id)
        if not df_pg_chk.empty and total_costo > 0:
            pg_row = df_pg_chk.iloc[0]
            util_neta = float(pg_row.get('utilidad_neta') or 0)
            ingresos_pg = float(pg_row.get('ingresos_ventas') or 0)
            if util_neta > 0 and total_costo > util_neta:
                st.warning(
                    f"⚠️ **Alerta financiera:** El presupuesto operativo (${total_costo:,.2f}) supera la utilidad neta del último año (${util_neta:,.2f}). "
                    "Considera priorizar actividades de cuadrantes críticos o escalonar la inversión."
                )
            elif ingresos_pg > 0 and (total_costo / ingresos_pg) > 0.35:
                st.info(
                    f"💡 El presupuesto del plan representa el **{(total_costo / ingresos_pg) * 100:.1f}%** de tus ingresos anuales (${ingresos_pg:,.2f})."
                )
        
        st.divider()
        
        # Preparar datos para el editor
        df_oper['ref_estrategia'] = df_oper['cuadrante'] + " - " + df_oper['estrategia_nombre'].str[:50] + "..."
        
        # Ordenar por cuadrante y número de actividad
        orden_cuadrantes = {'FO': 1, 'FA': 2, 'DO': 3, 'DA': 4}
        df_oper['orden_cuadrante'] = df_oper['cuadrante'].map(orden_cuadrantes)
        df_oper = df_oper.sort_values(['orden_cuadrante', 'estrategia_id', 'numero_actividad'])
        
        # Seleccionar y renombrar columnas para mostrar
        columnas_mostrar = [
            'ref_estrategia', 'numero_actividad', 'descripcion_actividad', 
            'plazo', 'responsable', 'costo', 'plan_asignado', 'importancia'
        ]
        
        df_display = df_oper[columnas_mostrar].copy()
        df_display.columns = [
            'Estrategia (Referencia)', 'N°', 'Actividad', 
            'Plazo', 'Responsable', 'Costo ($)', 'Plan Asignado', 'Importancia'
        ]
        
        # Editor de datos
        st.write("**Edita directamente el Plazo, Responsable y Costo de cada actividad:**")
        
        edited_df = st.data_editor(
            df_display,
            num_rows="fixed",
            key="editor_oper_actividades",
            use_container_width=True,
            disabled=not puede_editar,
            column_config={
                'Estrategia (Referencia)': st.column_config.TextColumn("Estrategia", disabled=True, width="medium"),
                'N°': st.column_config.NumberColumn("N°", disabled=True, width="small"),
                'Actividad': st.column_config.TextColumn("Descripción de la Actividad", disabled=True, width="large"),
                'Plazo': st.column_config.TextColumn("⏱️ Plazo", width="medium"),
                'Responsable': st.column_config.TextColumn("👤 Responsable", width="medium"),
                'Costo ($)': st.column_config.NumberColumn("💰 Costo ($)", min_value=0, step=100, format="$%.2f", width="medium"),
                'Plan Asignado': st.column_config.TextColumn("Plan", disabled=True, width="small"),
                'Importancia': st.column_config.TextColumn("Importancia", disabled=True, width="small")
            },
            hide_index=True
        )
        
        # Botón para guardar cambios
        if st.button("💾 Guardar Cambios del Cuadro de Operativización", type="primary", disabled=not puede_editar):
            try:
                # Reconstruir el dataframe completo con IDs
                df_completo = df_oper.copy()
                
                # Actualizar solo las columnas editables
                df_completo['plazo'] = edited_df['Plazo'].values
                df_completo['responsable'] = edited_df['Responsable'].values
                df_completo['costo'] = edited_df['Costo ($)'].values
                
                # Reemplazar el cuadro completo en una sola transacción.
                columnas_guardar = [
                    'empresa_id', 'estrategia_id', 'cuadrante', 'estrategia_nombre',
                    'plan_asignado', 'numero_actividad', 'descripcion_actividad',
                    'plazo', 'responsable', 'costo', 'importancia'
                ]
                datos_guardar = df_completo[columnas_guardar].to_dict(orient='records')
                for fila in datos_guardar:
                    fila['numero_actividad'] = str(fila['numero_actividad'])
                    fila['costo'] = float(fila['costo'] or 0)
                reemplazar_operativizacion_transaccional(empresa_id, datos_guardar)
                
                st.success("✅ Cuadro de operativización guardado correctamente.")
                st.rerun()
                
            except Exception as e:
                st.error(f"Error al guardar: {e}")
        
        st.divider()
        
        # Vista resumen por estrategia
        with st.expander("📊 Ver Resumen por Estrategia"):
            resumen = df_oper.groupby(['cuadrante', 'estrategia_nombre']).agg({
                'costo': 'sum',
                'descripcion_actividad': 'count',
                'plazo': lambda x: list(x.unique()),
                'responsable': lambda x: list(x.dropna().unique())
            }).reset_index()
            
            resumen.columns = ['Cuadrante', 'Estrategia', 'Costo Total', 'N° Actividades', 'Plazos', 'Responsables']
            
            for _, row in resumen.iterrows():
                with st.container():
                    col_r1, col_r2, col_r3 = st.columns([3, 1, 1])
                    with col_r1:
                        st.write(f"**{row['Cuadrante']}**: {row['Estrategia'][:60]}...")
                    with col_r2:
                        st.write(f"💰 ${row['Costo Total']:,.2f}")
                    with col_r3:
                        st.write(f"📋 {int(row['N° Actividades'])} act.")
                st.divider()
        
        # Vista resumen por plan asignado
        with st.expander("📈 Ver Distribución por Plan"):
            fig = px.pie(
                df_oper, 
                names='plan_asignado', 
                values='costo',
                title='Distribución de Costos por Plan Estratégico',
                hole=0.4
            )
            st.plotly_chart(fig, use_container_width=True)
            
            tabla_planes = df_oper.groupby('plan_asignado').agg({
                'costo': 'sum',
                'descripcion_actividad': 'count'
            }).reset_index()
            tabla_planes.columns = ['Plan', 'Costo Total', 'N° Actividades']
            st.dataframe(tabla_planes, use_container_width=True, hide_index=True)
    
    else:
        st.info("👆 Haz clic en 'Generar/Actualizar Cuadro de Operativización' para crear el cuadro con todas las estrategias y sus actividades.")
    
    st.divider()
    
    # Estado de Pérdidas y Ganancias del ÚLTIMO AÑO
    st.subheader("💰 Estado de Pérdidas y Ganancias (Último Año Real)")
    df_pg = get_datos_tabla('perdida_ganancia', empresa_id)
    pg_guardado = df_pg.iloc[0].to_dict() if not df_pg.empty else {}
    sufijo_pg = str(empresa_id)

    with st.expander("📊 Ingresar Datos del Último Año"):
        with st.form("form_pygn"):
            st.write("**Ingresa los datos reales del último año fiscal:**")
            
            col1, col2 = st.columns(2)
            with col1:
                ingresos_ventas = st.number_input("Ingresos por Ventas", min_value=0.0, value=float(pg_guardado.get('ingresos_ventas') or 0), step=1000.0, key=f"pg_ingresos_{sufijo_pg}")
                costos_ventas = st.number_input("Costos de Ventas (COGS)", min_value=0.0, value=float(pg_guardado.get('costos_ventas') or 0), step=1000.0, key=f"pg_costos_{sufijo_pg}")
                gastos_operativos = st.number_input("Gastos Operativos", min_value=0.0, value=float(pg_guardado.get('gastos_operativos') or 0), step=1000.0, key=f"pg_gop_{sufijo_pg}")
            with col2:
                gastos_admin = st.number_input("Gastos Administrativos", min_value=0.0, value=float(pg_guardado.get('gastos_administrativos') or 0), step=1000.0, key=f"pg_gadm_{sufijo_pg}")
                gastos_ventas_marketing = st.number_input("Gastos de Ventas y Marketing", min_value=0.0, value=float(pg_guardado.get('gastos_ventas') or 0), step=1000.0, key=f"pg_gvta_{sufijo_pg}")
                otros_ingresos = st.number_input("Otros Ingresos", min_value=0.0, value=float(pg_guardado.get('otros_ingresos') or 0), step=1000.0, key=f"pg_oting_{sufijo_pg}")
            
            impuestos = st.number_input("Impuestos sobre la Renta", min_value=0.0, value=float(pg_guardado.get('impuestos') or 0), step=1000.0, key=f"pg_imp_{sufijo_pg}")
            utilidad_retenida = st.number_input("Utilidad Retenida del Año Anterior", min_value=0.0, value=float(pg_guardado.get('utilidad_retenida_anterior') or 0), step=1000.0, key=f"pg_uti_ret_{sufijo_pg}")
            
            submitted_pg = st.form_submit_button("💾 Guardar Estado P&G", disabled=not puede_editar)
        
        if submitted_pg:
            try:
                utilidad_bruta = ingresos_ventas - costos_ventas
                utilidad_operativa = utilidad_bruta - gastos_operativos - gastos_admin - gastos_ventas_marketing
                utilidad_antes_impuestos = utilidad_operativa + otros_ingresos
                utilidad_neta = utilidad_antes_impuestos - impuestos
                
                datos_pg = {
                    'empresa_id': empresa_id,
                    'ingresos_ventas': ingresos_ventas,
                    'costos_ventas': costos_ventas,
                    'gastos_operativos': gastos_operativos,
                    'gastos_administrativos': gastos_admin,
                    'gastos_ventas': gastos_ventas_marketing,
                    'otros_ingresos': otros_ingresos,
                    'impuestos': impuestos,
                    'utilidad_retenida_anterior': utilidad_retenida,
                    'utilidad_bruta': utilidad_bruta,
                    'utilidad_operativa': utilidad_operativa,
                    'utilidad_antes_impuestos': utilidad_antes_impuestos,
                    'utilidad_neta': utilidad_neta
                }
                
                guardar_estado_resultados(empresa_id, datos_pg)
                st.success("✅ Estado de Pérdidas y Ganancias guardado y verificado en la nube.")
                st.rerun()
            except Exception as e:
                st.error(f"Error al guardar P&G: {e}")
    
    if not df_pg.empty:
        st.write("**Resumen del Último Año:**")
        datos_pg = df_pg.iloc[0]
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Ingresos", f"${datos_pg['ingresos_ventas']:,.2f}")
        with col2:
            st.metric("Utilidad Bruta", f"${datos_pg['utilidad_bruta']:,.2f}")
        with col3:
            st.metric("Utilidad Operativa", f"${datos_pg['utilidad_operativa']:,.2f}")
        with col4:
            st.metric("Utilidad Neta", f"${datos_pg['utilidad_neta']:,.2f}")
    
    st.divider()
    
    # PROYECCIÓN con Análisis Costo-Beneficio
    st.subheader("📈 Proyección y Análisis Costo-Beneficio")
    
    if not df_pg.empty and not df_oper.empty:
        datos_base = df_pg.iloc[0]
        utilidad_antes_impuestos_base = float(datos_base.get("utilidad_antes_impuestos") or 0)
        impuestos_base = float(datos_base.get("impuestos") or 0)
        tasa_efectiva_base = (
            impuestos_base / utilidad_antes_impuestos_base
            if utilidad_antes_impuestos_base > 0 else 0
        )
        tasa_impuesto_default = int(round(min(max(tasa_efectiva_base, 0), 0.5) * 100))

        with st.form("form_proyeccion"):
            st.write("**Parámetros de Proyección:**")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                crecimiento_ventas = st.slider("Crecimiento en Ventas (%)", -50, 100, 10, key="proj_crec") / 100
                reduccion_costos = st.slider("Reducción de Costos (%)", 0, 50, 5, key="proj_red") / 100
            with col2:
                periodos_proyeccion = st.selectbox("Período de Proyección", ["1 año", "2 años", "3 años", "5 años"], key="proj_per")
                unidades_proyectadas = st.number_input("Unidades Totales Proyectadas", min_value=1, value=1000, key="proj_unid")
            with col3:
                inversion_total = st.number_input("Inversión Total Requerida ($)", min_value=0.0, value=float(total_costo), key="proj_inv")
                tasa_descuento = st.slider("Tasa de Descuento Anual (%)", 0, 30, 10, key="proj_tasa") / 100

            col4, col5 = st.columns(2)
            with col4:
                crecimiento_gastos = st.slider(
                    "Crecimiento anual de gastos operativos (%)", -50, 100, 0,
                    key="proj_crec_gastos"
                ) / 100
            with col5:
                tasa_impuesto = st.slider(
                    "Tasa de impuesto sobre utilidad antes de impuestos (%)",
                    0, 50, tasa_impuesto_default, key="proj_tasa_impuesto"
                ) / 100

            if utilidad_antes_impuestos_base > 0:
                st.caption(
                    f"Referencia: tasa efectiva calculada desde el P&G: "
                    f"{tasa_efectiva_base * 100:.1f}%. Puedes ajustarla para el escenario."
                )
            else:
                st.caption(
                    "No hay utilidad antes de impuestos positiva para estimar una tasa base. "
                    "Define el porcentaje aplicable a tu escenario."
                )

            submitted_proj = st.form_submit_button("🚀 Calcular Proyección y Costo-Beneficio", disabled=not puede_editar)
        
        # El procesamiento va FUERA del with st.form()
        if submitted_proj:
            try:
                anios = int(periodos_proyeccion.split()[0])
                filas_proyeccion = generar_proyecciones(
                    datos_base=datos_base,
                    crecimiento_ventas=crecimiento_ventas,
                    reduccion_costos=reduccion_costos,
                    crecimiento_gastos=crecimiento_gastos,
                    periodos=anios,
                    tasa_impuesto=tasa_impuesto,
                )
                indicadores = calcular_indicadores(
                    inversion_inicial=inversion_total,
                    proyecciones=filas_proyeccion,
                    tasa_descuento=tasa_descuento,
                    unidades_proyectadas=unidades_proyectadas,
                    tasa_impuesto=tasa_impuesto,
                )
                analisis_cb = {"empresa_id": empresa_id, **indicadores}

                guardar_paquete_financiero(
                    empresa_id, filas_proyeccion, analisis_cb
                )
                st.success("✅ Proyección y análisis Costo-Beneficio guardados y verificados.")
                st.session_state['mostrar_resultados_cb'] = True
                st.rerun()
                
            except Exception as e:
                st.error(f"Error en el cálculo: {e}")
        
        # Recuperar y mostrar resultados persistidos en cada entrada a la aplicación.
        df_cb = get_datos_tabla('analisis_costo_beneficio', empresa_id)
        df_proy = get_datos_tabla('proyeccion_financiera', empresa_id)

        if not df_cb.empty and not df_proy.empty:
            datos_cb = df_cb.iloc[0]
            
            st.divider()
            st.subheader("📊 Resultados del Análisis Costo-Beneficio")
            
            # Renombrar columnas para mostrar
            df_proy_display = df_proy.rename(columns={
                'anio': 'Año',
                'ingresos_proyectados': 'Ingresos Proyectados',
                'costos_proyectados': 'Costos Proyectados',
                'utilidad_neta_proyectada': 'Utilidad Neta Estimada'
            })
            
            st.write("**Proyección Financiera:**")
            st.caption(
                "La utilidad neta proyectada se utiliza como aproximación del flujo para el payback. "
                "No sustituye un flujo de caja libre: no incorpora depreciación, CAPEX periódico "
                "ni variaciones de capital de trabajo."
            )
            st.dataframe(df_proy_display, use_container_width=True, hide_index=True)
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['ingresos_proyectados'], 
                                   mode='lines+markers', name='Ingresos', line=dict(color='#176B68', width=3)))
            fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['costos_proyectados'], 
                                   mode='lines+markers', name='Costos', line=dict(color='#D9A441', width=3)))
            fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['utilidad_neta_proyectada'], 
                                   mode='lines+markers', name='Utilidad Neta Estimada', line=dict(color='#16A394', width=3)))
            fig.update_layout(title="Proyección Financiera", xaxis_title="Año", yaxis_title="Monto ($)")
            st.plotly_chart(fig, use_container_width=True)
            
            st.write("**Indicadores Costo-Beneficio:**")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown("### 💵 En DÓLARES")
                ratio_cb = datos_cb.get('relacion_costo_beneficio_dolares')
                st.metric("Relación Beneficio/Costo", "No aplica" if ratio_cb is None else f"{float(ratio_cb):.2f}")
                st.write(f"**Inversión inicial:** ${float(datos_cb['inversion_total']):,.2f}")
                st.write(f"**VPN (incluye inversión inicial):** ${float(datos_cb['vpn_total']):,.2f}")
                if ratio_cb is None:
                    st.info("No se puede calcular la relación B/C porque el valor presente de los costos es cero.")
                elif ratio_cb >= 1:
                    st.success(f"✅ Por cada $1 de costo presente, se generan ${float(ratio_cb):.2f} de beneficios presentes.")
                else:
                    st.error(f"❌ Los beneficios presentes son inferiores a los costos presentes.")
            
            with col2:
                st.markdown("### ⏱️ En TIEMPO")
                if datos_cb['payback_periodo_anios'] is not None:
                    st.metric("Periodo de Recuperación", f"{float(datos_cb['payback_periodo_anios']):.1f} años")
                    if float(datos_cb['payback_periodo_anios']) == 0:
                        st.success("✅ No requiere tiempo de recuperación: inversión inicial igual a cero.")
                    elif datos_cb['payback_periodo_anios'] <= 2:
                        st.success("✅ Recuperación rápida")
                    elif datos_cb['payback_periodo_anios'] <= 5:
                        st.info("ℹ️ Recuperación moderada")
                    else:
                        st.warning("⚠️ Recuperación lenta")
                else:
                    st.metric("Periodo de Recuperación", "No recuperable en el horizonte")
                    st.error("❌ Los flujos estimados no recuperan la inversión dentro del período proyectado.")
            
            with col3:
                st.markdown("### 📦 En UNIDADES")
                st.metric("Beneficio/Unidad", f"${float(datos_cb['beneficio_por_unidad']):,.2f}")
                st.metric("Costo/Unidad", f"${float(datos_cb['costo_por_unidad']):,.2f}")
                ratio_unidades = datos_cb.get('relacion_cb_unidades')
                st.metric("Relación B/C", "No aplica" if ratio_unidades is None else f"{float(ratio_unidades):.2f}")
                if ratio_unidades is None:
                    st.info("No hay costos presentes para calcular el indicador.")
                elif ratio_unidades >= 1:
                    st.success("✅ Beneficio presente superior al costo por unidad.")
                else:
                    st.error("❌ Beneficio presente inferior al costo por unidad.")
            
            st.divider()
            st.subheader("📝 Interpretación Ejecutiva")
            
            interpretaciones = []
            if ratio_cb is None:
                interpretaciones.append("**Indicador incompleto:** no existe un valor presente de costos positivo para evaluar la relación B/C.")
            elif ratio_cb >= 1.5:
                interpretaciones.append("**Relación B/C favorable:** los beneficios presentes superan ampliamente los costos presentes.")
            elif ratio_cb >= 1:
                interpretaciones.append("**Relación B/C positiva:** los beneficios presentes cubren los costos presentes.")
            else:
                interpretaciones.append("**Alerta:** los beneficios presentes no cubren los costos presentes.")

            if datos_cb['payback_periodo_anios'] is not None and datos_cb['payback_periodo_anios'] <= 3:
                interpretaciones.append("**Recuperación estimada:** el período calculado no supera tres años.")
            
            for interp in interpretaciones:
                st.write(f"• {interp}")
            
            puntos_positivos = sum([
                ratio_cb is not None and ratio_cb >= 1,
                datos_cb['payback_periodo_anios'] is not None and datos_cb['payback_periodo_anios'] <= 5,
                ratio_unidades is not None and ratio_unidades >= 1
            ])

            if ratio_cb is None:
                st.warning("No se emite una recomendación automática: faltan costos presentes para completar la evaluación.")
            elif puntos_positivos >= 2:
                st.success("### ✅ RECOMENDACIÓN PRELIMINAR: PROYECTO FAVORABLE")
            elif puntos_positivos == 1:
                st.warning("### ⚠️ RECOMENDACIÓN PRELIMINAR: REVISAR SUPUESTOS")
            else:
                st.error("### ❌ RECOMENDACIÓN PRELIMINAR: REVISAR VIABILIDAD")

    else:
        st.warning("Completa el Estado de Pérdidas y Ganancias y genera el Cuadro de Operativización para realizar la proyección.")


# --- PESTAÑA DASHBOARD: BUSINESS INTELLIGENCE INTEGRADO ---
