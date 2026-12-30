import re
import io
from reportlab.lib.units import inch
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, Color, white, black, grey, navy, red, green
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.platypus import Image, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.utils import ImageReader
from utils.text_utils import limpiar_para_paragraph, crear_parrafo_seguro

class ColorPalette:
    """Paleta de colores profesional para documentos ejecutivos"""
    PRIMARY = HexColor('#1e3a5f')      # Azul marino corporativo
    PRIMARY_LIGHT = HexColor('#2c5282') # Azul medio
    PRIMARY_DARK = HexColor('#0f1f33')  # Azul oscuro
    SECONDARY = HexColor('#c9a227')    # Dorado/Diesel (acento)
    SUCCESS = HexColor('#059669')      # Verde esmeralda
    WARNING = HexColor('#d97706')      # Ámbar
    DANGER = HexColor('#dc2626')       # Rojo rubí
    INFO = HexColor('#2563eb')         # Azul eléctrico
    TEXT_PRIMARY = HexColor('#1f2937')     # Gris muy oscuro
    TEXT_SECONDARY = HexColor('#4b5563')   # Gris medio
    TEXT_LIGHT = HexColor('#6b7280')       # Gris claro
    BACKGROUND = HexColor('#ffffff')       # Blanco puro
    BACKGROUND_ALT = HexColor('#f8fafc')   # Gris muy claro
    BORDER = HexColor('#e2e8f0')       # Gris borde

class Typography:
    """Configuración tipográfica profesional con soporte UTF-8 mejorado"""
    # CAMBIO CLAVE: Helvetica tiene mejor soporte UTF-8 que Times-Roman
    FONT_MAIN = 'Helvetica'
    FONT_BOLD = 'Helvetica-Bold'
    FONT_ITALIC = 'Helvetica-Oblique'
    FONT_BOLD_ITALIC = 'Helvetica-BoldOblique'
    SIZE_TITLE = 16
    SIZE_H1 = 14
    SIZE_H2 = 12
    SIZE_H3 = 11
    SIZE_H4 = 10
    SIZE_BODY = 11
    SIZE_SMALL = 9
    SIZE_FOOTER = 8
    LEADING_TITLE = 20
    LEADING_H1 = 18
    LEADING_H2 = 16
    LEADING_H3 = 14
    LEADING_BODY = 14

def formatear_contenido_plan(contenido, styles):
    """
    Convierte el contenido estructurado de un plan en elementos PDF bien formateados.
    Detecta numerales, viñetas y jerarquía automáticamente.
    """
    import re
    from reportlab.platypus import Paragraph, Spacer
    from reportlab.lib.units import inch
    
    story = []
    lineas = contenido.split('\n')
    i = 0
    
    while i < len(lineas):
        linea = lineas[i].rstrip()
        
        # Saltar líneas vacías al inicio de secciones
        if not linea.strip():
            story.append(Spacer(1, 0.05*inch))
            i += 1
            continue
        
        # Detectar títulos de sección principal (1., 2., 3., etc.)
        if re.match(r'^\d+\.\s+[A-ZÁÉÍÓÚÑ]', linea):
            story.append(Paragraph(linea, styles['Heading2Enhanced']))
            story.append(Spacer(1, 0.08*inch))
            
        # Detectar subtítulos (1.1, 1.2, etc.)
        elif re.match(r'^\d+\.\d+\s+', linea):
            story.append(Paragraph(linea, styles['Heading3Enhanced']))
            story.append(Spacer(1, 0.05*inch))
            
        # Detectar letras de estrategia (A., B., C., D.)
        elif re.match(r'^[A-D]\.\s+', linea.strip()):
            story.append(Paragraph(linea.strip(), styles['Heading3Enhanced']))
            
        # Detectar viñetas (•, -, *)
        elif linea.strip().startswith('•') or linea.strip().startswith('-') or linea.strip().startswith('*'):
            viñeta_texto = linea.strip()[1:].strip()
            
            # Buscar continuación de la viñeta (líneas siguientes indentadas)
            j = i + 1
            while j < len(lineas):
                siguiente = lineas[j]
                # Si la siguiente línea está indentada o es sub-item, es continuación
                if siguiente.startswith('       -') or siguiente.startswith('        -'):
                    viñeta_texto += "<br/>" + "&nbsp;" * 6 + "• " + siguiente.replace('       -', '').replace('        -', '').strip()
                    j += 1
                elif siguiente.startswith('    ') and len(siguiente.strip()) > 0:
                    viñeta_texto += " " + siguiente.strip()
                    j += 1
                else:
                    break
            
            story.append(Paragraph("• " + viñeta_texto, styles['APA_List']))
            i = j - 1  # Saltar líneas procesadas
            
        # Detectar sub-items indentados con guión
        elif linea.startswith('       -') or linea.startswith('        -'):
            texto = linea.replace('       -', '').replace('        -', '').strip()
            story.append(Paragraph("&nbsp;" * 6 + "• " + texto, styles['APA_List']))
            
        # Texto normal (párrafo)
        elif len(linea.strip()) > 5:
            story.append(Paragraph(linea.strip(), styles['BodyTextEnhanced']))
            
        i += 1
    
    return story

