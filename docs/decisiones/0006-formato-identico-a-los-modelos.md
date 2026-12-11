# 0006. Formato idéntico a los modelos finales

Fecha: 2026-12-02 · Estado: aceptada

## Contexto

Los boletines los transmite otro programa que depende del formato exacto: encabezados, renglones en
blanco, espacios (también al final de renglón), separadores y nombres de zonas.

## Decisión

El formato es idéntico a los modelos finales revisados del 30/11/2026 12 UTC y del 02/12/2026 00 UTC
(`tests/ejemplos/modelo_WWST0*`). Si un modelo final contradice una decisión anterior, manda el modelo.
Diferencias pedidas: el renglón del SHN incluye las olas (04/12/2026) y en la parte 2 los hielos van
después de los sistemas (10/12/2026). Los errores de contenido del sistema viejo siguen corregidos.

## Alternativas consideradas

- Mejorar el formato: rompería el programa que transmite.

## Consecuencias

- `test_modelo_301200.py` y `test_modelo_020000.py` controlan el formato carácter por carácter.
- Cambiar un formato de salida es un cambio MAYOR de versión y hay que avisar a quien lo consume.
