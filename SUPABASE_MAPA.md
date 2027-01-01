# Mapa de datos: Estratega Pro + Supabase

## Instancia Supabase verificada

La revisión directa del 1 de enero de 2027 se realizó contra el proyecto:

- Proyecto: `estratega pro`
- Project ref: `epzgebpipxwdrsqzrjog`
- Estado: `ACTIVE_HEALTHY`
- Motor: PostgreSQL 17.11
- Región: `us-west-2`

**Resultado después de sincronizar las correcciones EGM 360°:**

- 16 tablas base en `public`; las 16 tienen Row Level Security (RLS) habilitado.
- Ninguna de las 16 tablas concede permiso de lectura a `anon`.
- `seguimiento_kpi` existe y tiene cuatro políticas: SELECT, INSERT, UPDATE y DELETE.
- La RPC `reemplazar_filas_empresa_seguro` está instalada con `SECURITY INVOKER`, conserva RLS y admite `matrices`, `foda_cruzado`, `matriz_marketing` y `estrategias_generadas`.
- La RPC inserta cada registro usando las columnas que llegan en su JSON. Así conserva valores explícitos (por ejemplo, `rating`, `weight_percent`, `valor` y `total`) y permite que PostgreSQL aplique sus `DEFAULT` cuando una propiedad no se envía.
- Los índices de las claves foráneas de `director_historial.usuario_id` y `seguimiento_kpi.updated_by` están creados.
- Se realizó una prueba transaccional con rol `authenticated`: se comprobaron los valores MADE/MADI, una estrategia y una medición KPI. La transacción terminó con `ROLLBACK` y una consulta posterior confirmó que no quedaron filas de prueba.

El inventario posterior a la prueba confirmó que los datos preexistentes se conservaron: 2 empresas, 55 matrices, 556 registros FODA cruzado, 76 filas de marketing, 12 estrategias generadas, 60 actividades y 4 registros del historial del Director Virtual. La nueva tabla KPI comienza vacía, como corresponde; no se inventaron mediciones.

## Tablas utilizadas directamente por la aplicación

| Tabla | Información que guarda | Operaciones |
|---|---|---|
| `empresas` | Perfil, propietario, giro, misión, visión, valores, objetivos, políticas, análisis, logo, organigrama y posicionamiento. | Crear, consultar, actualizar y eliminar mediante operación segura. |
| `empresas_compartidas` | Usuarios invitados y permisos `lector` o `editor`. | Consultar, compartir, actualizar permisos y revocar acceso. |
| `matriz_marketing` | Filas MADE/MADI: variables, factores, producto, precio, plaza, promoción y valores ponderados. | Consultar y reemplazar filas mediante RPC transaccional. |
| `matrices` | Matriz PEST: categorías, factores, tipo FODA, puntaje, importancia y valor ponderado. | Consultar y reemplazar filas PEST mediante RPC transaccional. |
| `foda_cruzado` | Cuadrantes FO/FA/DO/DA, factores cruzados e impacto. | Consultar y reemplazar mediante RPC transaccional. |
| `estrategias_generadas` | Estrategias, cuadrantes, importancia, actividades y plan asignado. | Consultar y reemplazar mediante RPC transaccional. |
| `operativizacion` | Actividades, plazos, responsables, costos e importancia. | Consultar y reemplazar mediante RPC transaccional. |
| `perdida_ganancia` | Ingresos, costos, gastos, impuestos y resultados. | Consultar y guardar con verificación de lectura posterior. |
| `proyeccion_financiera` | Proyección por año de ingresos, costos y utilidad neta. | Consultar y guardar con análisis costo-beneficio en RPC. |
| `analisis_costo_beneficio` | Inversión, VPN, relación costo-beneficio, payback, unidades y tasas. | Consultar y guardar en la misma transacción que las proyecciones. |
| `seguimiento_kpi` | Mediciones actuales del CMI, límites LI/LC/LS, sentido, fórmula y frecuencia. | Consultar y guardar mediante upsert con verificación posterior. |
| `director_historial` | Hallazgos y seguimiento privado del Director Virtual. | Consultar, registrar y actualizar estado. |

## Tablas existentes que no se usan directamente en el flujo principal actual