def get_enhanced_styles():
    """Genera estilos de párrafo profesionales mejorados"""
    styles = getSampleStyleSheet()
    
    # =========================================================================
    # Función auxiliar para agregar estilo solo si no existe
    # =========================================================================
    def add_style_safe(name, parent=None, **kwargs):
        if name in styles:
            # Si ya existe, lo eliminamos primero
            del styles[name]
        
        if parent is not None:
            if isinstance(parent, str):
                parent = styles[parent]
            styles.add(ParagraphStyle(name=name, parent=parent, **kwargs))
        else:
            styles.add(ParagraphStyle(name=name, **kwargs))
    
    # =========================================================================
    # 1. Estilo base
    # =========================================================================
    add_style_safe(
        'EnhancedBase',
        fontName=Typography.FONT_MAIN,
        fontSize=Typography.SIZE_BODY,
        leading=Typography.LEADING_BODY,
        textColor=ColorPalette.TEXT_PRIMARY,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    
    # =========================================================================
    # 2. Títulos (dependen de EnhancedBase)
    # =========================================================================
    add_style_safe(
        'Heading1Enhanced',
        parent='EnhancedBase',
        fontName=Typography.FONT_BOLD,
        fontSize=Typography.SIZE_H1,
        leading=Typography.LEADING_H1,
        textColor=ColorPalette.PRIMARY,
        alignment=TA_LEFT,
        spaceBefore=24,
        spaceAfter=12,
    )
    
    add_style_safe(
        'Heading2Enhanced',
        parent='EnhancedBase',
        fontName=Typography.FONT_BOLD,
        fontSize=Typography.SIZE_H2,
        leading=Typography.LEADING_H2,
        textColor=ColorPalette.PRIMARY_DARK,
        alignment=TA_LEFT,
        spaceBefore=18,
        spaceAfter=8,
    )
    
    add_style_safe(
        'Heading3Enhanced',
        parent='EnhancedBase',
        fontName=Typography.FONT_BOLD_ITALIC,
        fontSize=Typography.SIZE_H3,
        leading=Typography.LEADING_H3,
        textColor=ColorPalette.TEXT_PRIMARY,
        alignment=TA_LEFT,
        spaceBefore=12,
        spaceAfter=6,
        leftIndent=0.25*inch,
    )
    
    # =========================================================================
    # 3. Texto body (depende de EnhancedBase)
    # =========================================================================
    add_style_safe(
        'BodyTextEnhanced',
        parent='EnhancedBase',
        fontName=Typography.FONT_MAIN,
        fontSize=Typography.SIZE_BODY,
        leading=Typography.LEADING_BODY,
        alignment=TA_JUSTIFY,
        spaceAfter=8,
        firstLineIndent=0.5*inch,
    )
    
    # =========================================================================
    # 4. Variantes de body (dependen de BodyTextEnhanced)
    # =========================================================================
    add_style_safe(
        'BodyTextNoIndent',
        parent='BodyTextEnhanced',
        firstLineIndent=0,
    )
    
    add_style_safe(
        'BodyTextHighlight',
        parent='BodyTextEnhanced',
        backColor=ColorPalette.BACKGROUND_ALT,
        borderPadding=8,
        borderWidth=1,
        borderColor=ColorPalette.BORDER,
        leftIndent=0.25*inch,
        rightIndent=0.25*inch,
        firstLineIndent=0,
    )
    
    # =========================================================================
    # 5. Otros estilos
    # =========================================================================
    add_style_safe(
        'CaptionEnhanced',
        parent='EnhancedBase',
        fontName=Typography.FONT_ITALIC,
        fontSize=Typography.SIZE_SMALL,
        leading=11,
        textColor=ColorPalette.TEXT_SECONDARY,
        alignment=TA_CENTER,
        spaceBefore=6,
        spaceAfter=12,
    )
    
    add_style_safe(
        'TableText',
        parent='EnhancedBase',
        fontSize=9,
        leading=11,
        alignment=TA_LEFT,
        spaceAfter=0,
        firstLineIndent=0,
    )
    
    add_style_safe(
        'TableHeader',
        parent='TableText',
        fontName=Typography.FONT_BOLD,
        textColor=white,
        alignment=TA_CENTER,
    )
    
    # Lista con viñetas (compatible con código antiguo)
    add_style_safe(
        'APA_List',
        parent='BodyTextEnhanced',
        leftIndent=0.5*inch,
        firstLineIndent=-0.25*inch,
        spaceAfter=4,
    )
    
    # =========================================================================
    # 6. ALIAS para compatibilidad con código antiguo (opcional pero recomendado)
    # =========================================================================
    alias_map = {
        'APA_H1': 'Heading1Enhanced',
        'APA_H2': 'Heading2Enhanced',
        'APA_H3': 'Heading3Enhanced',
        'APA_Title': 'Heading1Enhanced',
        'APA_Body': 'BodyTextEnhanced',
        'APA_Body_No_Indent': 'BodyTextNoIndent',
        'APA_Footer': 'CaptionEnhanced',
    }
    
    for old_name, new_name in alias_map.items():
        add_style_safe(old_name, parent=new_name)
    
    return styles

def create_header_footer(canvas, doc, logo_bytes=None, empresa_nombre="", 
                         version="", elaborado="", revisado="", aprobado="", fecha=""):
    """Dibuja encabezado y pie de página profesional"""
    canvas.saveState()
    width, height = A4
    margin = inch
    
    # Header
    header_bottom = height - 1.2*inch
    
    # Barra de color
    canvas.setFillColor(ColorPalette.PRIMARY)
    canvas.rect(0, header_bottom, width, 0.7*inch, fill=1, stroke=0)
    
    # Línea dorada
    canvas.setStrokeColor(ColorPalette.SECONDARY)
    canvas.setLineWidth(2)
    canvas.line(margin, header_bottom, width - margin, header_bottom)
    
    # Logo
    if logo_bytes:
        try:
            logo = Image(logo_bytes, width=0.6*inch, height=0.6*inch)
            logo.drawOn(canvas, margin, header_bottom + 0.05*inch)
        except:
            pass
    
    # Textos header
    canvas.setFillColor(white)
    canvas.setFont(Typography.FONT_BOLD, 12)
    canvas.drawCentredString(width/2, header_bottom + 0.35*inch, 
                            empresa_nombre[:50].upper())
    
    canvas.setFont(Typography.FONT_MAIN, 9)
    canvas.drawRightString(width - margin, header_bottom + 0.35*inch, 
                          f"Versión {version}")
    
    canvas.setFont(Typography.FONT_MAIN, 8)
    canvas.drawRightString(width - margin, header_bottom + 0.15*inch, fecha)
    
    # Footer
    footer_top = 0.8*inch
    
    canvas.setStrokeColor(ColorPalette.BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(margin, footer_top, width - margin, footer_top)
    
    canvas.setFillColor(ColorPalette.TEXT_SECONDARY)
    canvas.setFont(Typography.FONT_MAIN, 8)
    
    canvas.drawString(margin, footer_top - 0.15*inch, f"Elaborado: {elaborado}")
    canvas.drawCentredString(width/2, footer_top - 0.15*inch, f"Revisado: {revisado}")
    canvas.drawRightString(width - margin, footer_top - 0.15*inch, f"Aprobado: {aprobado}")
    
    # Número de página
    canvas.setFillColor(ColorPalette.PRIMARY)
    canvas.setFont(Typography.FONT_BOLD, 10)
    canvas.drawCentredString(width/2, 0.35*inch, f"Página {doc.page}")
    
    # Línea decorativa
    canvas.setStrokeColor(ColorPalette.SECONDARY)
    canvas.setLineWidth(1.5)
    canvas.line(width/2 - 0.5*inch, 0.2*inch, width/2 + 0.5*inch, 0.2*inch)
    
    canvas.restoreState()

def create_professional_table(data, col_widths=None, has_header=True):
    """Crea tablas que ajustan su ancho y envuelven el texto sin recortarlo."""
    from html import escape
    from reportlab.lib.styles import ParagraphStyle

    if not data:
        return Table([["Sin datos"]])

    num_cols = len(data[0])
    if col_widths is None:
        col_widths = [inch * 1.5] * num_cols

    available_width = A4[0] - 2 * inch
    widths = [float(w) for w in col_widths]
    total_width = sum(widths)
    if total_width > available_width and total_width > 0:
        factor = available_width / total_width
        widths = [w * factor for w in widths]

    body_style = ParagraphStyle(
        "PdfTableBody", fontName=Typography.FONT_MAIN, fontSize=8.5,
        leading=10.5, textColor=ColorPalette.TEXT_PRIMARY, alignment=0,
        spaceAfter=0, wordWrap="CJK"
    )
    header_style = ParagraphStyle(
        "PdfTableHeader", parent=body_style, fontName=Typography.FONT_BOLD,
        fontSize=8.5, leading=10, textColor=white, alignment=1
    )

    wrapped_data = []
    for row_index, row in enumerate(data):
        wrapped_row = []
        for value in row:
            if isinstance(value, Paragraph):
                wrapped_row.append(value)
            else:
                text_value = "" if value is None else str(value)
                safe_text = escape(text_value).replace("\\n", "<br/>")
                wrapped_row.append(Paragraph(safe_text or " ", header_style if has_header and row_index == 0 else body_style))
        wrapped_data.append(wrapped_row)

    table = Table(wrapped_data, colWidths=widths, repeatRows=1 if has_header else 0, splitByRow=1, hAlign="LEFT")
    style_commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.25, ColorPalette.BORDER),
        ("LINEBELOW", (0, -1), (-1, -1), 1, ColorPalette.PRIMARY),
    ]
    if has_header:
        style_commands.extend([
            ("BACKGROUND", (0, 0), (-1, 0), ColorPalette.PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), white),
            ("LINEBELOW", (0, 0), (-1, 0), 1, ColorPalette.SECONDARY),
        ])
    for i in range(1 if has_header else 0, len(data)):
        if i % 2 == 0:
            style_commands.append(("BACKGROUND", (0, i), (-1, i), ColorPalette.BACKGROUND_ALT))
    table.setStyle(TableStyle(style_commands))
    return table

