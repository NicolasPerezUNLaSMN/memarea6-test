# meMareaVI — Almacenamiento, retención y capacidad

Guía de desarrollo del SMN, secciones 12 a 14. Fecha del cálculo: 11/12/2026.
Próxima revisión: al mes de estar en producción (con tamaños medidos en
operación) y después una vez por año.

## 1. Supuestos

- 2 corridas por día (00 y 12 UTC): **730 corridas por año**. Una
  regeneración de la misma corrida **reemplaza** sus archivos (no suma).
- Tamaños **medidos** sobre las 8 corridas archivadas de prueba
  (26/11 al 11/12/2026); ver [ficha de entradas y salidas](entradas-salidas.md).
  Son de diciembre: en invierno hay más avisos y zonas divididas, por lo que se
  usa el máximo medido como tamaño de cálculo y el margen de 1,3.
- Unidades decimales (1 MB = 1000 KB).
- Volumen: `DATA_DIR` (`/data` en el contenedor, `./data` en la máquina).
  Ubicación física: **a acordar con DIT** (hoy, el disco de la máquina del COP).

## 2. Cálculo

| Tipo (ficha E/S) | Clase de retención | Tamaño por corrida (máx. medido) | Volumen diario (× 2) | Retención | Ocupación al año 1 |
| --- | --- | --- | --- | --- | --- |
| Datos del boletín `.json` (S5) | Producto oficial | 36,6 KB | 73 KB | ≥ 10 años | 26,7 MB (crece) |
| Textos `.txt` (S1–S4) | Producto oficial | 6,7 + 6,4 + 1,4 + 13,1 = 27,6 KB | 55 KB | ≥ 10 años | 20,1 MB (crece) |
| Estadísticas `.csv` (S7, S8) | Registro | 1,2 + 6,8 = 8,0 KB | 16 KB | Permanente | 5,8 MB (crece) |
| Numeración `registro_avisos.json` + `.anterior` (S6) | Estado | ~1 KB × 2 copias | 4 KB | Sin vencimiento | 1,5 MB (crece) |
| Páginas web, mapas, simulacro, copia (S9–S15) | — | no se guardan | 0 | — | 0 |
| Temporales de la escritura atómica | Temporal | se borran al terminar cada escritura | 0 | — | 0 |
| Logs del contenedor (S16) | Logs | — | < 0,1 MB | Rotación de Docker: 3 × 10 MB | ≤ 30 MB (tope fijo) |
| **Total** | | **~73 KB** | **~148 KB** | | **~54 MB + 30 MB de logs** |

Fórmulas (guía, 12.2): volumen diario `V = T × N`; lo permanente crece
`V × 365` por año; capacidad a pedir `m × (temporales + permanentes × años)`
con margen `m = 1,3` y sin compresión (`k = 1`).

- **Crece sin límite** (define la proyección): boletines, textos, CSV y
  numeración, unos **54 MB por año**.
- **Estable**: logs, tope de 30 MB.

## 3. Proyección de capacidad

| Momento | Datos (crecen) | Logs (tope) | Total proyectado | Con margen 1,3 |
| --- | --- | --- | --- | --- |
| Mes 1 | 4,5 MB | 30 MB | 35 MB | 45 MB |
| Mes 3 | 13,5 MB | 30 MB | 44 MB | 57 MB |
| Mes 6 | 27 MB | 30 MB | 57 MB | 74 MB |
| Año 1 | 54 MB | 30 MB | 84 MB | 109 MB |
| Año 2 | 108 MB | 30 MB | 138 MB | 179 MB |
| Año 3 | 162 MB | 30 MB | 192 MB | 250 MB |
| Año 10 | 540 MB | 30 MB | 570 MB | 741 MB |

**Espacio a pedir a DIT: 1 GB** para `DATA_DIR` (cubre más de 10 años con
margen), más la imagen de Docker (~0,6 GB, la maneja DIT con el registro de
imágenes). El respaldo se calcula aparte (lo suma DIT según su política; es
la misma cifra por copia).

Conclusión: el sistema es trivial en espacio. El cálculo deja escrito qué se
guarda y por cuánto tiempo.

## 4. Retención y borrado

| Clase | Qué incluye en meMareaVI | Plazo | Tratamiento |
| --- | --- | --- | --- |
| Producto oficial | `data/boletines/` (`.json` y `.txt`) | Mínimo 10 años, o lo que defina la normativa de archivo del SMN y la OMM | **Nunca se borra automáticamente.** Respaldo diario. Lo de más de un año, si hace falta, se mueve a almacenamiento de archivo acordado con DIT |
| Registro | `data/estadisticas/*.csv` | Permanente | Ya rota por año (`avisos_2026.csv`, `pronosticos_2026.csv`). Pendiente opcional: comprimir los años cerrados |
| Estado | `data/registro_avisos.json` y `.anterior` | Sin vencimiento | Respaldo obligatorio; nunca se borra ([decisión 0003](decisiones/0003-numeracion-de-avisos.md)) |
| Temporal | Archivo temporal de `core/disco.escribir()` | Segundos | Se renombra o se borra al terminar la escritura |
| Logs | Salida estándar del contenedor | Tope de 30 MB | `logging` del compose: `max-size: 10m`, `max-file: 3` |
| No se guarda | Borrador del pronosticador, páginas web, mapas, simulacro, copia de seguridad | — | Se arman al pedirlos |

**No hay script de limpieza** porque no hay nada que venza: todo lo que se
guarda es producto oficial, registro o estado
([decisión 0013](decisiones/0013-retencion-sin-borrado-automatico.md)). Si en
el futuro se agrega algo temporal o intermedio (por ejemplo, el registro de
envíos por FTP), hay que asignarle una clase y, si vence, agregar la limpieza
automática con `--dry-run` (anexo A.7 de la guía).

## 5. Seguimiento

Medir una vez por año (o antes de agregar un producto nuevo) con
`du -sh data/*` y completar:

| Mes | Proyectado (MB) | Real (MB) | Desvío | % del asignado (1 GB) | Observaciones |
| --- | --- | --- | --- | --- | --- |
| 2026-12 | — | 0,5 | — | 0,05 % | 8 corridas de prueba, máquina del COP |

Un desvío de más del 20 % se explica y, si corresponde, se rehace el cálculo.
