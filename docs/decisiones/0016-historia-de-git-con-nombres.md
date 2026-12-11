# 0016. Historia de git con borradores sin anonimizar

Fecha: 2026-12-10 · Estado: aceptada (transitoria)

## Contexto

Los borradores reales de `tests/borradores/` se anonimizaron el 10/12/2026, pero la historia de git
todavía tiene los originales con nombres de pronosticadores.

## Decisión

El repositorio sigue privado y con la historia como está.

## Alternativas consideradas

- Reescribir la historia: obliga a un push forzado y cambia todos los commits y etiquetas.
- Repositorio nuevo sin historia: más limpio, se pierde la evolución del código.

## Consecuencias

- La guía del SMN (4.7) no admite datos personales en el repositorio: al pasarlo a la organización del
  SMN conviene subir una copia sin esa historia (un solo commit desde la última versión).
