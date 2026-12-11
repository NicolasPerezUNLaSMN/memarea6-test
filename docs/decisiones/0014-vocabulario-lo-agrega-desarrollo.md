# 0014. Vocabulario: lo agrega el equipo de desarrollo

Fecha: 2026-11 · Estado: aceptada

## Contexto

Las formas de escribir y el vocabulario están en tablas de `reglas.py`, `catalogo.yaml` y
`palabras_habilitadas.yaml`.

## Decisión

Las formas nuevas las agrega el equipo de desarrollo, siempre con un test. Los pronosticadores solo
consultan la lista desde la app («Palabras habilitadas»).

## Alternativas consideradas

- Que los pronosticadores editen el vocabulario desde la app: sin tests, un cambio puede romper boletines.

## Consecuencias

- Un pedido de vocabulario nuevo pasa por un cambio en el repositorio (issue, test, PR).
