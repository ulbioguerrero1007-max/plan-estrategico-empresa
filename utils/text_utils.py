import re
import unicodedata
import io
from io import BytesIO
import base64
import pandas as pd
from reportlab.platypus import Paragraph

def sanitizar_texto_para_pdf(texto):
    """
    Limpia el texto para que ReportLab lo renderice correctamente.
    Elimina emojis, normaliza unicode y quita caracteres problemáticos.
    """
    if not texto:
        return ""
    
    # Convertir a string
    texto = str(texto)
    
    # 1. Normalizar unicode (NFD separa tildes de letras)
    texto = unicodedata.normalize('NFKD', texto)
    
    # 2. Eliminar emojis y caracteres de control (excepto \n, \t)
    texto = ''.join(c for c in texto if unicodedata.category(c)[0] != 'C' or c in '\n\t')
    
    # 3. Eliminar caracteres de formato de la IA (markdown)
    texto = re.sub(r'[\*#_`~\[\]\(\)\{\}]', '', texto)  # Markdown básico
    texto = re.sub(r'!\[.*?\]\(.*?\)', '', texto)  # Imágenes markdown
    texto = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', texto)  # Links -> solo texto
    
    # 4. Limpiar espacios múltiples y saltos de línea excesivos
    texto = re.sub(r' +', ' ', texto)
    texto = re.sub(r'\n{3,}', '\n\n', texto)
    texto = re.sub(r'\t+', ' ', texto)
    
    # 5. Eliminar caracteres no imprimibles
    texto = ''.join(c for c in texto if ord(c) >= 32 or c in '\n\t')
    
    # 6. Codificar a latin-1 (ISO-8859-1) que soporta ReportLab con Helvetica
    # Esto elimina caracteres que no se pueden representar
    try:
        texto = texto.encode('latin-1', 'ignore').decode('latin-1')
    except:
        texto = texto.encode('ascii', 'ignore').decode('ascii')
    
    return texto.strip()

def limpiar_para_paragraph(texto, max_length=None):
    """
    Versión segura para usar con Paragraph de ReportLab.
    Opcionalmente trunca a max_length caracteres.
    Maneja valores None, NaN y no-string.
    """
    # Manejar None, NaN o valores no-string
    if texto is None or pd.isna(texto):
        return ""
    
    # Convertir a string
    texto = str(texto)
    
    # Aplicar sanitización existente
    texto = sanitizar_texto_para_pdf(texto)
    
    # Truncar si es necesario
    if max_length and len(texto) > max_length:
        texto = texto[:max_length-3] + "..."
    
    return texto

def crear_parrafo_seguro(texto, estilo, max_length=None):
    """
    Crea un Paragraph de ReportLab con texto sanitizado.
    Maneja errores silenciosamente.
    """
    try:
        texto_limpio = limpiar_para_paragraph(texto, max_length)
        return Paragraph(texto_limpio, estilo)
    except Exception as e:
        # Si falla, intentar con texto ultra-limpio
        try:
            texto_ultra = re.sub(r'[^\w\s\.\,\;\:\-\(\)\n]', '', str(texto))
            return Paragraph(texto_ultra[:500], estilo)
        except:
            # Último recurso: texto de error
            return Paragraph("[Error al renderizar texto]", estilo)

def safe_append_story(story, elemento, fallback=None):
    """
    Agrega elemento a story con manejo de errores.
    """
    try:
        story.append(elemento)
        return True
    except Exception as e:
        print(f"Error agregando elemento a story: {e}")
        if fallback:
            try:
                story.append(fallback)
            except:
                pass
        return False

def procesar_imagen_mejorada(imagen_data):
    """Procesa datos de imagen de la base de datos"""
    if not imagen_data:
        return None
    try:
        if isinstance(imagen_data, bytes):
            return BytesIO(imagen_data)
        elif isinstance(imagen_data, str):
            hex_clean = imagen_data.replace('\\x', '').replace('0x', '').replace("'", "").strip()
            try:
                image_bytes = bytes.fromhex(hex_clean)
            except ValueError:
                import base64
                image_bytes = base64.b64decode(imagen_data)
            
            from PIL import Image as PILImage
            test_img = PILImage.open(BytesIO(image_bytes))
            test_img.verify()
            return BytesIO(image_bytes)
    except Exception as e:
        print(f"Error procesando imagen: {e}")
        return None
    return None
