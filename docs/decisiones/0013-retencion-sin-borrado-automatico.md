# 0013. Retención: no se borra nada automáticamente

Fecha: 2026-12-11 · Estado: aceptada

## Contexto

La guía del SMN (13) pide una clase de retención por tipo de archivo y limpieza automática de lo que
vence.

## Decisión

Todo lo que guarda meMareaVI es producto oficial (boletines, mínimo 10 años), registro (CSV de
estadísticas, permanente) o estado (numeración). Ninguno se borra solo. No hay temporales que queden en
disco (la escritura atómica borra el temporal al terminar) y los logs los rota Docker. Detalle en
`docs/almacenamiento.md`.

## Alternativas consideradas

- Script de limpieza: no tendría nada que borrar.

## Consecuencias

- El volumen crece unos 45 MB por año: se revisa una vez por año.
- Pendiente opcional: comprimir los CSV de años cerrados.
