# 0009. Ingreso con cuenta: opcional

Fecha: 2026-12-10 · Estado: aceptada (a revisar con DPS)

## Contexto

La app tiene ingreso con Microsoft o Google (`core/acceso.py`), activo solo si hay
`.streamlit/secrets.toml`. Cada boletín archivado guarda quién lo generó si se ingresó con cuenta.

## Decisión

El ingreso obligatorio y un registro de actividad (quién generó, retocó o descargó) no son requisito por
ahora: quedan como opcionales a evaluar.

## Alternativas consideradas

- Ingreso obligatorio desde ya: no hay servidor ni proveedor de identidad definido todavía.

## Consecuencias

- **Conflicto con la guía de desarrollo del SMN (8.9)**: para una herramienta que emite productos oficiales
  pide ingreso con cuenta propia, roles y registro de quién hizo cada acción. Para pasar a N2/N3 hay que
  activarlo o pedir una excepción a DPS.
