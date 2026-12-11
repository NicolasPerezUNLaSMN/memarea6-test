# 0015. Dónde corre

Fecha: 2026-12-10 · Estado: aceptada (transitoria)

## Contexto

No hay servidor del SMN asignado todavía.

## Decisión

Corre en una máquina personal del COP (`streamlit run` o Docker, datos en `./data`) y en Streamlit
Community Cloud solo para pruebas (repositorio personal, se actualiza con cada push; su `data/` se borra
en cada reinicio).

## Alternativas consideradas

- Servidor del SMN: no disponible todavía.

## Consecuencias

- Para N2/N3 hace falta infraestructura de DIT (docs/red-y-acceso.md, docs/runbook.md).
- La guía permite el despliegue temporal en Streamlit Cloud sin datos sensibles ni credenciales reales;
  el repositorio oficial tiene que estar en la organización del SMN.
