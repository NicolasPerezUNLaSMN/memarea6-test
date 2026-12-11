# 0011. Marambio sigue con el sistema anterior

Fecha: 2026-12-10 · Estado: aceptada

## Contexto

La oficina de Marambio hace su propio pronóstico con el sistema anterior, que genera y sube
`pronostico_navegante_mapa2.html` a la misma carpeta de la web.

## Decisión

meMareaVI no genera ni envía `pronostico_navegante_mapa2.html` (lo pisaría). Que Marambio use meMareaVI
es a futuro y está documentado en `DESARROLLO.md` (sección 5).

## Alternativas consideradas

- Generarlo desde meMareaVI: no tiene el pronóstico de Marambio.

## Consecuencias

- El sistema anterior no se puede apagar mientras Marambio lo use.
- `test_mapa2_de_marambio_nunca_se_envia` impide agregarlo al envío.
