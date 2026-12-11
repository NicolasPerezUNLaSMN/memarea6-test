# 0010. navegae.htm / navegai.htm con el formato del sistema anterior

Fecha: 2026-12-11 · Estado: aceptada

## Contexto

El 10/12/2026 se cambió el formato de navegae/navegai a uno con secciones, negritas y tabulado. Eso
rompió un proceso que los lee (no se sabe cuál).

## Decisión

Se volvió al formato del sistema anterior (`html.formato: anterior` en `catalogo.yaml`), idéntico a
`tests/ejemplos/modelo_navega*_021200.htm`, con los `<p>` mal puestos.

## Alternativas consideradas

- Formato por secciones: más prolijo, pero rompe al que lo lee (sigue disponible, sin usar).

## Consecuencias

- No cambiar el formato sin saber qué proceso los lee. Averiguarlo es un pendiente.