create_table_pdf = create_professional_table

def parsear_texto_a_story(texto, styles):
    """
    Convierte texto estructurado de la IA en elementos de ReportLab.
    Respeta titulos, subtitulos, listas y parrafos.
    """
    import re
    
    if not texto or not str(texto).strip():
        return []
    
    elementos = []
    lineas = str(texto).split('\n')
    i = 0
    
    while i < len(lineas):
        linea = lineas[i].rstrip()
        
        # Saltar lineas vacias
        if not linea.strip():
            i += 1
            continue
        
        linea_stripped = linea.strip()
        
        # DETECTAR TITULO PRINCIPAL (1., 2., 3., etc. sin subpunto)
        # Ejemplo: "1. TITULO PRINCIPAL" o "2. RESUMEN EJECUTIVO"
        if re.match(r'^\d+\.\s+[A-ZÁÉÍÓÚÑ]', linea_stripped) and not re.match(r'^\d+\.\d+', linea_stripped):
            titulo = limpiar_para_paragraph(linea_stripped)
            elementos.append(Paragraph(titulo, styles['Heading2Enhanced']))
            elementos.append(Spacer(1, 0.15*inch))
            i += 1
            continue
        
        # DETECTAR SUBTITULO (3.1, 3.2, 5.1, etc.)
        # Ejemplo: "3.1 Oportunidades Clave"
        if re.match(r'^\d+\.\d+\s+', linea_stripped):
            subtitulo = limpiar_para_paragraph(linea_stripped)
            elementos.append(Paragraph(subtitulo, styles['Heading3Enhanced']))
            elementos.append(Spacer(1, 0.1*inch))
            i += 1
            continue
        
        # DETECTAR ELEMENTO DE LISTA (- al inicio con espacio)
        # Ejemplo: "- Punto clave 1: descripcion"
        if re.match(r'^-\s+', linea_stripped):
            # Recolectar toda la lista consecutiva
            items_lista = []
            while i < len(lineas):
                linea_actual = lineas[i].rstrip().strip()
                if not linea_actual or not re.match(r'^-\s+', linea_actual):
                    break
                # Quitar el guion inicial y limpiar
                item = re.sub(r'^-\s+', '', linea_actual)
                items_lista.append(item)
                i += 1
            
            # Crear elementos de lista con indentacion
            for item in items_lista:
                item_limpio = limpiar_para_paragraph(item, max_length=300)
                if item_limpio:
                    # Usar estilo de lista con sangria
                    elementos.append(Paragraph(f"        - {item_limpio}", styles['APA_List']))
            
            if items_lista:
                elementos.append(Spacer(1, 0.05*inch))
            continue
        
        # DETECTAR PARRAFO NORMAL
        # Recolectar lineas consecutivas hasta encontrar separador
        parrafo_lineas = [linea_stripped]
        i += 1
        
        while i < len(lineas):
            siguiente = lineas[i].rstrip()
            siguiente_stripped = siguiente.strip()
            
            # Condiciones para detener: vacio, titulo, subtitulo, o lista
            if (not siguiente_stripped or 
                re.match(r'^\d+\.\s+[A-ZÁÉÍÓÚÑ]', siguiente_stripped) or
                re.match(r'^\d+\.\d+', siguiente_stripped) or
                re.match(r'^-\s+', siguiente_stripped)):
                break
            
            parrafo_lineas.append(siguiente_stripped)
            i += 1
        
        # Unir lineas del parrafo (wrapping natural del texto)
        parrafo_completo = ' '.join(parrafo_lineas)
        parrafo_limpio = limpiar_para_paragraph(parrafo_completo, max_length=800)
        
        if parrafo_limpio and len(parrafo_limpio) > 5:
            elementos.append(Paragraph(parrafo_limpio, styles['BodyTextEnhanced']))
            elementos.append(Spacer(1, 0.08*inch))
    
    return elementos

