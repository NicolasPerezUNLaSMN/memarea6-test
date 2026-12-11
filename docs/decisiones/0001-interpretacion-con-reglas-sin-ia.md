# 0001. Interpretación del borrador con reglas, sin IA

Fecha: 2026-11 · Estado: aceptada

## Contexto

El pronosticador escribe el borrador en texto libre. Había que pasarlo a datos para armar los
boletines. Se probó con IA (Claude), que entiende bien, pero no es reproducible al 100 %, tiene costo
y depende de un servicio externo. Es un producto oficial.

## Decisión

Se interpreta con reglas (`core/reglas.py`) y el vocabulario de `catalogo.yaml`
(`INTERPRETE=reglas`, por defecto). El modo IA existe pero está apagado.
**El intérprete no inventa**: lo que no reconoce se omite y se informa como «duda».

## Alternativas consideradas

- IA como intérprete principal: no reproducible, costo, dependencia externa.
- Formulario estructurado obligatorio: cambia la forma de trabajar del pronosticador (ver 0002).

## Consecuencias

- Una forma nueva de escribir se agrega a las tablas de `reglas.py`, con un test.
- Coincide con la guía de desarrollo del SMN (3 y 16.1: reglas antes que IA).
