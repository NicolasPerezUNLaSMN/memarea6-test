# 0002. Entrada libre: el pronosticador escribe como siempre

Fecha: 2026-11 · Estado: aceptada

## Contexto

El sistema anterior era un formulario PHP campo por campo. Los pronosticadores escriben su borrador
en Word con su redacción de siempre.

## Decisión

La entrada es el borrador en texto claro (Word, PDF, .txt o en pantalla). Lo resaltado en el Word
va al NAVTEX. El formulario quedó solo como «Ajuste fino» para corregir lo interpretado.

## Alternativas consideradas

- Mantener el formulario como entrada principal: lento y propenso a errores de tipeo.

## Consecuencias

- El intérprete tiene que reconocer muchas formas de escribir (tablas de `reglas.py`).
- Las dudas se muestran para que el pronosticador las revise antes de emitir.
