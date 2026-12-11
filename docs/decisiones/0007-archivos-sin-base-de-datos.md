# 0007. Archivos en DATA_DIR, sin base de datos

Fecha: 2026-11 · Estado: aceptada

## Contexto

Hay que guardar el archivo de boletines, la numeración de avisos y estadísticas. El volumen es chico
(unos 45 MB por año) y corre una sola instancia.

## Decisión

Todo se guarda como archivos en `DATA_DIR`: boletines finales (.json + .txt), `registro_avisos.json` y
CSV de estadísticas por año. Se escribe siempre con `core/disco.escribir()` (atómico). El borrador en
texto claro **nunca** se guarda (`almacen.NO_SE_GUARDA`).

## Alternativas consideradas

- Base de datos (SQLite, MySQL): más infraestructura sin necesidad (guía del SMN, 3: «si un CSV o
  JSON alcanza, no se agrega una base de datos»).

## Consecuencias

- Respaldar `DATA_DIR` es respaldar todo el estado.
- No se puede correr más de una instancia escribiendo en la misma carpeta.
