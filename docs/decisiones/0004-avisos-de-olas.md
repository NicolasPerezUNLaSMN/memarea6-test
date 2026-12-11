# 0004. Avisos de olas: solo las líneas WARNING

Fecha: 2026-11 · Estado: aceptada

## Contexto

El archivo de olas (BOL_METAREA_VI_ING) trae pronóstico y avisos para áreas y subáreas.

## Decisión

Se usan solo las líneas WARNING. Áreas A–G del archivo = Mar del Plata, Bahía Blanca, Península
Valdés, Golfo San Jorge, Patagonia Sur, Fin del Mundo, Malvinas (mapa de referencia del SMN). Zona 1–5,
Weddell y Bellingshausen son subáreas antárticas fuera del boletín (destildadas por defecto).

## Alternativas consideradas

- Pasar todo el archivo: demasiado largo y con áreas fuera del boletín.

## Consecuencias

- La redacción de los avisos de olas queda marcada `REVISAR` en el catálogo hasta que la valide pronóstico.
