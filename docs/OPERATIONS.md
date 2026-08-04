# Operación V1.1

## Disponibilidad

- `/health/` verifica que el proceso HTTP esté vivo.
- `/health/ready` verifica además que la base de datos responda.
- Railway debe usar `/health/ready` para aceptar un despliegue.
- Cada respuesta incluye `X-Request-ID`; ese valor permite encontrar la
  solicitud correspondiente en los logs.

## Backup

Configurar un backup diario de PostgreSQL con retención mínima de 30 días. No
se considera comprobado hasta restaurar una copia en una base separada y
verificar usuarios, lotes, recomendaciones, transferencias y auditoría.

Antes de una migración o un piloto real:

1. Generar un backup manual.
2. Registrar fecha, tamaño y responsable.
3. Ejecutar la migración.
4. Verificar `/health/ready` y un inicio de sesión.
5. No eliminar la copia previa hasta cerrar la validación.

Nunca se debe probar una restauración sobrescribiendo directamente producción.

## Incidente

1. Copiar el `X-Request-ID` mostrado por el cliente o por los logs.
2. Registrar usuario, rol, pantalla, lote y hora aproximada.
3. No volver a distribuir un F8 para “probar”; la operación es idempotente,
   pero el incidente debe conservar su evidencia.
4. Si la base no responde, detener cargas y movimientos hasta recuperar
   `/health/ready`.
