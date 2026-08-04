# Contrato de integración con Sistema TS

La aplicación móvil y el optimizador no deben consultar TS directamente. El
backend incorporará un adaptador de solo lectura que implemente
`RetailReadAdapter` y convierta los datos externos al modelo canónico.

## Información que se debe solicitar al proveedor

- Método de acceso: API, réplica o vistas SQL de solo lectura.
- Motor y versión de la base de datos.
- Diccionario de tablas, vistas, columnas y tipos.
- Zona horaria y formato de fechas.
- Identificador estable de sucursal.
- Identificador estable de producto/variante y relación con SKU, talle y código
  de barras.
- Movimientos que afectan el stock físico y momento en que quedan confirmados.
- Tratamiento de anulaciones, devoluciones y ventas corregidas.
- Límites de consulta y frecuencia permitida.
- Un extracto anonimizado de productos, stock, ventas y sucursales.

## Reglas del conector

1. Comenzar exclusivamente en modo lectura.
2. Nunca inferir una equivalencia ambigua de sucursal o producto.
3. Guardar cursor, fecha de origen y resultado de cada sincronización.
4. Repetir una sincronización no puede duplicar ventas ni stock.
5. Exponer productos y sucursales sin equivalencia para resolución manual.
6. Mantener Excel como contingencia operativa.
7. Comparar durante al menos dos ciclos el resultado TS contra el Excel antes
   de habilitar la automatización.

## Datos canónicos mínimos

### Productos

`external_id`, `sku`, `size`; se recomiendan `description`, `brand`,
`category`, `gender`, `size_system`, `discipline`, `group_1` y `group_2`.

### Stock

`branch_external_id`, `product_external_id`, `physical_stock`, `observed_at`.

### Ventas

`branch_external_id`, `product_external_id`, `sale_date`, `units`; se recomienda
`had_stock` para no interpretar falta de venta como falta de demanda.

La unión funcional seguirá siendo SKU + talle normalizado. Un color diferente
debe conservar un SKU diferente.