def agregar_analisis_estructurado(story, titulo_seccion, contenido_analisis, styles):
    """
    Funcion auxiliar para agregar un analisis completo al story.
    Maneja errores y asegura que siempre haya contenido.
    """
    if not contenido_analisis or not str(contenido_analisis).strip():
        # Si no hay analisis, agregar mensaje placeholder
        story.append(Paragraph(f"{titulo_seccion}: No se ha generado analisis.", styles['BodyTextEnhanced']))
        story.append(Spacer(1, 0.1*inch))
        return
    
    # Agregar titulo de la subseccion
    story.append(Paragraph(titulo_seccion, styles['Heading3Enhanced']))
    story.append(Spacer(1, 0.05*inch))
    
    # Parsear y agregar contenido estructurado
    try:
        elementos = parsear_texto_a_story(contenido_analisis, styles)
        
        if elementos:
            for elem in elementos:
                story.append(elem)
        else:
            # Fallback: si el parseo devuelve vacio, agregar como parrafo simple
            texto_limpio = limpiar_para_paragraph(contenido_analisis, max_length=1000)
            story.append(Paragraph(texto_limpio, styles['BodyTextEnhanced']))
            story.append(Spacer(1, 0.1*inch))
            
    except Exception as e:
        # Si falla el parseo, agregar texto plano
        print(f"Error parseando analisis '{titulo_seccion}': {e}")
        texto_fallback = limpiar_para_paragraph(str(contenido_analisis)[:500])
        story.append(Paragraph(texto_fallback, styles['BodyTextEnhanced']))
        story.append(Spacer(1, 0.1*inch))
