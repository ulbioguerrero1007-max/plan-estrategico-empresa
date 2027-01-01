# Primera revisión EGM — Estratega Pro
**Fecha:** 2026-12-31  
**Rama inspeccionada:** `feature/mejoras-v2`  
**Commit base:** `816ed8927f2988be8260743add05c7e26f63a5f9`  
**Protocolo:** [EGM_PROTOCOL.md](EGM_PROTOCOL.md)

## Alcance revisado

- Arranque y control de acceso: `app.py`, `ui/auth.py`.
- Cliente y operaciones Supabase: `services/supabase_service.py`.
- Políticas declaradas: `sql/01_rls_y_seguridad.sql`.
- Motor de observaciones y continuidad: `agent/observations.py`, `agent/work_memory.py`.
- Cálculos financieros: `services/finance_calculations.py`.
- Pruebas de asistente, seguridad, motor y finanzas.

**Límite de independencia:** esta primera pasada es una revisión por seis perspectivas especializadas realizada sobre el mismo material disponible. No se ejecutaron seis modelos externos o agentes autónomos aislados. Por tanto, es una aplicación inicial del protocolo, no una certificación multiagente.

## Resumen ejecutivo

La base ya contiene controles útiles: cliente Supabase por sesión, políticas RLS en SQL, operaciones transaccionales mediante RPC, verificación de persistencia, cálculos separados de la interfaz y pruebas unitarias. Sin embargo, la inspección del código no demuestra que la configuración desplegada de Supabase coincida con el SQL del repositorio ni que la clave configurada sea de tipo seguro para el cliente.

No se aplicaron cambios funcionales a ciegas. Los puntos que dependen de configuración real o de decisiones metodológicas quedan como pendientes de verificación.

## Hallazgos

### EGM-01 — Confirmar el tipo de clave Supabase usada por la aplicación

- **Revisor:** P2 Seguridad y privacidad
- **Severidad:** S1 condicionado
- **Estado:** Pendiente de verificación externa
- **Evidencia:** `services/supabase_service.py`, método `SessionSupabaseProxy._get_client`, lee `st.secrets["supabase_key"]` y la usa al crear el cliente.
- **Riesgo:** si ese secreto contiene una clave privilegiada de servidor (por ejemplo, service-role), las políticas RLS no constituyen una barrera efectiva para las consultas realizadas con esa clave. Si es la clave pública/anon y la sesión autenticada se aplica correctamente, el escenario es distinto.
- **Qué falta:** confirmar el tipo de clave configurada en Streamlit Secrets sin copiarla ni compartirla; verificar que ninguna clave privilegiada esté en el entorno del cliente.
- **Prueba de cierre:** inspección de configuración y prueba de aislamiento entre dos usuarios/empresas en un entorno de prueba.
- **Decisión:** no cambiar el secreto ni la autenticación sin conocer la configuración desplegada.

### EGM-02 — Los errores de autenticación pueden mostrar detalles internos

- **Revisor:** P2 Seguridad y P4 UX/UI
- **Severidad:** S2
- **Estado:** Corregido en código; pruebas añadidas y pendientes de ejecución en CI.
- **Evidencia inicial:** `ui/auth.py`, función `_mensaje_error_auth`, devolvía el texto de la excepción para los casos no reconocidos.
- **Cambio aplicado:** los errores no reconocidos ahora muestran un mensaje genérico, sin incluir el texto bruto del proveedor. Se conservaron mensajes específicos para credenciales incorrectas, correo no confirmado y validación de contraseña.
- **Impacto:** mensajes del proveedor pueden revelar detalles técnicos innecesarios en la interfaz y resultar confusos.
- **Recomendación:** mostrar un mensaje general al usuario y conservar detalles técnicos solo en registros controlados, sin tokens, contraseñas ni datos sensibles.
- **Prueba:** simular errores no reconocidos y comprobar que la interfaz no exponga el texto bruto de la excepción.
- **Decisión:** corregido en `ui/auth.py`; se añadió `tests/test_auth.py` con cuatro casos y se incorporó al workflow de GitHub Actions. El cierre definitivo requiere resultado verde del workflow.

### EGM-03 — Definir y documentar la convención del indicador beneficio/costo

- **Revisor:** P3 Datos y finanzas
- **Severidad:** S2 — decisión metodológica pendiente
- **Estado:** Requiere validación de negocio
- **Evidencia:** `services/finance_calculations.py`, `calcular_indicadores`, acumula ingresos descontados como beneficios y calcula costos operativos como ingresos menos utilidad neta; luego suma la inversión inicial.
- **Impacto:** el resultado es una razón de ingresos descontados frente a inversión más costos operativos descontados. No necesariamente coincide con otras convenciones de relación beneficio/costo que utilizan beneficios incrementales o flujos de caja definidos de otra manera.
- **Recomendación:** definir en la interfaz y documentación qué se considera beneficio, qué costos se incluyen y si se busca una razón financiera de ingresos/costos o un B/C económico incremental. No cambiar la fórmula hasta confirmar el criterio esperado.
- **Prueba:** casos de referencia aprobados por el responsable del modelo financiero, con resultados esperados documentados.
- **Decisión:** pendiente; no es posible clasificarlo como error matemático sin la definición metodológica requerida.

