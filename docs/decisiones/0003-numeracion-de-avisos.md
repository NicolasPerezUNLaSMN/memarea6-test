# 0003. Numeración de avisos

Fecha: 2026-11 · Estado: aceptada

## Contexto

Los avisos de temporal se numeran en forma correlativa anual en el sistema anterior. Los avisos de olas
son nuevos en el boletín.

## Decisión

Temporal: correlativo anual, como el sistema viejo. Olas: serie propia («AVISO DE OLAS N»),
numerados solos por área. Las dos series vuelven a 1 el 1 de enero. Un aviso nuevo sin número toma el
siguiente; «actualizar N» conserva el número. El estado vive en `DATA_DIR/registro_avisos.json`.

## Alternativas consideradas

- Una sola serie para temporal y olas: mezcla avisos de distinta naturaleza.

## Consecuencias

- `registro_avisos.json` es **estado**: sin vencimiento y con respaldo obligatorio.
- Si el registro no se puede leer (ni su copia `.anterior`), la app se detiene en vez de numerar desde 0.
- El punto de partida se carga a mano desde la barra lateral («Numeración de avisos»).
