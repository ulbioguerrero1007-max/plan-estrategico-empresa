import io
import re
import time
import base64
import unicodedata
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, Color, white, black, grey, navy, red, green
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
from services.ai_service import generar_cuadro_de_mando_ia
from services.supabase_service import get_datos_empresa, get_datos_tabla
from utils.foda_utils import analizar_foda, analizar_foda_peso
from utils.charts import (
    generar_grafico_foda_radar_peso,
    generar_grafico_foda_radar_mejorado,
    generar_grafico_barras_pest_mejorado,
    generar_grafico_proyeccion_mejorado,
)
from utils.text_utils import (
    sanitizar_texto_para_pdf,
    limpiar_para_paragraph,
    crear_parrafo_seguro,
    safe_append_story,
    procesar_imagen_mejorada,
)
from exports.styles import (
    ColorPalette,
    Typography,
    get_enhanced_styles,
    create_header_footer,
    create_professional_table,
    create_table_pdf,
    formatear_contenido_plan,
    parsear_texto_a_story,
    agregar_analisis_estructurado,
)

def generar_pdf_completo_mejorado(empresa_id, version, elaborado, revisado, aprobado):
    """
    Genera el documento PDF completo con formato APA y estructura solicitada:
    1. Resumen Ejecutivo (máx 5 hojas)
    2. Plan Estratégico (máx 30 hojas) con estructura específica
    3. Anexos (ilimitado)
    """
    from io import BytesIO
    from datetime import datetime
    
    empresa = get_datos_empresa(empresa_id)
    if not empresa:
        st.error("No se pueden generar el PDF, no se encontraron datos de la empresa.")
        return None
    
    # Obtener todos los datos necesarios
    df_pest = get_datos_tabla('matrices', empresa_id, tipo_matriz_filter='PEST')
    df_foda = get_datos_tabla('foda_cruzado', empresa_id)
    df_estrategias = get_datos_tabla('estrategias_generadas', empresa_id)
    df_oper = get_datos_tabla('operativizacion', empresa_id)
    df_pg = get_datos_tabla('perdida_ganancia', empresa_id)
    df_proy = get_datos_tabla('proyeccion_financiera', empresa_id)
    df_cb = get_datos_tabla('analisis_costo_beneficio', empresa_id)
    df_made = get_datos_tabla('matriz_marketing', empresa_id, tipo_matriz_filter='MADE')
    df_madi = get_datos_tabla('matriz_marketing', empresa_id, tipo_matriz_filter='MADI')
    
    # Calcular análisis FODA
    analisis_foda_df, resumen_foda, estrategia_principal, puntajes_foda = analizar_foda(df_foda)
    pest_total = df_pest['valor_ponderado'].sum() if not df_pest.empty else 0
    total_costo = pd.to_numeric(df_oper['costo'], errors='coerce').fillna(0).sum() if not df_oper.empty else 0
    
    # Fecha actual
    fecha_actual = datetime.now().strftime('%d/%m/%Y')
    
    # Preparar buffer y documento
    pdf_buffer = BytesIO()
    
    # Configuración de márgenes APA (1 pulgada = 2.54 cm en todos los lados)
    doc = SimpleDocTemplate(
        pdf_buffer, 
        pagesize=A4,
        leftMargin=1*inch,
        rightMargin=1*inch,
        topMargin=1.5*inch,  # Espacio para encabezado
        bottomMargin=1.2*inch,  # Espacio para pie de página
    )

    # Crear Frame para limitar el área de contenido (evita solapamiento con header/footer)
    from reportlab.platypus import Frame
    content_frame = Frame(
        doc.leftMargin,  # x
        doc.bottomMargin,  # y
        doc.width,  # width
        A4[1] - doc.topMargin - doc.bottomMargin,  # height (página - márgenes)
        id='content_frame',
        showBoundary=0  # 0 = no mostrar borde, 1 = debug
    )
    
    styles = get_enhanced_styles()
    story = []
    
    # Preparar logo
    logo_bytes_data = empresa.get('logo')
    logo_bytes = None
    if logo_bytes_data:
        try:
            # Intentar diferentes formatos de decodificación
            image_bytes = None
            
            if isinstance(logo_bytes_data, bytes):
                image_bytes = logo_bytes_data
            elif isinstance(logo_bytes_data, str):
                # Limpiar el string de prefijos comunes
                hex_clean = logo_bytes_data.replace('\\x', '').replace('0x', '').replace("'", "").strip()
                try:
                    image_bytes = bytes.fromhex(hex_clean)
                except ValueError:
                    # Si no es hex válido, intentar como base64
                    try:
                        import base64
                        image_bytes = base64.b64decode(logo_bytes_data)
                    except:
                        pass
            
            # Verificar que sea una imagen válida antes de usarla
            if image_bytes:
                from PIL import Image as PILImage
                from io import BytesIO
                
                try:
                    # Intentar abrir con PIL para validar
                    test_img = PILImage.open(BytesIO(image_bytes))
                    test_img.verify()  # Verificar que no esté corrupta
                    logo_bytes = BytesIO(image_bytes)
                except Exception as e:
                    print(f"Logo no es una imagen válida: {e}")
                    logo_bytes = None
                    
        except Exception as e:
            print(f"Error al procesar logo: {e}")
            logo_bytes = None

    # Preparar organigrama
    organigrama_bytes = None
    org_bytes_data = empresa.get('organigrama')
    if org_bytes_data:
        try:
            image_bytes = None
            
            if isinstance(org_bytes_data, bytes):
                image_bytes = org_bytes_data
            elif isinstance(org_bytes_data, str):
                hex_clean = org_bytes_data.replace('\\x', '').replace('0x', '').replace("'", "").strip()
                try:
                    image_bytes = bytes.fromhex(hex_clean)
                except ValueError:
                    try:
                        import base64
                        image_bytes = base64.b64decode(org_bytes_data)
                    except:
                        pass
            
            if image_bytes:
                from PIL import Image as PILImage
                from io import BytesIO
                
                try:
                    test_img = PILImage.open(BytesIO(image_bytes))
                    test_img.verify()
                    organigrama_bytes = BytesIO(image_bytes)
                except Exception as e:
                    print(f"Organigrama no es una imagen válida: {e}")
                    organigrama_bytes = None
                    
        except Exception as e:
            print(f"Error al procesar organigrama: {e}")
            organigrama_bytes = None

    # Función para encabezado/pie en cada página
    def header_footer(canvas, doc):
        create_header_footer(
            canvas, doc, logo_bytes, 
            empresa.get('nombre', 'Empresa'), 
            version, elaborado, revisado, aprobado, fecha_actual
        )
    
    # ============================================
    # PARTE 1: RESUMEN EJECUTIVO (máx 5 hojas)
    # ============================================
    
    story.append(Paragraph("RESUMEN EJECUTIVO", styles['Heading1Enhanced']))
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph(
        f"El presente documento constituye el Plan Estratégico de <b>{empresa.get('nombre', 'la empresa')}</b>, "
        f"elaborado con fecha {fecha_actual}. Este resumen ejecutivo presenta los hallazgos más relevantes "
        f"del diagnóstico estratégico y las recomendaciones prioritarias para la alta dirección.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # Datos clave del diagnóstico
    story.append(Paragraph("Diagnóstico Estratégico Clave", styles['Heading2Enhanced']))
    
    if estrategia_principal:
        story.append(Paragraph(
            f"<b>Estrategia Principal Recomendada:</b> {estrategia_principal}. "
            f"Esta postura estratégica se determina a partir del análisis FODA cruzado y representa "
            f"la orientación prioritaria para el período de planificación.",
            styles['BodyTextEnhanced']
        ))
    
    # Gráfico FODA radar (compacto)
    if puntajes_foda is not None and not puntajes_foda.empty:
        story.append(Spacer(1, 0.1*inch))
        grafico_foda = generar_grafico_foda_radar_mejorado(puntajes_foda)
        if grafico_foda:
            story.append(Image(grafico_foda, width=3.5*inch, height=3.5*inch))
            story.append(Paragraph(
                "<i>Figura 1. Posicionamiento estratégico según análisis FODA cruzado.</i>",
                ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
            ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Análisis PEST resumido
    if not df_pest.empty:
        story.append(Paragraph("Factores Críticos del Entorno", styles['Heading2Enhanced']))
        
        pest_criticos = df_pest.assign(_impacto_abs=pd.to_numeric(df_pest['valor_ponderado'], errors='coerce').abs()).nlargest(3, '_impacto_abs')
        factores_texto = []
        for _, row in pest_criticos.iterrows():
            factores_texto.append(f"<b>{row['categoria']}</b>: {row['factor']}")
        
        for ft in factores_texto:
            story.append(Paragraph(f"• {ft}", styles['APA_List']))
        
        # Gráfico PEST compacto
        grafico_pest = generar_grafico_barras_pest_mejorado(df_pest)
        if grafico_pest:
            story.append(Spacer(1, 0.1*inch))
            story.append(Image(grafico_pest, width=4*inch, height=2.5*inch))
            story.append(Paragraph(
                "<i>Figura 2. Distribución de factores PEST por impacto.</i>",
                ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
            ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Estrategias priorizadas
    if not df_estrategias.empty:
        story.append(Paragraph("Estrategias Prioritarias", styles['Heading2Enhanced']))
        
        estrategias_alta = df_estrategias[df_estrategias['importancia'].isin(['Alta', 'Media Alta'])].head(5)
        
        for idx, row in estrategias_alta.iterrows():
            story.append(Paragraph(
                f"<b>{row['cuadrante']} - {row['plan_asignado']}</b>: {row['estrategia']}",
                styles['APA_List']
            ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Indicadores financieros clave
    if not df_cb.empty:
        story.append(Paragraph("Viabilidad Financiera", styles['Heading2Enhanced']))
        
        datos_cb = df_cb.iloc[0]
        
        # Tabla resumen financiero
        datos_fin = [
            ['Indicador', 'Valor', 'Interpretación'],
            ['Relación Costo-Beneficio', f"{float(datos_cb['relacion_costo_beneficio_dolares']):.2f}", 
             'Rentable' if datos_cb['relacion_costo_beneficio_dolares'] >= 1 else 'No rentable'],
            ['Periodo de Recuperación', 
             f"{float(datos_cb['payback_periodo_anios']):.1f} años" if datos_cb['payback_periodo_anios'] else 'N/A',
             'Aceptable' if datos_cb['payback_periodo_anios'] and datos_cb['payback_periodo_anios'] <= 5 else 'Revisar'],
            ['Inversión Total', f"${float(datos_cb['inversion_total']):,.2f}", 'Requerimiento de capital'],
        ]
        
        tabla_fin = create_professional_table(datos_fin, col_widths=[2*inch, 1.5*inch, 2*inch])
        story.append(tabla_fin)
        story.append(Paragraph(
            "<b>Nota de conciliación:</b> la inversión total presentada en este análisis financiero "
            "pertenece al cálculo de costo-beneficio. El presupuesto de Operativización se muestra por separado: "
            "un valor de $0.00 significa que todavía no se han asignado costos a las actividades; "
            "no significa que su ejecución sea gratuita.",
            styles['BodyTextNoIndent']
        ))
        
        # Gráfico de proyección
        if not df_proy.empty:
            story.append(Spacer(1, 0.1*inch))
            grafico_proy = generar_grafico_proyeccion_mejorado(df_proy)
            if grafico_proy:
                story.append(Image(grafico_proy, width=5*inch, height=3*inch))
                story.append(Paragraph(
                    "<i>Figura 3. Proyección financiera del plan estratégico.</i>",
                    ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
                ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Recomendación final
    story.append(Paragraph("Recomendación Ejecutiva", styles['Heading2Enhanced']))
    
    if not df_cb.empty:
        puntos_positivos = sum([
            datos_cb['relacion_costo_beneficio_dolares'] >= 1,
            datos_cb['payback_periodo_anios'] is not None and datos_cb['payback_periodo_anios'] <= 5,
            datos_cb['relacion_cb_unidades'] >= 1
        ])
        
        if puntos_positivos >= 2:
            recomendacion = (
                "<b>APROBAR EL PROYECTO.</b> El análisis integral indica que el Plan Estratégico es "
                "viable financieramente y alineado con la posición competitiva de la empresa. "
                "Se recomienda iniciar la implementación priorizando las estrategias de alta importancia."
            )
        elif puntos_positivos == 1:
            recomendacion = (
                "<b>EVALUAR CON PRECAUCIÓN.</b> El proyecto presenta riesgos moderados. "
                "Se sugiere revisar los supuestos críticos y desarrollar planes de contingencia "
                "antes de aprobar la inversión total."
            )
        else:
            recomendacion = (
                "<b>RECHAZAR O REPLANTEAR.</b> El análisis revela riesgos significativos. "
                "Se recomienda revisar la estrategia, reducir el alcance inicial o buscar "
                "alternativas de menor inversión."
            )
        
        story.append(Paragraph(recomendacion, styles['BodyTextEnhanced']))

    story.append(Paragraph("Ficha de ejecución del plan", styles['Heading2Enhanced']))
    datos_ejecucion = [
        ['Dimensión', 'Resultado'],
        ['Estrategias formuladas', str(len(df_estrategias))],
        ['Actividades operativizadas', str(len(df_oper))],
        ['Presupuesto operativo asignado', f"${total_costo:,.2f}"],
        ['Postura estratégica', estrategia_principal or 'No determinada'],
    ]
    story.append(create_professional_table(datos_ejecucion, col_widths=[2.2*inch, 3.8*inch]))
    story.append(Paragraph(
        "Esta ficha conecta la decisión estratégica con su despliegue operativo y los recursos registrados. "
        "Los valores corresponden a la información disponible en el sistema al momento de generar el documento.",
        styles['BodyTextNoIndent']
    ))

    # Hoja de decisiones: convierte hallazgos en tareas verificables sin inventar datos.
    story.append(Paragraph("Agenda de decisiones y ejecución prioritaria", styles['Heading2Enhanced']))
    story.append(Paragraph(
        "La siguiente lectura vincula las estrategias registradas con su despliegue operativo. "
        "Los campos no registrados se identifican como pendientes y no se completan mediante supuestos.",
        styles['BodyTextEnhanced']
    ))

    import html as _html
    columnas_oper = set(df_oper.columns) if not df_oper.empty else set()
    col_costo = 'costo' if 'costo' in columnas_oper else None
    col_responsable = 'responsable' if 'responsable' in columnas_oper else None
    col_plazo = 'plazo' if 'plazo' in columnas_oper else None
    col_plan = 'plan_asignado' if 'plan_asignado' in columnas_oper else None
    col_estrategia = 'estrategia_nombre' if 'estrategia_nombre' in columnas_oper else ('estrategia' if 'estrategia' in columnas_oper else None)

    actividades_sin_responsable = 0
    actividades_sin_plazo = 0
    if not df_oper.empty:
        if col_responsable:
            actividades_sin_responsable = int(df_oper[col_responsable].fillna('').astype(str).str.strip().isin(['', 'Sin asignar', 'None', 'nan']).sum())
        if col_plazo:
            actividades_sin_plazo = int(df_oper[col_plazo].fillna('').astype(str).str.strip().isin(['', 'Pendiente', 'None', 'nan']).sum())

    datos_agenda = [
        ['Control de ejecución', 'Situación registrada'],
        ['Actividades sin responsable', str(actividades_sin_responsable)],
        ['Actividades sin plazo definido', str(actividades_sin_plazo)],
        ['Actividades sin costo asignado', str(int((pd.to_numeric(df_oper[col_costo], errors='coerce').fillna(0) <= 0).sum())) if col_costo and not df_oper.empty else 'No disponible'],
        ['Presupuesto operativo asignado', f"${total_costo:,.2f}"],
    ]
    story.append(create_professional_table(datos_agenda, col_widths=[3.1*inch, 2.9*inch]))
    story.append(Spacer(1, 0.12*inch))

    if not df_estrategias.empty:
        story.append(Paragraph("Prioridades estratégicas y trazabilidad operativa", styles['Heading3Enhanced']))
        prioridades = df_estrategias.copy()
        if 'importancia' in prioridades.columns:
            orden_importancia = {'Alta': 0, 'Media Alta': 1, 'Media': 2, 'Baja': 3}
            prioridades['_orden'] = prioridades['importancia'].map(orden_importancia).fillna(4)
            prioridades = prioridades.sort_values('_orden')
        prioridades = prioridades.head(8)
        for numero, (_, estrategia_row) in enumerate(prioridades.iterrows(), start=1):
            nombre_estrategia = str(estrategia_row.get('estrategia', 'Estrategia sin descripción'))
            plan = str(estrategia_row.get('plan_asignado', 'Plan no asignado'))
            importancia = str(estrategia_row.get('importancia', 'No definida'))
            story.append(Paragraph(
                f"<b>{numero}. {_html.escape(nombre_estrategia)}</b>",
                styles['BodyTextNoIndent']
            ))
            story.append(Paragraph(
                f"Cuadrante: {_html.escape(str(estrategia_row.get('cuadrante', 'No indicado')))} · "
                f"Prioridad: {_html.escape(importancia)} · Plan: {_html.escape(plan)}",
                styles['BodyTextEnhanced']
            ))
            if col_estrategia and not df_oper.empty:
                coincidencias = df_oper[df_oper[col_estrategia].fillna('').astype(str).str.strip().str.casefold() == nombre_estrategia.strip().casefold()]
            else:
                coincidencias = pd.DataFrame()
            if not coincidencias.empty:
                costo_relacionado = pd.to_numeric(coincidencias[col_costo], errors='coerce').fillna(0).sum() if col_costo else 0
                responsables = sorted({str(x).strip() for x in coincidencias[col_responsable].dropna() if str(x).strip() and str(x).strip().casefold() != 'sin asignar'}) if col_responsable else []
                story.append(Paragraph(
                    f"Despliegue registrado: {len(coincidencias)} actividad(es) · "
                    f"Presupuesto: {_html.escape(f'${costo_relacionado:,.2f}' if costo_relacionado > 0 else 'Pendiente de asignación')} · "
                    f"Responsables registrados: {_html.escape(', '.join(responsables) if responsables else 'Pendientes de asignación')}.",
                    styles['BodyTextEnhanced']
                ))
            else:
                story.append(Paragraph(
                    "Trazabilidad operativa: no se encontró una actividad vinculada con el nombre de esta estrategia. "
                    "Se recomienda validar la vinculación en Operativización.",
                    styles['BodyTextEnhanced']
                ))
    else:
        story.append(Paragraph("Aún no existen estrategias registradas para construir la trazabilidad.", styles['BodyTextEnhanced']))

    story.append(Paragraph("Criterios de seguimiento para la dirección", styles['Heading3Enhanced']))
    criterios = [
        "Cerrar primero las actividades que todavía no tienen responsable o plazo definido.",
        "Revisar que el costo de cada actividad esté sustentado y sea consistente con el presupuesto aprobado.",
        "Verificar que cada estrategia prioritaria tenga actividades vinculadas y al menos un indicador de seguimiento.",
        "Actualizar periódicamente los avances con evidencia antes de cambiar el estado de una estrategia."
    ]
    for criterio in criterios:
        story.append(Paragraph(f"• {_html.escape(criterio)}", styles['APA_List']))

    story.append(PageBreak())
    
    # ============================================
    # PARTE 2: PLAN ESTRATÉGICO (máx 30 hojas)
    # ============================================
    
    # PORTADA INTERNA DEL PLAN
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("PLAN ESTRATÉGICO", styles['APA_Title']))
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(empresa.get('nombre', 'EMPRESA').upper(), styles['APA_Title']))
    story.append(Spacer(1, 0.5*inch))
    
    if logo_bytes:
        story.append(Image(logo_bytes, width=2*inch, height=2*inch))
        story.append(Spacer(1, 0.5*inch))
    
    story.append(Paragraph(f"<b>Versión:</b> {version}", styles['BodyTextNoIndent']))
    story.append(Paragraph(f"<b>Fecha:</b> {fecha_actual}", styles['BodyTextNoIndent']))
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph(f"<b>Elaborado por:</b> {elaborado}", styles['BodyTextNoIndent']))
    story.append(Paragraph(f"<b>Revisado por:</b> {revisado}", styles['BodyTextNoIndent']))
    story.append(Paragraph(f"<b>Aprobado por:</b> {aprobado}", styles['BodyTextNoIndent']))
    
    story.append(PageBreak())
    
    # 1. INTRODUCCIÓN Y FUNDAMENTOS (Datos Generales + Cultura Organizacional)
    story.append(Paragraph("1. INTRODUCCIÓN Y FUNDAMENTOS", styles['Heading1Enhanced']))
    
    # 1.1 Datos Generales
    story.append(Paragraph("1.1 Datos Generales de la Empresa", styles['Heading2Enhanced']))
    
    datos_gen = [
        ['Campo', 'Información'],
        ['Nombre de la Empresa', empresa.get('nombre', 'N/A')],
        ['Giro del Negocio', empresa.get('giro', 'N/A')],
        ['Fecha del Plan', fecha_actual],
        ['Versión del Documento', version],
    ]
    
    tabla_datos_gen = create_table_pdf(datos_gen, col_widths=[2*inch, 4*inch])
    story.append(tabla_datos_gen)
    story.append(Spacer(1, 0.2*inch))
    
    # Logo de la empresa
    if logo_bytes:
        story.append(Paragraph("Logo de la Empresa", styles['Heading3Enhanced']))
        story.append(Image(logo_bytes, width=2*inch, height=2*inch))
        story.append(Spacer(1, 0.2*inch))
    
    # 1.2 Cultura Organizacional (Misión, Visión, Valores)
    story.append(Paragraph("1.2 Elementos Orientadores de la Cultura Organizacional", styles['Heading2Enhanced']))
    
    if empresa.get('mision'):
        story.append(Paragraph("Misión", styles['Heading3Enhanced']))
        story.append(Paragraph(empresa['mision'], styles['BodyTextEnhanced']))
        story.append(Spacer(1, 0.1*inch))
    
    if empresa.get('vision'):
        story.append(Paragraph("Visión", styles['Heading3Enhanced']))
        story.append(Paragraph(empresa['vision'], styles['BodyTextEnhanced']))
        story.append(Spacer(1, 0.1*inch))
    
    if empresa.get('valores'):
        story.append(Paragraph("Valores y Principios", styles['Heading3Enhanced']))
        valores = empresa['valores']
        if len(valores) > 200:
            lineas_valores = [v.strip() for v in valores.replace('\n', ',').split(',') if v.strip()]
            for val in lineas_valores[:5]:
                story.append(Paragraph(f"• {val}", styles['APA_List']))
        else:
            story.append(Paragraph(valores, styles['BodyTextEnhanced']))
    
    if empresa.get('objetivo_plan'):
        story.append(Paragraph("Objetivo del Plan Estratégico", styles['Heading3Enhanced']))
        story.append(Paragraph(empresa['objetivo_plan'], styles['BodyTextEnhanced']))
    
    # Organigrama
    if organigrama_bytes:
        try:
            story.append(Paragraph("1.3 Organigrama de la Empresa", styles['Heading2Enhanced']))
            story.append(Image(organigrama_bytes, width=6*inch, height=4*inch))
            story.append(Paragraph(
                "<i>Figura 1.1. Estructura organizacional de la empresa.</i>",
                ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
            ))
        except Exception as e:
            story.append(Paragraph("1.3 Organigrama de la Empresa", styles['Heading2Enhanced']))
            story.append(Paragraph(
                "[El organigrama no pudo ser cargado - formato de imagen no válido]",
                ParagraphStyle(name='Error', parent=styles['BodyTextEnhanced'], textColor='red', alignment=TA_CENTER)
            ))
    
    story.append(PageBreak())
    
    # =========================================================================
    # SECCION 2: ANALISIS SITUACIONAL (VERSION CORREGIDA)
    # =========================================================================
    
    story.append(Paragraph("2. ANALISIS SITUACIONAL", styles['Heading1Enhanced']))
    story.append(Paragraph(
        "El analisis situacional examina tanto los factores internos como externos que afectan "
        "a la organizacion, permitiendo identificar fortalezas, debilidades, oportunidades y amenazas.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # 2.1 Diagnostico Interno
    story.append(Paragraph("2.1 Diagnostico Interno", styles['Heading2Enhanced']))
    
    # Analisis MADE (Marketing Interno)
    if not df_made.empty:
        story.append(Paragraph("2.1.1 Analisis de Marketing Interno (MADE)", styles['Heading3Enhanced']))
        story.append(Paragraph(
            "La matriz MADE evalua las variables internas de marketing: Producto, Precio, Plaza y Promocion.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        # Tabla resumen MADE
        datos_made_resumen = [['Variable', 'Factor', 'Rating', 'Ponderacion']]
        for _, row in df_made.head(10).iterrows():
            datos_made_resumen.append([
                str(row.get('variable', '')),
                str(row.get('factor', '')),
                str(row.get('rating', '')),
                f"{row.get('weight_percent', '')}%"
            ])
        
        tabla_made = create_professional_table(datos_made_resumen, col_widths=[1.2*inch, 2.5*inch, 0.8*inch, 1*inch])
        story.append(tabla_made)
        story.append(Spacer(1, 0.15*inch))
        
        # Analisis de IA con formato estructurado
        analisis_made = empresa.get('analisis_made', '')
        story.append(Paragraph(
            "La interpretación ampliada de esta matriz se presenta en el Anexo E.",
            styles['BodyTextNoIndent']
        ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # 2.2 Diagnostico Externo
    story.append(Paragraph("2.2 Diagnostico Externo", styles['Heading2Enhanced']))
    
    # Analisis MADI (Marketing Externo)
    if not df_madi.empty:
        story.append(Paragraph("2.2.1 Analisis de Marketing Externo (MADI)", styles['Heading3Enhanced']))
        story.append(Paragraph(
            "La matriz MADI evalua las variables externas de marketing que impactan en la posicion competitiva.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        datos_madi_resumen = [['Variable', 'Factor', 'Rating', 'Ponderacion']]
        for _, row in df_madi.head(10).iterrows():
            datos_madi_resumen.append([
                str(row.get('variable', '')),
                str(row.get('factor', '')),
                str(row.get('rating', '')),
                f"{row.get('weight_percent', '')}%"
            ])
        
        tabla_madi = create_professional_table(datos_madi_resumen, col_widths=[1.2*inch, 2.5*inch, 0.8*inch, 1*inch])
        story.append(tabla_madi)
        story.append(Spacer(1, 0.15*inch))
        
        # Analisis de IA con formato estructurado
        analisis_madi = empresa.get('analisis_madi', '')
        story.append(Paragraph(
            "La interpretación ampliada de esta matriz se presenta en el Anexo E.",
            styles['BodyTextNoIndent']
        ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Analisis PEST
    if not df_pest.empty:
        story.append(Paragraph("2.2.2 Analisis del Entorno PEST", styles['Heading3Enhanced']))
        story.append(Paragraph(
            "El analisis PEST examina los factores Politicos, Economicos, Sociales y Tecnologicos.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        datos_pest_resumen = [['Categoria', 'Factor', 'Tipo FODA', 'Puntaje', 'Ponderado']]
        for _, row in df_pest.head(15).iterrows():
            datos_pest_resumen.append([
                str(row.get('categoria', '')),
                str(row.get('factor', '')),
                str(row.get('tipo_foda', '')),
                str(row.get('puntaje', '')),
                f"{row.get('valor_ponderado', 0):.2f}"
            ])
        
        tabla_pest = create_professional_table(datos_pest_resumen, col_widths=[1*inch, 2.5*inch, 1*inch, 0.8*inch, 1*inch])
        story.append(tabla_pest)
        story.append(Spacer(1, 0.15*inch))
        
        # Grafico PEST
        grafico_pest = generar_grafico_barras_pest_mejorado(df_pest)
        if grafico_pest:
            story.append(Image(grafico_pest, width=5*inch, height=3*inch))
            story.append(Paragraph(
                "<i>Figura 2.1. Analisis PEST - Distribucion por categoria.</i>",
                ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
            ))
            story.append(Spacer(1, 0.1*inch))
        
        # Analisis de IA con formato estructurado
        analisis_pest = empresa.get('analisis_pest', '')
        story.append(Paragraph(
            "La interpretación ampliada de esta matriz se presenta en el Anexo E.",
            styles['BodyTextNoIndent']
        ))
    
    story.append(Spacer(1, 0.2*inch))
    
    # Matriz FODA Cruzado
    if not df_foda.empty:
        story.append(Paragraph("2.3 Matriz FODA Cruzado", styles['Heading2Enhanced']))
        story.append(Paragraph(
            "El analisis FODA cruzado identifica estrategias a partir de la combinacion de "
            "fortalezas, debilidades, oportunidades y amenazas.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.1*inch))
        
        datos_foda_resumen = [['Cuadrante', 'Factor Fila', 'Factor Columna', 'Impacto']]
        for _, row in df_foda.head(20).iterrows():
            datos_foda_resumen.append([
                limpiar_para_paragraph(str(row.get('cuadrante', ''))),
                str(row.get('factor_fila', '')),
                str(row.get('factor_columna', '')),
                str(row.get('impacto', ''))
            ])
        
        tabla_foda = create_professional_table(datos_foda_resumen, col_widths=[1*inch, 2.5*inch, 2.5*inch, 0.8*inch])
        story.append(tabla_foda)
        story.append(Spacer(1, 0.15*inch))
        
        # Grafico FODA
        if puntajes_foda is not None and not puntajes_foda.empty:
            grafico_foda = generar_grafico_foda_radar_mejorado(puntajes_foda)
            if grafico_foda:
                story.append(Image(grafico_foda, width=4*inch, height=4*inch))
                story.append(Paragraph(
                    "<i>Figura 2.2. Posicionamiento estrategico segun FODA cruzado.</i>",
                    ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
                ))
                story.append(Spacer(1, 0.1*inch))
        
        # Postura estrategica
        if analisis_foda_df is not None:
            story.append(Paragraph("Postura Estrategica Recomendada", styles['Heading3Enhanced']))
            story.append(Paragraph(
                f"Basado en el analisis cruzado, la estrategia principal recomendada es "
                f"<b>{estrategia_principal}</b>. La distribucion de puntajes por estrategia es:",
                styles['BodyTextEnhanced']
            ))
            story.append(Spacer(1, 0.1*inch))
            
            datos_postura = [['Estrategia', 'Puntaje Total']]
            for _, row in analisis_foda_df.iterrows():
                datos_postura.append([
                    limpiar_para_paragraph(str(row['Estrategia'])),
                    str(row['Puntaje Total'])
                ])
            
            tabla_postura = create_professional_table(datos_postura, col_widths=[3*inch, 2*inch])
            story.append(tabla_postura)
            story.append(Spacer(1, 0.15*inch))
        
        # Analisis de IA con formato estructurado
        analisis_foda_texto = empresa.get('analisis_foda', '')
        story.append(Paragraph(
            "La interpretación ampliada de esta matriz se presenta en el Anexo E.",
            styles['BodyTextNoIndent']
        ))
    
    story.append(PageBreak())
    
    
    # 3. ESTRATEGIAS
    story.append(Paragraph("3. ESTRATEGIAS", styles['Heading1Enhanced']))
    story.append(Paragraph(
        "Las estrategias representan las acciones específicas diseñadas para alcanzar los objetivos "
        "organizacionales, derivadas del análisis situacional.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    if not df_estrategias.empty:
        story.append(Paragraph(
            f"Se han formulado {len(df_estrategias)} estrategias distribuidas en los cuatro cuadrantes "
            f"del análisis FODA cruzado. La estrategia principal recomendada es <b>{estrategia_principal}</b>.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("3.1 Resumen de Estrategias por Cuadrante", styles['Heading2Enhanced']))
        
        resumen_est = df_estrategias.groupby('cuadrante').agg({
            'estrategia': 'count',
            'plan_asignado': lambda x: ', '.join(x.unique())
        }).reset_index()
        resumen_est.columns = ['Cuadrante', 'N° Estrategias', 'Planes Asignados']
        
        datos_est_tabla = [['Cuadrante', 'N° Estrategias', 'Planes Asignados']]
        for _, row in resumen_est.iterrows():
            datos_est_tabla.append([row['Cuadrante'], str(row['N° Estrategias']), row['Planes Asignados']])
        
        tabla_est = create_table_pdf(datos_est_tabla, col_widths=[1.5*inch, 1.5*inch, 3*inch])
        story.append(tabla_est)
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("3.2 Estrategias Detalladas", styles['Heading2Enhanced']))
        
        for idx, row in df_estrategias.iterrows():
            story.append(Paragraph(f"Estrategia {idx + 1}: [{row['cuadrante']}] {row['estrategia']}", styles['Heading3Enhanced']))
            story.append(Paragraph(f"<b>Plan asignado:</b> {row['plan_asignado']}", styles['BodyTextNoIndent']))
            story.append(Paragraph(f"<b>Importancia:</b> {row['importancia']}", styles['BodyTextNoIndent']))
            story.append(Paragraph(f"<b>Actividades clave:</b> {row['actividades']}", styles['BodyTextEnhanced']))
            story.append(Spacer(1, 0.15*inch))
    else:
        story.append(Paragraph("No se han generado estrategias en el sistema.", styles['BodyTextEnhanced']))
    
    story.append(PageBreak())
    
    # ============================================
    # 4. PLAN DE ACCIÓN - PLANES FUNCIONALES
    # ============================================
    
    story.append(Paragraph("4. PLAN DE ACCIÓN", styles['Heading1Enhanced']))
    story.append(Paragraph(
        "El plan de acción detalla las actividades específicas, responsables, tiempos y recursos "
        "necesarios para implementar las estrategias formuladas.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    
    # 4.2 Planes Funcionales Detallados (si existe análisis guardado)
    # Planes Maestros con formato estructurado
    planes_maestros = empresa.get('analisis_operativo', '')
    if planes_maestros and str(planes_maestros).strip():
        story.append(Paragraph("4.1 Planes Funcionales Detallados", styles['Heading2Enhanced']))
        story.append(Spacer(1, 0.1*inch))
        
        # Los planes maestros son muy largos, dividir en secciones si es posible
        try:
            # Intentar dividir por los 7 planes si estan marcados
            secciones_planes = re.split(r'\n(?=\d+\.\s+PLAN\s+)', str(planes_maestros))
            
            if len(secciones_planes) > 1:
                # Hay secciones claramente divididas
                for seccion in secciones_planes:
                    if seccion.strip():
                        elementos_plan = parsear_texto_a_story(seccion, styles)
                        for elem in elementos_plan:
                            story.append(elem)
                        story.append(Spacer(1, 0.1*inch))
            else:
                # No hay division clara, parsear todo junto
                elementos_planes = parsear_texto_a_story(planes_maestros, styles)
                for elem in elementos_planes:
                    story.append(elem)
                    
        except Exception as e:
            # Fallback: texto plano
            print(f"Error parseando planes maestros: {e}")
            texto_planes = limpiar_para_paragraph(planes_maestros)
            # Dividir en chunks si es muy largo
            chunks = [texto_planes[i:i+500] for i in range(0, len(texto_planes), 500)]
            for chunk in chunks:
                story.append(Paragraph(chunk, styles['BodyTextEnhanced']))
                story.append(Spacer(1, 0.05*inch))
        story.append(PageBreak())
    
    # 4.3 Operativización (Cuadro de Operativización)
    story.append(Paragraph("4.2 Operativización y Presupuesto", styles['Heading2Enhanced']))
    
    if not df_oper.empty:
        story.append(Paragraph(
            f"La operativización detalla {len(df_oper)} actividades derivadas de las estrategias formuladas, "
            f"con una inversión total estimada de <b>${total_costo:,.2f}</b>.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("4.2.1 Resumen de Inversión por Plan", styles['Heading3Enhanced']))
        
        presupuesto_plan = df_oper.groupby('plan_asignado').agg({
            'costo': 'sum',
            'descripcion_actividad': 'count'
        }).reset_index()
        presupuesto_plan.columns = ['Plan', 'Costo Total', 'N° Actividades']
        
        datos_pres = [['Plan Estratégico', 'Costo Total', 'N° Actividades']]
        for _, row in presupuesto_plan.iterrows():
            datos_pres.append([
                row['Plan'],
                f"${row['Costo Total']:,.2f}",
                str(int(row['N° Actividades']))
            ])
        
        tabla_pres = create_table_pdf(datos_pres, col_widths=[3*inch, 1.5*inch, 1.5*inch])
        story.append(tabla_pres)
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("4.2.2 Cuadro de Operativización Detallado", styles['Heading3Enhanced']))
        
        datos_oper = [['Estrategia', 'Actividad', 'Plazo', 'Responsable', 'Costo']]
        for _, row in df_oper.head(30).iterrows():  # Mostrar primeras 30 para no sobrecargar
            datos_oper.append([
                str(row['estrategia_nombre']),
                str(row['descripcion_actividad']),
                row['plazo'] or 'Pendiente',
                row['responsable'] or 'Sin asignar',
                f"${row['costo']:,.2f}"
            ])
        
        tabla_oper = create_table_pdf(datos_oper, col_widths=[1.8*inch, 2.2*inch, 1*inch, 1.2*inch, 1*inch])
        story.append(tabla_oper)
        story.append(Spacer(1, 0.1*inch))
        
        if len(df_oper) > 30:
            story.append(Paragraph(
                f"<i>Nota: Se muestran 30 de {len(df_oper)} actividades. El detalle completo está en los anexos.</i>",
                styles['BodyTextEnhanced']
            ))
        
        # Actividades de mayor inversión
        story.append(Paragraph("4.2.3 Actividades de Mayor Inversión", styles['Heading3Enhanced']))
        
        actividades_criticas = df_oper.nlargest(5, 'costo')
        for idx, row in actividades_criticas.iterrows():
            story.append(Paragraph(
                f"${row['costo']:,.2f} - {row['descripcion_actividad']} "
                f"({row['responsable'] or 'Sin asignar'})",
                styles['APA_List']
            ))
    else:
        story.append(Paragraph("No se ha completado la operativización de estrategias.", styles['BodyTextEnhanced']))
    
    story.append(PageBreak())
    
    # 5. EVALUACIÓN Y CONTROL (CMI + Semaforización)
    story.append(Paragraph("5. EVALUACIÓN Y CONTROL", styles['Heading1Enhanced']))
    story.append(Paragraph(
        "La evaluación y control permiten monitorear el desempeño de las estrategias mediante "
        "indicadores clave de desempeño (KPIs) y sistemas de alerta temprana.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # 5.1 Cuadro de Mando Integral (CMI)
    story.append(Paragraph("5.1 Cuadro de Mando Integral (CMI)", styles['Heading2Enhanced']))
    
    if not df_estrategias.empty:
        story.append(Paragraph(
            "El Cuadro de Mando Integral traduce las estrategias en indicadores medibles "
            "desde cuatro perspectivas: Financiera, Cliente, Procesos Internos, y Aprendizaje y Crecimiento.",
            styles['BodyTextEnhanced']
        ))
        story.append(Spacer(1, 0.2*inch))
        
        # Intentar obtener CMI guardado
        cmi_guardado = empresa.get('analisis_cmi', '')
        df_cmi = pd.DataFrame()
        
        if cmi_guardado and '|' in str(cmi_guardado):
            try:
                df_cmi = pd.read_csv(io.StringIO(cmi_guardado), sep="|")
            except:
                pass
        
        if df_cmi.empty:
            try:
                df_cmi = generar_cuadro_de_mando_ia(df_estrategias)
            except:
                pass
        
        if not df_cmi.empty:
            story.append(Paragraph("5.1.1 Indicadores Clave por Perspectiva", styles['Heading3Enhanced']))
            
            datos_cmi = [['Estrategia', 'Perspectiva', 'KPI', 'Frecuencia', 'Límites']]
            for _, row in df_cmi.head(15).iterrows():
                limites = f"LI:{row.get('LI','')} LC:{row.get('LC','')} LS:{row.get('LS','')}"
                datos_cmi.append([
                    str(row['Estrategia']),
                    row['Perspectiva'],
                    str(row['KPIs']),
                    row['Frecuencia'],
                    limites
                ])
            
            tabla_cmi = create_table_pdf(datos_cmi, col_widths=[2*inch, 1.2*inch, 1.8*inch, 0.8*inch, 1.5*inch])
            story.append(tabla_cmi)
            
            if len(df_cmi) > 15:
                story.append(Paragraph(
                    f"<i>Nota: Se muestran 15 de {len(df_cmi)} indicadores. El detalle completo está en los anexos.</i>",
                    styles['BodyTextEnhanced']
                ))
        else:
            story.append(Paragraph("No se pudo generar el CMI automáticamente.", styles['BodyTextEnhanced']))
    else:
        story.append(Paragraph("No hay estrategias disponibles para construir el CMI.", styles['BodyTextEnhanced']))
    
    story.append(Spacer(1, 0.2*inch))
    
    # 5.2 Semaforización Estratégica
    story.append(Paragraph("5.2 Semaforización Estratégica", styles['Heading2Enhanced']))
    
    analisis_semaforo = empresa.get('analisis_semaforo_resumen', '')
    if analisis_semaforo:
        story.append(Paragraph(analisis_semaforo, styles['BodyTextEnhanced']))
    else:
        story.append(Paragraph(
            "El sistema de semaforización evalúa el estado de cada estrategia considerando alineación "
            "con objetivos, recursos asignados y contexto externo. Las estrategias se clasifican en: "
            "<b>🟢 Óptimas</b> (implementar según plan), <b>🟡 Atención</b> (requieren ajustes), "
            "y <b>🔴 Críticas</b> (necesitan revisión inmediata).",
            styles['BodyTextEnhanced']
        ))
    
    story.append(PageBreak())
    
    # ============================================
    # PARTE 3: ANEXOS (ilimitado)
    # ============================================
    
    story.append(Paragraph("ANEXOS", styles['Heading1Enhanced']))
    story.append(Spacer(1, 0.2*inch))
    
    # Anexo A: Análisis Detallados de Matrices
    story.append(Paragraph("Anexo A. Análisis Detallados de Matrices", styles['Heading2Enhanced']))
    
    # A.1 MADE Completo
    if not df_made.empty:
        story.append(Paragraph("A.1 Matriz MADE (Marketing Interno) - Datos Completos", styles['Heading3Enhanced']))
        
        datos_made_full = [['Variable', 'Factor', 'Producto', 'Precio', 'Plaza', 'Promoción', 'Rating', 'Peso %', 'Valor']]
        for _, row in df_made.iterrows():
            datos_made_full.append([
                str(row.get('variable', '')),
                str(row.get('factor', '')),
                str(row.get('producto', '')),
                str(row.get('precio', '')),
                str(row.get('plaza', '')),
                str(row.get('promocion', '')),
                str(row.get('rating', '')),
                f"{row.get('weight_percent', '')}%",
                str(row.get('valor', ''))
            ])
        
        tabla_made_full = create_table_pdf(datos_made_full, col_widths=[0.9*inch, 1.5*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.6*inch, 0.7*inch, 0.6*inch])
        story.append(tabla_made_full)
        story.append(PageBreak())
    
    # A.2 MADI Completo
    if not df_madi.empty:
        story.append(Paragraph("A.2 Matriz MADI (Marketing Externo) - Datos Completos", styles['Heading3Enhanced']))
        
        datos_madi_full = [['Variable', 'Factor', 'Producto', 'Precio', 'Plaza', 'Promoción', 'Rating', 'Peso %', 'Valor']]
        for _, row in df_madi.iterrows():
            datos_madi_full.append([
                str(row.get('variable', '')),
                str(row.get('factor', '')),
                str(row.get('producto', '')),
                str(row.get('precio', '')),
                str(row.get('plaza', '')),
                str(row.get('promocion', '')),
                str(row.get('rating', '')),
                f"{row.get('weight_percent', '')}%",
                str(row.get('valor', ''))
            ])
        
        tabla_madi_full = create_table_pdf(datos_madi_full, col_widths=[0.9*inch, 1.5*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.6*inch, 0.7*inch, 0.6*inch])
        story.append(tabla_madi_full)
        story.append(PageBreak())
    
    # A.3 PEST Completo
    if not df_pest.empty:
        story.append(Paragraph("A.3 Análisis PEST Completo", styles['Heading3Enhanced']))
        
        datos_pest_full = [['Categoría', 'Factor', 'Tipo FODA', 'Puntaje', 'Importancia', 'Ponderado']]
        for _, row in df_pest.iterrows():
            datos_pest_full.append([
                row['categoria'],
                str(row['factor']),
                row['tipo_foda'],
                str(row['puntaje']),
                f"{row['importancia']}%",
                f"{row['valor_ponderado']:.2f}"
            ])
        
        tabla_pest_full = create_table_pdf(datos_pest_full, col_widths=[1*inch, 3*inch, 1*inch, 0.8*inch, 1*inch, 1*inch])
        story.append(tabla_pest_full)
        story.append(Spacer(1, 0.1*inch))
        
        # Gráfico PEST detallado
        grafico_pest = generar_grafico_barras_pest_mejorado(df_pest)
        if grafico_pest:
            story.append(Image(grafico_pest, width=6*inch, height=4*inch))
            story.append(Paragraph(
                "Figura A.1. Análisis PEST - Distribución de factores por categoría.",
                ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
            ))
        story.append(PageBreak())
    
    # A.4 FODA Cruzado Completo
    if not df_foda.empty:
        story.append(Paragraph("A.4 Matriz FODA Cruzado Completa", styles['Heading3Enhanced']))
        
        datos_foda_full = [['Cuadrante', 'Factor Fila', 'Factor Columna', 'Impacto']]
        for _, row in df_foda.iterrows():
            datos_foda_full.append([
                row['cuadrante'],
                str(row['factor_fila']),
                str(row['factor_columna']),
                str(row['impacto'])
            ])
        
        tabla_foda_full = create_table_pdf(datos_foda_full, col_widths=[1*inch, 2.5*inch, 2.5*inch, 0.8*inch])
        story.append(tabla_foda_full)
        story.append(Spacer(1, 0.1*inch))
        
        # Gráfico FODA
        if puntajes_foda is not None and not puntajes_foda.empty:
            grafico_foda = generar_grafico_foda_radar_mejorado(puntajes_foda)
            if grafico_foda:
                story.append(Image(grafico_foda, width=5*inch, height=5*inch))
                story.append(Paragraph(
                    "Figura A.2. Posicionamiento estratégico - Matriz FODA cruzada.",
                    ParagraphStyle(name='Caption', parent=styles['BodyTextEnhanced'], alignment=TA_CENTER, fontSize=10, firstLineIndent=0)
                ))
        story.append(PageBreak())
    
    # Anexo B: Dashboards y Visualizaciones
    story.append(Paragraph("Anexo B. Dashboards de Análisis Estratégico", styles['Heading2Enhanced']))
    
    story.append(Paragraph(
        "Este anexo presenta las visualizaciones completas del análisis estratégico.",
        styles['BodyTextEnhanced']
    ))
    story.append(Spacer(1, 0.2*inch))
    
    # B.1 Distribución de Estrategias
    if not df_estrategias.empty:
        story.append(Paragraph("B.1 Distribución de Estrategias por Cuadrante", styles['Heading3Enhanced']))
        
        fig, ax = plt.subplots(figsize=(7, 4))
        est_counts = df_estrategias['cuadrante'].value_counts()
        colors_est = {'FO': '#2ca02c', 'FA': '#d62728', 'DO': '#ff7f0e', 'DA': '#9467bd'}
        bars = ax.bar(est_counts.index, est_counts.values, 
                     color=[colors_est.get(x, '#1f77b4') for x in est_counts.index],
                     edgecolor='black', linewidth=0.5)
        ax.set_title('Distribución de Estrategias por Cuadrante FODA', fontsize=11, fontweight='bold')
        ax.set_ylabel('Número de Estrategias')
        
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height, f'{int(height)}', 
                   ha='center', va='bottom')
        
        plt.tight_layout()
        buf_est = BytesIO()
        plt.savefig(buf_est, format='PNG', dpi=150, bbox_inches='tight', facecolor='white')
        plt.close()
        buf_est.seek(0)
        
        story.append(Image(buf_est, width=5*inch, height=3*inch))
        story.append(Spacer(1, 0.2*inch))
    
    # B.2 Proyección Financiera Detallada
    if not df_proy.empty:
        story.append(Paragraph("B.2 Proyección Financiera Detallada", styles['Heading3Enhanced']))
        
        grafico_proy = generar_grafico_proyeccion_mejorado(df_proy)
        if grafico_proy:
            story.append(Image(grafico_proy, width=6*inch, height=4*inch))
            story.append(Spacer(1, 0.1*inch))
        
        datos_proy = [['Año', 'Ingresos Proyectados', 'Costos Proyectados', 'Utilidad Neta Proyectada']]
        for _, row in df_proy.iterrows():
            datos_proy.append([
                str(int(row['anio'])),
                f"${row['ingresos_proyectados']:,.0f}",
                f"${row['costos_proyectados']:,.0f}",
                f"${row['utilidad_neta_proyectada']:,.0f}"
            ])
        
        tabla_proy = create_table_pdf(datos_proy, col_widths=[1*inch, 1.8*inch, 1.8*inch, 1.8*inch])
        story.append(tabla_proy)
        story.append(PageBreak())
    
    # B.3 Análisis Costo-Beneficio Detallado
    if not df_cb.empty:
        story.append(Paragraph("B.3 Análisis Costo-Beneficio Detallado", styles['Heading3Enhanced']))
        
        datos_cb = df_cb.iloc[0]
        
        indicadores_cb = [
            ['Indicador', 'Valor', 'Umbral Aceptable', 'Estado'],
            ['Relación C-B ($)', f"{float(datos_cb['relacion_costo_beneficio_dolares']):.2f}", '≥ 1.0', 
             'Aceptable' if datos_cb['relacion_costo_beneficio_dolares'] >= 1 else 'No aceptable'],
            ['Payback (años)', 
             f"{float(datos_cb['payback_periodo_anios']):.1f}" if datos_cb['payback_periodo_anios'] else 'N/A',
             '≤ 5', 
             'Aceptable' if datos_cb['payback_periodo_anios'] and datos_cb['payback_periodo_anios'] <= 5 else 'Revisar'],
            ['VPN Total', f"${float(datos_cb['vpn_total']):,.2f}", '> 0', 
             'Positivo' if datos_cb['vpn_total'] > 0 else 'Negativo'],
            ['Inversión Total', f"${float(datos_cb['inversion_total']):,.2f}", '-', 'Requerimiento'],
            ['Beneficio/Unidad', f"${float(datos_cb['beneficio_por_unidad']):,.2f}", '≥ Costo/Unidad', 
             'Rentable' if datos_cb['relacion_cb_unidades'] >= 1 else 'No rentable'],
        ]
        
        tabla_cb = create_table_pdf(indicadores_cb, col_widths=[1.8*inch, 1.5*inch, 1.5*inch, 1.5*inch])
        story.append(tabla_cb)
        story.append(PageBreak())
    
    # Anexo C: Operativización Completa
    if not df_oper.empty:
        story.append(Paragraph("Anexo C. Cuadro de Operativización Completo", styles['Heading2Enhanced']))
        
        # Tabla completa de operativización (todas las actividades)
        datos_oper_full = [['N°', 'Estrategia', 'Actividad', 'Plazo', 'Responsable', 'Costo']]
        for idx, row in df_oper.iterrows():
            datos_oper_full.append([
                str(idx + 1),
                str(row['estrategia_nombre']),
                str(row['descripcion_actividad']),
                row['plazo'] or 'Pendiente',
                row['responsable'] or 'Sin asignar',
                f"${row['costo']:,.2f}"
            ])
        
        # Dividir en múltiples tablas si es muy largo
        chunk_size = 40
        for i in range(0, len(datos_oper_full) - 1, chunk_size):
            chunk = datos_oper_full[i + 1:i + 1 + chunk_size]
            tabla_oper_full = create_table_pdf(
                [datos_oper_full[0]] + chunk,
                col_widths=[0.45*inch, 1.55*inch, 1.95*inch, 0.8*inch, 0.95*inch, 0.85*inch]
            )
            story.append(tabla_oper_full)
            if i + chunk_size < len(datos_oper_full) - 1:
                story.append(PageBreak())
    
    
    # Anexo E: Interpretaciones ampliadas generadas para cada diagnóstico
    analisis_ampliados = [
        ("E.1 Análisis de Marketing Interno (MADE)", empresa.get('analisis_made', '')),
        ("E.2 Análisis de Marketing Externo (MADI)", empresa.get('analisis_madi', '')),
        ("E.3 Interpretación del Análisis PEST", empresa.get('analisis_pest', '')),
        ("E.4 Interpretación del Análisis FODA", empresa.get('analisis_foda', '')),
    ]
    if any(str(contenido or '').strip() for _, contenido in analisis_ampliados):
        story.append(PageBreak())
        story.append(Paragraph("ANEXO E. INTERPRETACIONES AMPLIADAS DEL DIAGNÓSTICO", styles['Heading1Enhanced']))
        story.append(Paragraph(
            "Se conserva aquí el desarrollo analítico completo de cada matriz para consulta técnica, "
            "sin interrumpir la lectura ejecutiva del plan principal.",
            styles['BodyTextEnhanced']
        ))
        for titulo_analisis, contenido_analisis in analisis_ampliados:
            if str(contenido_analisis or '').strip():
                agregar_analisis_estructurado(story, titulo_analisis, contenido_analisis, styles)

    # Construir el PDF con manejo de errores mejorado
    try:
        from reportlab.platypus import PageTemplate

        # Crear PageTemplate con Frame para limitar área de contenido
        page_template = PageTemplate(
            id='content_page', 
            frames=content_frame, 
            onPage=header_footer
        )
        doc.addPageTemplates([page_template])

        # Construir documento con manejo de errores por elemento
        try:
            doc.build(story)
        except Exception as build_error:
            # Si falla, intentar identificar qué elemento causó el problema
            st.error(f"Error en construcción del PDF: {build_error}")
            
            # Intentar construir con story mínima para diagnóstico
            story_minima = [
                Paragraph("DOCUMENTO DE PRUEBA - ERROR EN GENERACION", styles['Heading1Enhanced']),
                Paragraph(f"Error detectado: {str(build_error)[:200]}", styles['BodyTextEnhanced']),
                Paragraph("Verifique que los textos de la IA no contengan caracteres especiales.", styles['BodyTextEnhanced'])
            ]
            doc.build(story_minima)
            
        pdf_buffer.seek(0)
        return pdf_buffer
        
    except Exception as e:
        st.error(f"Error fatal al generar PDF: {e}")
        import traceback
        st.error(traceback.format_exc())
        return None