### EGM-04 — Verificar RLS real, no solo el archivo SQL

- **Revisor:** P2 Seguridad y P1 Arquitectura
- **Severidad:** S1 condicionado
- **Estado:** Pendiente de validación de entorno
- **Evidencia:** `sql/01_rls_y_seguridad.sql` habilita RLS y define políticas de acceso por empresa; los tests actuales usan clientes simulados.
- **Impacto:** los tests unitarios no prueban que el script se haya aplicado en el proyecto Supabase desplegado, que las tablas reales coincidan con el esquema esperado o que las políticas efectivas sean las del repositorio.
- **Recomendación:** contrastar las políticas activas y permisos reales del proyecto con el SQL versionado; ejecutar pruebas de aislamiento con dos cuentas de prueba y datos sintéticos.
- **Prueba:** usuario A no puede leer ni modificar empresa B; lector no puede escribir; editor no puede eliminar la empresa; propietario sí puede administrar su empresa.
- **Decisión:** no declarar la seguridad de producción verificada hasta completar estas pruebas.

## Revisión por especialidad

| Perspectiva | Resultado | Nota |
|---|---|---|
| Arquitectura | Sin bloqueante confirmado | Separación visible entre UI, servicios, agente, SQL y pruebas. Revisar contratos de extremo a extremo en fases posteriores. |
| Seguridad | 2 verificaciones de entorno pendientes | Tipo de clave y políticas activas dependen del entorno real; el hallazgo de exposición de excepciones ya tiene corrección y pruebas añadidas. |
| Datos y finanzas | 1 decisión metodológica | Persistencia tiene verificaciones y RPC; falta aprobar formalmente la convención B/C. |
| UX/UI | 1 verificación visual pendiente | Se corrigió el mensaje genérico de autenticación. La experiencia visual requiere inspección en navegador. |
| QA | Cobertura parcial | Existen pruebas unitarias; no prueban por sí solas Supabase real, permisos reales ni despliegue. |
| Producto y negocio | Sin bloqueante confirmado | Mantener las definiciones financieras y de permisos explícitas para evitar que el usuario interprete de forma incorrecta los resultados. |

## Puertas EGM

| Puerta | Estado | Motivo |
|---|---|---|
| G1 Diseño | Parcial | El protocolo ya está definido; faltan decisiones de negocio para B/C. |
| G2 Revisión | No superada para producción | EGM-01 y EGM-04 siguen pendientes. |
| G3 Implementación | No aplica a estos hallazgos | No se hicieron cambios funcionales. |
| G4 Verificación | Parcial | Se inspeccionó código y pruebas existentes; no se ejecutaron contra Supabase real. |
| G5 Entrega | Documental | Se registró la revisión; no equivale a aprobación de producción. |

## Siguiente orden de trabajo recomendada

1. Confirmar que `supabase_key` sea una clave pública/anon y nunca una clave privilegiada.
2. Verificar políticas RLS efectivas en Supabase con cuentas sintéticas y roles lector/editor/propietario.
3. Confirmar en CI la corrección del mensaje de excepción de autenticación.
4. Aprobar la definición del indicador beneficio/costo y añadir casos de referencia.
5. Incorporar pruebas de integración y una revisión visual real del Director Virtual.

## Estado de automatización

El protocolo EGM está versionado, pero todavía no existe una orquestación de modelos revisores en el repositorio. La consulta de ejecuciones de GitHub Actions para el commit de documentación no devolvió ejecuciones; por tanto, no se afirma que CI haya pasado.


## Seguimiento EGM — corrección de autenticación

**Fecha:** 2026-12-31  
**Rama:** `feature/mejoras-v2`

- `ui/auth.py`: se eliminó la interpolación de excepciones no reconocidas en mensajes visibles al usuario.
- `tests/test_auth.py`: se añadieron cuatro pruebas con `unittest`: credenciales incorrectas, correo no confirmado, error inesperado sin filtración del detalle y contraseña demasiado corta.
- `.github/workflows/tests.yml`: se añadió la ejecución de `test_auth.py` al pipeline de CI.
- **Commits:** `c04526060f4c20fb40ae4c1abd3068e22843b5b7` (corrección), `170ba065e2da66abedfe3568adf9868c4fc0e77c` (pruebas), `880e2349bd8afd8f7b22dbe6011f32c7bb200bf7` (CI).

**Estado de verificación:** el primer intento de CI falló en el paso nuevo porque el test importaba dependencias de interfaz sin aislarlas. Se corrigió `tests/test_auth.py` incorporando mocks compatibles con el patrón usado por la suite. El commit de esa corrección es `72553c006739702af6c8fdfc9b9b4d462d6ebd5e`. Todavía no aparece una ejecución de CI asociada a ese último commit; por tanto, la prueba sigue pendiente y no se declara superada.
