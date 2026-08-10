# Contrato de datos reales de TS

Este documento describe los campos observados en los reportes reales `Stock al 1 julio.xlsx` y `venta gonnet 27.07.xlsx`. El objetivo es adaptar el sistema a TS sin convertir el stock en una tabla cartesiana de productos, talles y sucursales.

## Identidad de producto

- `ARTÍCULO` / `id item`: entero positivo. Es el identificador interno más estable y debe conservarse como `source_item_id`.
- `CÓDIGO` / `codigo de barras`: texto alfanumérico de 2 a 21 caracteres. Es el SKU comercial.
- En las muestras reales existe una relación uno a uno entre ambos campos.
- `DESCRIPCION` nunca debe utilizarse como clave: puede repetirse y puede cambiar.
- El talle forma parte de la variante, no de la identidad base del producto.

## Maestro de producto y stock agregado

| Campo TS | Tipo | Semántica propuesta | Regla |
| --- | --- | --- | --- |
| `RUBRO` | catálogo | Categoría principal | `CALZADO`, `INDUMENTARIA`, `ACCESORIOS` |
| `S.RB` | catálogo | Segmento demográfico | Hombre, dama, niño, infante, unisex o varios |
| `DSPL` | catálogo abierto | Disciplina | No usar un enum cerrado; se observaron 37 valores |
| `G-1` | catálogo abierto | Subcategoría comercial | No usar un enum cerrado; se observaron 103 valores |
| `G-2` | catálogo abierto | Política/segmento comercial | Fuente principal para línea, outlet, consignación y campañas |
| `G-3` | catálogo abierto opcional | Temporada, exclusividad o campaña | Puede estar vacío; se observaron 100 valores |
| `LST` | catálogo abierto | Lista o política de precio | Minorista, Outlet y descuentos del 10% al 70% |
| `PVP` | decimal no negativo | Precio de venta | Admitir decimales; no usarlo como demanda |
| `DDUV` | entero no negativo | Días desde última venta | `999999` es un valor centinela y debe normalizarse a `null`/sin venta conocida |
| `MARCA` | catálogo abierto | Marca | No usar un enum cerrado; se observaron 204 valores |
| `CÓDIGO` | texto | SKU | Preservar ceros y caracteres; nunca convertir a número |
| `ARTÍCULO` | entero positivo | ID interno TS | Clave de integración preferida |
| `DESCRIPCION` | texto | Descripción comercial | El prefijo `%%%` es una señal secundaria de outlet |
| `Stk` | entero no negativo | Stock total empresa | Es agregado: no prueba existencia en un talle o sucursal concreta |
| `6` | entero con negativos, opcional | Campo no confirmado | No usar en decisiones hasta confirmar su significado en TS |

## Ventas por sucursal

| Campo TS | Tipo | Semántica propuesta | Regla |
| --- | --- | --- | --- |
| `sucursal` | catálogo | Sucursal de la operación | Resolver mediante alias del catálogo de sucursales |
| `disciplina` | catálogo abierto | Disciplina | Normalizar texto, no limitar valores |
| `rubro` | catálogo | Categoría | Quitar prefijos numéricos sólo para comparar, conservar el original |
| `codigo de barras` | texto | SKU | Clave comercial |
| `id item` | entero positivo | ID interno TS | Clave primaria de integración futura |
| `descripcion` | texto | Descripción | Detectar `%%%` como señal de outlet |
| `talles` | texto normalizado | Talle o presentación | Siempre almacenar como texto; acepta números, decimales, letras y `UNI` |
| `cantidad` | entero con signo | Unidades netas | Positivo=venta, negativo=devolución, cero=sin demanda |
| `importe` | decimal con signo | Importe neto | Validar coherencia de signo con cantidad; cantidad cero con importe indica ajuste comercial |

## Arquitectura de stock sin explosión de filas

El sistema debe separar dos fuentes:

1. **Maestro agregado**: una fila por `ARTÍCULO`. Contiene clasificación, precio, DDUV y stock total empresa. El archivo real actual entra aquí sin alteraciones estructurales.
2. **Disponibilidad operativa dispersa**: sólo posiciones con stock mayor a cero y sólo para productos candidatos al F8. Campos mínimos: `ARTÍCULO`, `TALLE`, `SUCURSAL`, `STOCK`.

No se deben crear filas para combinaciones con stock cero. La disponibilidad puede recibirse en cualquiera de estos formatos y normalizarse internamente:

- formato disperso: una fila por posición real con stock positivo;
- matriz: una fila por producto+talle y una columna por sucursal;
- consulta directa a TS filtrada por los artículos vendidos durante el período.

En V1.1 se cargan por separado:

- `POST /v2/excel-batches/{id}/catalog`: maestro agregado real de TS para identidad, clasificaciÃ³n, precios y alertas. Es opcional para generar el F8.
- `POST /v2/excel-batches/{id}/stock`: disponibilidad detallada dispersa o matricial. Es obligatoria para prometer movimientos.

## Flujo recomendado

1. Importar ventas y netear devoluciones.
2. Cruzar ventas con el maestro por `id item`; usar SKU como respaldo.
3. Calcular candidatos de reposición por producto+talle.
4. Consultar disponibilidad detallada únicamente para esos candidatos.
5. Distribuir sólo cuando exista origen, talle y cantidad confirmados.
6. Si sólo existe stock agregado, mostrar un análisis preliminar, pero no permitir distribuirlo como F8 definitivo.

7. Aceptar la revisiÃ³n completa del F8; cualquier alta, baja o cambio de cantidad invalida esa aceptaciÃ³n.
8. Habilitar la distribuciÃ³n solamente cuando la revisiÃ³n aceptada sea la vigente.

## Alertas derivadas de estos campos

- devoluciones neteadas y variantes con demanda final cero;
- cantidad cero con importe distinto de cero;
- producto vendido sin coincidencia en el maestro;
- `DDUV` alto con stock elevado: posible mercadería inmovilizada;
- `DDUV=999999`: sin venta conocida, no equivale a 999.999 días;
- producto marcado como outlet en `G-2` o descripción `%%%` dentro de una sucursal de línea;
- descuento alto o campaña comercial sin rotación;
- stock agregado insuficiente antes de buscar donantes;
- stock agregado suficiente, pero disponibilidad por talle aún no confirmada.
