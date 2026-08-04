# Retail Intelligence Backend V2

La V2 agrega autenticación, roles, catálogo de sucursales, modelo canónico
`SKU + talle`, reglas versionadas, cargas por Excel, asignación determinista y
ciclo auditable de transferencias. La conexión real con Sistema TS queda
detrás de un adaptador futuro.

## Puesta en marcha local

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

Requiere Python 3.12. No se debe reutilizar el directorio `venv` antiguo,
porque contiene rutas absolutas de otra computadora.

Antes del primer inicio se deben cambiar `AUTH_SECRET`, `OWNER_EMAIL` y
`OWNER_PASSWORD`. El propietario se crea automáticamente solo cuando todavía
no existe otro `SYSTEM_OWNER`.

Para producción se recomienda PostgreSQL:

```text
DATABASE_URL=postgresql://usuario:contraseña@host/base
```

El backend normaliza automáticamente las variantes `postgres://` y
`postgresql://` para usar el driver Psycopg 3.

## Roles

- `SYSTEM_OWNER`: propietario protegido. Es el único que crea administradores.
- `COMPANY_ADMIN`: operación global; crea encargados y usuarios de depósito.
  Puede desactivar usuarios operativos, nunca administradores ni al
  propietario.
- `BRANCH_MANAGER`: carga ventas de su propia sucursal, ve sus transferencias,
  puede rechazar antes del despacho y confirmar recepción.
- `WAREHOUSE`: aprueba, modifica cantidades, prepara y despacha
  transferencias.

Solo propietario y administradores crean lotes, cargan el stock consolidado,
ejecutan el análisis y descargan el F8 global. Los endpoints anteriores a V2
quedan restringidos a esos mismos roles.

## Catálogo operativo

El arranque inicial registra 22 ubicaciones:

- 13 Mateu.
- 4 Aurelius.
- 3 Adidas.
- Depósito.
- Ecommerce.

Se guardan grupo, tipo, disciplina, canal, días de trabajo, capacidad kids,
condición outlet y peso de demanda. Calle 8 es exclusiva kids; Gonnet trabaja
los siete días, tiene un departamento kids completo y un peso de demanda
superior; Calle 12 también tiene un peso alto. Ecommerce se modela como canal
online de siete días y Depósito como ubicación sin ventas.

El catálogo base se aplica una sola vez por versión. Los cambios posteriores
hechos por administración no se pisan en cada reinicio.

## Dos modos de carga por Excel

### Distribuido

1. Propietario o administrador crea un lote con período.
2. Cada encargado carga las ventas de su sucursal.
3. El administrador carga una foto consolidada del stock.
4. Cuando no falta ninguna sucursal, el lote queda `READY`.
5. El administrador ejecuta el análisis y revisa el F8.
6. Al distribuirlo se crean las transferencias y se avisa únicamente a los
   encargados que deben preparar mercadería.

Por defecto se esperan todas las sucursales de venta activas. La API también
permite indicar un subconjunto para pilotos.

### Centralizado

1. Propietario o administrador crea el lote.
2. Carga un único Excel de ventas con todas las sucursales.
3. Carga la foto consolidada del stock.
4. Ejecuta el análisis y revisa el F8.
5. Decide cuándo distribuirlo y crear los movimientos.

Cada archivo se identifica por SHA-256, usuario, fecha, alcance y cantidad de
filas. Repetir una carga reemplaza únicamente ese alcance e invalida el
análisis anterior. Después de distribuir un F8, sus archivos quedan cerrados
para impedir que las transferencias pierdan trazabilidad.

El período siempre forma parte del lote. Si `enforce_sales_period=true`, el
archivo de ventas debe incluir `PERIODO_DESDE` y `PERIODO_HASTA` en todas las
filas y ambas fechas deben coincidir exactamente con lo solicitado. Las
plantillas ya incluyen esas columnas.

### Plantillas

Se incluyen tres libros con listas desplegables y ejemplos:

- `data/templates/v2/Plantilla_Ventas_Sucursal.xlsx`
- `data/templates/v2/Plantilla_Ventas_Consolidada.xlsx`
- `data/templates/v2/Plantilla_Stock_Empresa.xlsx`

También se descargan desde la pantalla Reposición de iOS. Un encargado puede
obtener la plantilla de ventas de sucursal; propietario y administrador
pueden obtener las tres.

El importador también acepta los encabezados actuales:

- Ventas: `SUCURSAL`, `GENERO`, `CATEGORIA`, `COD_BARRA`,
  `CANT_VENDIDA` o columnas `Dia 1...Dia 7`/`1...7`, `TALLE`, `MARCA`,
  `SISTEMA_TALLE`, `DISCIPLINA`, `GRUPO_1` y `GRUPO_2`.
- Stock: `SUCURSAL`, `GENERO`, `CATEGORIA`, `COD_BARRA`, `Talle`,
  `Cantidad`, `MARCA`, `SISTEMA_TALLE`, `DISCIPLINA`, `Grupo 1`
  y `Grupo 2`.

`Grupo 1` y `Grupo 2` son opcionales. Valores como `Producto Outlet`,
`Outlet` o `%%%` identifican producto outlet; valores que contienen `Línea`
identifican producto de línea. Otras etiquetas de `Grupo 2` —por ejemplo
porcentajes, `3x2` o `2x2`— se conservan para análisis y filtros, pero no
cambian la asignación actual.

