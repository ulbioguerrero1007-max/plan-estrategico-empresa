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


def render_operativizacion():
    ctx = get_active_context()
    empresa_id = ctx["empresa_id"]
    empresa_seleccionada = ctx["empresa_seleccionada"]
    empresa_data = ctx["empresa_data"]
    es_propietario = ctx["es_propietario"]
    es_editor = ctx["es_editor"]
    puede_editar = ctx["puede_editar"]
    permiso_actual = ctx["permiso_actual"]

        st.header("Operativización / Presupuesto")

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
                        df_oper_existente = get_datos_tabla('operativizacion', empresa_id)
                        datos_existentes = {}
                        if not df_oper_existente.empty:
                            for _, row in df_oper_existente.iterrows():
                                key = f"{row.get('estrategia_id', '')}_{row.get('numero_actividad', '')}"
                                datos_existentes[key] = {
                                    'plazo': row.get('plazo', ''),
                                    'responsable': row.get('responsable', ''),
                                    'costo': row.get('costo', 0)
                                }

                        # Eliminar operativización anterior
                        supabase.table('operativizacion').delete().eq('empresa_id', empresa_id).execute()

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
                            supabase.table('operativizacion').insert(nuevas_actividades).execute()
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

                    # Eliminar datos anteriores
                    supabase.table('operativizacion').delete().eq('empresa_id', empresa_id).execute()

                    # Insertar datos actualizados
                    columnas_guardar = [
                        'empresa_id', 'estrategia_id', 'cuadrante', 'estrategia_nombre',
                        'plan_asignado', 'numero_actividad', 'descripcion_actividad',
                        'plazo', 'responsable', 'costo', 'importancia'
                    ]

                    datos_guardar = df_completo[columnas_guardar].to_dict(orient='records')
                    supabase.table('operativizacion').insert(datos_guardar).execute()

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

                    existente_pg = supabase.table('perdida_ganancia').select('id').eq('empresa_id', empresa_id).limit(1).execute()
                    if existente_pg.data:
                        supabase.table('perdida_ganancia').update(datos_pg).eq('id', existente_pg.data[0]['id']).execute()
                    else:
                        supabase.table('perdida_ganancia').insert(datos_pg).execute()
                    if get_datos_tabla('perdida_ganancia', empresa_id).empty:
                        raise RuntimeError("Supabase no devolvió el registro después de guardarlo.")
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

                submitted_proj = st.form_submit_button("🚀 Calcular Proyección y Costo-Beneficio", disabled=not puede_editar)

            # El procesamiento va FUERA del with st.form()
            if submitted_proj:
                try:
                    anios = int(periodos_proyeccion.split()[0])

                    proyecciones = []
                    ingreso_actual = datos_base['ingresos_ventas']
                    costo_actual = datos_base['costos_ventas']

                    flujos_futuros = []

                    for anio_num in range(1, anios + 1):
                        ingreso_proy = ingreso_actual * ((1 + crecimiento_ventas) ** anio_num)
                        costo_proy = costo_actual * ((1 - reduccion_costos) ** anio_num) * ((1 + crecimiento_ventas) ** anio_num)
                        utilidad_bruta_proy = ingreso_proy - costo_proy
                        gastos_proy = (datos_base['gastos_operativos'] + datos_base['gastos_administrativos'] + datos_base['gastos_ventas']) * ((1 + crecimiento_ventas * 0.5) ** anio_num)
                        utilidad_neta_proy = utilidad_bruta_proy - gastos_proy - (utilidad_bruta_proy * 0.25)

                        flujos_futuros.append(utilidad_neta_proy)

                        proyecciones.append({
                            'anio': anio_num,
                            'ingresos_proyectados': ingreso_proy,
                            'costos_proyectados': costo_proy,
                            'utilidad_neta_proyectada': utilidad_neta_proy
                        })

                    df_proyeccion = pd.DataFrame(proyecciones)

                    # Actualizar o insertar cada año sin borrar primero los datos guardados.
                    for _, row in df_proyeccion.iterrows():
                        row_dict = {
                            'empresa_id': empresa_id,
                            'anio': int(row['anio']),
                            'ingresos_proyectados': float(row['ingresos_proyectados']),
                            'costos_proyectados': float(row['costos_proyectados']),
                            'utilidad_neta_proyectada': float(row['utilidad_neta_proyectada'])
                        }
                        existente_anio = supabase.table('proyeccion_financiera').select('id').eq('empresa_id', empresa_id).eq('anio', int(row['anio'])).limit(1).execute()
                        if existente_anio.data:
                            supabase.table('proyeccion_financiera').update(row_dict).eq('id', existente_anio.data[0]['id']).execute()
                        else:
                            supabase.table('proyeccion_financiera').insert(row_dict).execute()

                    # Calcular Costo-Beneficio
                    vpn = sum([f / ((1 + tasa_descuento) ** (i+1)) for i, f in enumerate(flujos_futuros)])

                    if inversion_total > 0:
                        relacion_cb_dolares = vpn / inversion_total
                    else:
                        relacion_cb_dolares = float('inf') if vpn > 0 else 0

                    flujo_acumulado = 0
                    payback_anios = None
                    for i, flujo in enumerate(flujos_futuros):
                        flujo_acumulado += flujo
                        if flujo_acumulado >= inversion_total:
                            exceso = flujo_acumulado - inversion_total
                            fraccion_anio = 1 - (exceso / flujo) if flujo > 0 else 0
                            payback_anios = i + fraccion_anio
                            break

                    if unidades_proyectadas > 0 and inversion_total > 0:
                        beneficio_por_unidad = vpn / unidades_proyectadas
                        costo_por_unidad = inversion_total / unidades_proyectadas
                        relacion_cb_unidades = beneficio_por_unidad / costo_por_unidad if costo_por_unidad > 0 else 0
                    else:
                        beneficio_por_unidad = 0
                        costo_por_unidad = 0
                        relacion_cb_unidades = 0

                    # Guardar análisis CB
                    analisis_cb = {
                        'empresa_id': empresa_id,
                        'inversion_total': float(inversion_total),
                        'vpn_total': float(vpn),
                        'relacion_costo_beneficio_dolares': float(relacion_cb_dolares),
                        'payback_periodo_anios': float(payback_anios) if payback_anios else None,
                        'unidades_proyectadas': int(unidades_proyectadas),
                        'beneficio_por_unidad': float(beneficio_por_unidad),
                        'costo_por_unidad': float(costo_por_unidad),
                        'relacion_cb_unidades': float(relacion_cb_unidades),
                        'tasa_descuento': float(tasa_descuento)
                    }

                    existente_cb = supabase.table('analisis_costo_beneficio').select('id').eq('empresa_id', empresa_id).limit(1).execute()
                    if existente_cb.data:
                        supabase.table('analisis_costo_beneficio').update(analisis_cb).eq('id', existente_cb.data[0]['id']).execute()
                    else:
                        supabase.table('analisis_costo_beneficio').insert(analisis_cb).execute()
                    if get_datos_tabla('proyeccion_financiera', empresa_id).empty or get_datos_tabla('analisis_costo_beneficio', empresa_id).empty:
                        raise RuntimeError("No se pudieron verificar los resultados financieros en Supabase.")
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
                    'utilidad_neta_proyectada': 'Utilidad Neta Proyectada'
                })

                st.write("**Proyección Financiera:**")
                st.dataframe(df_proy_display, use_container_width=True, hide_index=True)

                fig = go.Figure()
                fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['ingresos_proyectados'], 
                                       mode='lines+markers', name='Ingresos', line=dict(color='green')))
                fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['costos_proyectados'], 
                                       mode='lines+markers', name='Costos', line=dict(color='red')))
                fig.add_trace(go.Scatter(x=df_proy['anio'], y=df_proy['utilidad_neta_proyectada'], 
                                       mode='lines+markers', name='Utilidad Neta', line=dict(color='blue')))
                fig.update_layout(title="Proyección Financiera", xaxis_title="Año", yaxis_title="Monto ($)")
                st.plotly_chart(fig, use_container_width=True)

                st.write("**Indicadores Costo-Beneficio:**")

                col1, col2, col3 = st.columns(3)

                with col1:
                    st.markdown("### 💵 En DÓLARES")
                    st.metric("Relación C-B", f"{float(datos_cb['relacion_costo_beneficio_dolares']):.2f}")
                    st.write(f"**Inversión:** ${float(datos_cb['inversion_total']):,.2f}")
                    st.write(f"**VPN Total:** ${float(datos_cb['vpn_total']):,.2f}")
                    if datos_cb['relacion_costo_beneficio_dolares'] >= 1:
                        st.success(f"✅ Por cada $1 invertido, se recuperan ${float(datos_cb['relacion_costo_beneficio_dolares']):.2f}")
                    else:
                        st.error(f"❌ Por cada $1 invertido, solo se recuperan ${float(datos_cb['relacion_costo_beneficio_dolares']):.2f}")

                with col2:
                    st.markdown("### ⏱️ En TIEMPO")
                    if datos_cb['payback_periodo_anios']:
                        st.metric("Periodo de Recuperación", f"{float(datos_cb['payback_periodo_anios']):.1f} años")
                        if datos_cb['payback_periodo_anios'] <= 2:
                            st.success("✅ Recuperación rápida")
                        elif datos_cb['payback_periodo_anios'] <= 5:
                            st.info("ℹ️ Recuperación moderada")
                        else:
                            st.warning("⚠️ Recuperación lenta")
                    else:
                        st.metric("Periodo de Recuperación", "No recuperable")
                        st.error("❌ Inversión no recuperable")

                with col3:
                    st.markdown("### 📦 En UNIDADES")
                    st.metric("Beneficio/Unidad", f"${float(datos_cb['beneficio_por_unidad']):,.2f}")
                    st.metric("Costo/Unidad", f"${float(datos_cb['costo_por_unidad']):,.2f}")
                    st.metric("Relación C-B", f"{float(datos_cb['relacion_cb_unidades']):.2f}")
                    if datos_cb['relacion_cb_unidades'] >= 1:
                        st.success("✅ Rentable por unidad")
                    else:
                        st.error("❌ No rentable por unidad")

                st.divider()
                st.subheader("📝 Interpretación Ejecutiva")

                interpretaciones = []
                if datos_cb['relacion_costo_beneficio_dolares'] >= 1.5:
                    interpretaciones.append("**Rentabilidad Excelente:** Retorno significativo de la inversión.")
                elif datos_cb['relacion_costo_beneficio_dolares'] >= 1:
                    interpretaciones.append("**Rentabilidad Aceptable:** El proyecto es viable.")
                else:
                    interpretaciones.append("**Alerta:** El proyecto no es viable financieramente.")

                if datos_cb['payback_periodo_anios'] and datos_cb['payback_periodo_anios'] <= 3:
                    interpretaciones.append("**Liquidez:** Recuperación rápida del capital.")

                for interp in interpretaciones:
                    st.write(f"• {interp}")

                puntos_positivos = sum([
                    datos_cb['relacion_costo_beneficio_dolares'] >= 1,
                    datos_cb['payback_periodo_anios'] is not None and datos_cb['payback_periodo_anios'] <= 5,
                    datos_cb['relacion_cb_unidades'] >= 1
                ])

                if puntos_positivos >= 2:
                    st.success("### ✅ RECOMENDACIÓN: APROBAR PROYECTO")
                elif puntos_positivos == 1:
                    st.warning("### ⚠️ RECOMENDACIÓN: EVALUAR CON PRECAUCIÓN")
                else:
                    st.error("### ❌ RECOMENDACIÓN: RECHAZAR PROYECTO")

        else:
            st.warning("Completa el Estado de Pérdidas y Ganancias y genera el Cuadro de Operativización para realizar la proyección.")


    # --- PESTAÑA DASHBOARD: BUSINESS INTELLIGENCE INTEGRADO ---