- `foda`
- `pest`
- `estrategias`
- `consultores`

No eliminar estas tablas sin revisar primero si contienen datos o si alguna versión anterior de la aplicación las utiliza.

## Modelo de seguridad

Las tablas expuestas del esquema `public` tienen RLS habilitado. Las políticas de empresa comprueban acceso a través de funciones del esquema privado:

- `private.can_access_company(empresa_id)`: permite al propietario y a usuarios con acceso compartido consultar.
- `private.can_edit_company(empresa_id)`: permite modificar al propietario y a usuarios compartidos con permiso `editor`.
- El permiso `lector` no concede escritura.
- `anon` no tiene permisos de lectura en las tablas públicas revisadas.
- Las operaciones de reemplazo usan `SECURITY INVOKER`; no se eleva privilegio para omitir RLS.

La verificación incluyó las definiciones SQL de las funciones y las políticas. No sustituyó una prueba de aceptación con tres cuentas reales separadas (propietario, editor y lector); esa validación de extremo a extremo sigue pendiente.

## Scripts SQL y orden de referencia

1. `sql/01_rls_y_seguridad.sql` — funciones privadas, permisos y políticas RLS base.
2. `sql/02_integridad_financiera.sql` — restricciones e integridad de operaciones financieras.
3. `sql/03_operaciones_atomicas.sql` — reemplazos transaccionales para PEST, FODA, MADE/MADI y estrategias. La versión corregida conserva campos enviados y defaults.
4. `sql/04_performance_indexes.sql` — índices de claves foráneas y consultas por empresa/usuario.
5. `sql/05_director_historial.sql` — historial privado del Director Virtual.
6. `sql/06_seguimiento_kpi.sql` — tabla KPI, restricciones, índices y políticas RLS.

La aplicación no ejecuta migraciones automáticamente. La migración aplicada directamente a la instancia para sincronizar las correcciones EGM 360° se registró como:

- `20270101185532 egm360_atomic_insert_fix_kpi_tracking_and_fk_index`
- `20270101185604 index_seguimiento_kpi_updated_by`

## Configuración de la aplicación

1. Copiar `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml`.
2. Configurar `supabase_url` y `supabase_key` con la URL y la clave Publishable del mismo proyecto Supabase.
3. Añadir la clave de Gemini solo si se van a utilizar funciones de IA.
4. Instalar con `pip install -r requirements.txt`.
5. Ejecutar `streamlit run app.py`.

Nunca colocar una clave `service_role` o `sb_secret_...` en el cliente público, en variables expuestas o en el repositorio. La clave privada no debe llegar al navegador ni a código distribuido.

## Hallazgos que siguen pendientes

1. **Protección contra contraseñas filtradas:** Supabase Auth todavía reporta `Leaked Password Protection Disabled`. La organización propietaria del proyecto está en el plan Free. Según la documentación de Supabase, esta función está disponible en Pro y superiores; por tanto, no puede habilitarse desde SQL ni desde los ajustes del Dashboard mientras se mantenga el plan Free. Para activarla se necesitaría cambiar a un plan elegible y habilitarla en Authentication → configuración de contraseñas. Consulta la [documentación de seguridad de contraseñas de Supabase](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection).
2. **Pruebas con cuentas reales:** todavía falta validar el flujo completo con usuarios independientes propietario/editor/lector, incluyendo intentos explícitos de escritura como lector y acceso cruzado entre empresas.
3. **Conexión del despliegue:** falta cotejar que el secreto `supabase_url` del despliegue Streamlit apunta exactamente a este project ref.
4. **Interfaz y despliegue:** la verificación SQL no certifica el comportamiento visual, las exportaciones, ni los flujos E2E del sitio desplegado.
5. **Índices informativos:** Supabase todavía muestra índices sin uso registrado. Es una advertencia de rendimiento, no una prueba de error; no se eliminan automáticamente porque podrían servir a consultas menos frecuentes.

## Nota de integridad

Las pruebas de inserción se realizaron dentro de una transacción que terminó con `ROLLBACK`. La consulta posterior confirmó cero registros de prueba. Los datos de producción existentes no se actualizaron, eliminaron ni migraron durante la verificación.