Solo se normaliza el talle. Un color distinto debe tener otro SKU.
`SISTEMA_TALLE` acepta `AR`, `UK`, `US`, `EU`, `ALPHA`, `AGE` y `OTHER`;
también conserva una escala nueva sin bloquear la carga. Si falta, se infieren
casos conocidos y el tipo general. No se convierten talles entre escalas:
las transferencias siempre comparan el mismo `SKU + talle` normalizado.
La normalización entiende medios talles, números sin límites prefijados,
talles alfabéticos extensibles (`4XL` equivale a `XXXXL`) y conserva valores
desconocidos para que una curva futura no rompa el proceso.

## Cálculo de reposición

- La demanda diaria usa `DIAS_CON_STOCK` cuando está disponible. Si no, usa
  los días operativos reales del período.
- El stock objetivo cubre siete días y aplica el peso de demanda de la
  sucursal.
- Depósito se consume primero y puede quedar en cero.
- Una sucursal donante conserva una unidad solamente si su demanda diaria es
  menor a 0,5 y su demanda esperada a tres días no supera una unidad.
- En los demás casos conserva dos unidades.
- La escasez se reparte de forma determinista y equitativa.
- Una sucursal puede donar a cualquier otra si comparte el mismo
  `SKU + talle`: la venta en destino acredita que trabaja el producto y el
  stock en origen acredita que puede donarlo.
- Los outlets pueden recibir productos de línea y outlet. Una sucursal de
  línea no recibe un producto marcado explícitamente como outlet.
- Cuando faltan `Grupo 1/2`, un SKU con diez unidades físicas o menos dentro
  de un outlet queda señalado como `OUTLET_CANDIDATE`, pero no se bloquea
  automáticamente para evitar falsos positivos.
- Se bloquea durante hasta siete días la devolución inmediata del mismo
  `SKU + talle`.

El Excel final contiene:

- `F8`: formato operativo.
- `CURVA_TALLES`: matriz dinámica que agrega automáticamente cada talle
  observado y lo ordena sin depender de las seis curvas históricas.
- `ANALISIS`: necesidad, objetivo, asignación y faltante.
- `LOGISTICA`: retiro y entrega estimados para fletes lunes, miércoles y
  viernes.
- `RESUMEN`: indicadores del lote.

`COMPLETED` en una transferencia significa que la mercadería llegó a destino.
`fulfillment_status=COMPLETE` significa que la necesidad calculada quedó
totalmente cubierta; son conceptos distintos.

## API principal

- `POST /auth/login`
- `POST /auth/refresh`
- `POST /auth/logout`
- `GET /auth/me`
- `GET|POST /v2/users`
- `GET|POST /v2/branches`
- `GET|PUT /v2/rules`
- `POST /v2/optimizer/preview`
- `POST /v2/optimizer/run`
- `GET|POST /v2/transfers`
- `GET|POST /v2/excel-batches`
- `GET /v2/excel-batches/templates/{sales-branch|sales-centralized|stock}`
- `POST /v2/excel-batches/{id}/sales`
- `POST /v2/excel-batches/{id}/stock`
- `POST /v2/excel-batches/{id}/analyze`
- `POST /v2/excel-batches/{id}/distribute`
- `GET /v2/excel-batches/{id}/f8.xlsx`
- `GET /v2/notifications`
- `GET /v2/notifications/unread-count`
- `PUT /v2/notifications/{id}/read`
- `PUT /v2/notifications/read-all`

La documentación interactiva queda disponible en `/docs`.

La preparación operativa adicional se documenta en:

- `docs/PILOT_V1_1.md`
- `docs/OPERATIONS.md`
- `docs/TS_INTEGRATION_CONTRACT.md`

## Despliegue

El `Dockerfile` ejecuta primero `alembic upgrade head` y después inicia
Uvicorn. `railway.json` configura el build por Docker y el health check.

En Railway:

1. Crear el servicio desde el repositorio y elegir `backend` como raíz si el
   repositorio es monorepo.
2. Agregar PostgreSQL.
3. Configurar `AUTH_SECRET`, las variables `OWNER_*` y
   `ENABLE_REPORT_SCHEDULER=false`.
4. Generar el dominio público.

El mismo `Dockerfile` puede desplegarse en Koyeb como alternativa de prueba,
con una base PostgreSQL y las mismas variables. Los datos importantes viven en
PostgreSQL; no se depende del disco efímero del contenedor.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Las pruebas verifican catálogo, permisos, prioridad de Depósito, reserva
adaptativa, equidad bajo escasez, anti ping-pong, carga distribuida,
carga consolidada, compatibilidad de plantillas, exportación F8 y ciclo de
transferencias. También cubren la validación opcional de período, distribución
idempotente y aislamiento de notificaciones por usuario.

## Integración futura con TS

La app iOS y el motor nunca deben conectarse directamente a TS. El conector
futuro debe leer con un usuario de solo lectura y poblar:

- `v2_product_variants`
- `v2_inventory_positions`
- `v2_daily_sales`

El modo Excel y el modo TS convergen en esas mismas estructuras conceptuales,
por lo que el motor y el flujo de transferencias no necesitan reescribirse.
