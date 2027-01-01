# Aviso de privacidad y procesamiento con IA — Estratega Pro

**Versión:** 2027-01-v1  
**Fecha de publicación:** 1 de enero de 2027

> Este aviso debe revisarse y completarse con los datos de identificación y contacto del responsable antes de ofrecer el servicio al público. No sustituye una revisión jurídica aplicable al caso concreto.

## 1. Responsable y contacto

Responsable del tratamiento: **[nombre o razón social del responsable]**.  
Contacto para consultas, solicitudes y ejercicio de derechos: **[correo de contacto del responsable]**.

## 2. Información tratada

Según los módulos utilizados, Estratega Pro puede tratar datos de cuenta (correo, nombre y metadatos de consentimiento), información empresarial que el usuario registra, matrices y planes estratégicos, indicadores, presupuestos, ingresos, costos, resultados financieros y archivos o imágenes que el usuario cargue.

No introduzcas contraseñas, datos de tarjetas, números de identificación personal, datos de salud ni otra información sensible en campos de análisis o prompts.

## 3. Finalidades

La información se utiliza para autenticar usuarios, separar espacios empresariales, guardar y presentar planes, calcular indicadores y generar documentos solicitados por el usuario. El tratamiento por IA se utiliza para redactar análisis, sugerencias y propuestas a partir del contexto facilitado.

## 4. Procesamiento externo mediante IA

Las funciones generativas envían a Google Gemini los prompts y el contexto que la función correspondiente incorpora. Ese contexto puede incluir nombre, sector, misión, visión, estrategias, indicadores y datos financieros de la empresa.

El uso de IA es opcional. Si el usuario no lo autoriza, las funciones que llaman a Gemini deben permanecer bloqueadas; las funciones deterministas y de persistencia que no requieren el proveedor pueden seguir utilizándose.

Antes de habilitar el servicio en producción, el responsable debe revisar las condiciones contractuales y de tratamiento de datos vigentes del proveedor, los parámetros de retención, la región de procesamiento y las opciones de protección disponibles en la cuenta utilizada. Este aviso no afirma ni garantiza una política concreta de retención de Google.

## 5. Proveedores e infraestructura

La aplicación utiliza Supabase para autenticación y almacenamiento y Google Gemini para las funciones generativas. La disponibilidad, ubicación, retención y subencargados dependen de la configuración y condiciones vigentes de cada cuenta.

## 6. Permisos y acceso

La aplicación incorpora controles por empresa y perfil. El acceso efectivo depende también de que las migraciones y políticas RLS estén correctamente aplicadas en el proyecto Supabase. La existencia de scripts en el repositorio no acredita por sí sola su despliegue.

## 7. Conservación y eliminación

La información se conserva en la infraestructura configurada hasta que el usuario o responsable la elimine conforme a los controles disponibles y a las obligaciones legales aplicables. El responsable debe definir y publicar plazos específicos de conservación y un procedimiento de atención de solicitudes antes del lanzamiento público.

## 8. Consentimiento y revocación

Al registrarse o iniciar sesión, el usuario debe confirmar que leyó y acepta este aviso. La autorización para procesamiento externo mediante IA es separada y opcional. Puede revocarse desde el apartado **Privacidad y uso de IA** de la aplicación. Al revocarla, las nuevas llamadas a Gemini quedan bloqueadas.

La revocación no elimina automáticamente contenido ya enviado al proveedor ni sustituye las solicitudes que deban presentarse ante el responsable o el proveedor conforme a sus condiciones.

## 9. Cambios y solicitudes

Los cambios de versión se deben comunicar a los usuarios y, cuando corresponda, solicitar nuevamente aceptación. Para consultas, actualización, acceso o eliminación de datos, utilizar **[correo de contacto del responsable]**.

## 10. Condición de publicación

Antes del despliegue público, completar el nombre y contacto del responsable, los plazos de conservación, el procedimiento de derechos, las condiciones de los proveedores y la revisión jurídica correspondiente. No utilizar este documento como garantía de cumplimiento legal automático.
