# meMareaVI — Ficha de entradas y salidas

Todo lo que la app lee o escribe (guía de desarrollo del SMN, sección 11).
Base del [cálculo de almacenamiento](almacenamiento.md).

- **Tamaños medidos** el 11/12/2026 sobre las 8 corridas archivadas de prueba
  (26/11 al 11/12/2026) y los borradores reales de `tests/borradores/`.
  Volver a medir al mes de estar en producción (sección 11.3 de la guía):
  `ls -l data/boletines data/estadisticas`.
- **Frecuencia**: 2 corridas por día, 00 y 12 UTC. Cada corrida se genera una
  vez (más alguna regeneración si se corrige). Horario exacto de emisión:
  REVISAR con pronóstico.
- **Fechas**: todas en UTC. En los nombres, `AAAAMMDD_HHZ` es el día y la
  corrida; `DDHHMM` es día, hora y minuto del encabezado (corrida de 00 =
  `DD0000` del día del pronóstico; los modelos viejos usaban `DD-1 2359`).

## Entradas

| ID | Nombre | Tipo | Formato y codificación | Origen | Patrón de nombre | Frecuencia | Tamaño típico / máximo | Estructura | Ejemplo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | Borrador del pronóstico | Archivo subido o texto en pantalla | Word `.docx` (lo **resaltado** va al NAVTEX), PDF con texto, `.txt` (UTF-8, o latin-1/cp1252 si no lo es) | El pronosticador de turno, con su redacción de siempre. Hay un template de Word en la app | Libre (p. ej. `navegante_24-7.docx`) | 2 por día | 30–380 KB (Word con imágenes); límite de subida **5 MB** (`.streamlit/config.toml`) | Partes 1 a 3 del boletín en texto libre; el intérprete reconoce las formas de `core/reglas.py` | `tests/borradores/*.docx`, `*.pdf` |
| E2 | Informe de hielos | Archivo subido o pegado | `.txt`, castellano + inglés | Servicio de Hidrografía Naval (SHN) | `NAVAREAVI_AAAAMMDD_SMN.txt` | Cuando lo emite el SHN (no todos los días) | 2–5 KB (REVISAR: medir) | Bloques en castellano e inglés; se copian tal cual | — |
| E3 | Archivo de olas | Archivo subido o pegado | `.txt`, inglés | SHN / modelo de olas | `BOL_METAREA_VI_ING…txt` | 2 por día | 3–10 KB (REVISAR: medir) | Solo se usan las líneas `WARNING:` por área A–G ([decisión 0004](decisiones/0004-avisos-de-olas.md)) | — |
| E4 | Datos de un boletín (`.json`) | Archivo subido | JSON UTF-8 | Descargado antes desde la app («Abrir datos .json») | `AAAAMMDD_HHZ.json` | Ocasional | 27–37 KB | El boletín como datos ([arquitectura](arquitectura.md#4-el-boletín-como-datos)) | `data/boletines/*.json` |
| E5 | Configuración | Archivos del repositorio y variables de entorno | YAML UTF-8; `.env` | Equipo de desarrollo | `app/config/catalogo.yaml`, `envio.yaml`, `palabras_habilitadas.yaml`; `.env` ([`.env.example`](../.env.example)) | Al cambiar | `catalogo.yaml` ~100 KB | Vocabulario, traducciones, zonas, mapa; destinos FTP | — |

Toda entrada se valida antes de procesarse: tipo de archivo
(`st.file_uploader(type=…)`), tamaño máximo (5 MB) y lectura
(`interpretar.ArchivoIlegible` si no se puede leer). Lo que el intérprete no
reconoce se muestra como «duda», no se inventa.

## Salidas

### Guardadas en `DATA_DIR` (volumen `/data`)

| ID | Nombre | Tipo | Formato y codificación | Destino | Patrón de nombre | Frecuencia | Tamaño típico / máximo | Estructura | Retención |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | Boletín WWST01 (castellano) | Archivo | Texto plano, `TXT_ENCODING` (UTF-8 por defecto), fin de línea `TXT_NEWLINE` (LF) | `data/boletines/`; descarga; FTP a WIS e INTRAMET (S10) | `AAAAMMDD_HHZ_WWST01_SABM_DDHHMM.txt` | 2 por día | 5,1 / 6,7 KB | Encabezado, avisos, sinopsis (parte 2), pronóstico por zona (parte 3), hielos; idéntico a los modelos ([0006](decisiones/0006-formato-identico-a-los-modelos.md)) | Producto oficial |
| S2 | Boletín WWST02 (inglés) | Archivo | Ídem | Ídem | `…_WWST02_SABM_DDHHMM.txt` | 2 por día | 4,8 / 6,4 KB | Ídem en inglés | Producto oficial |
| S3 | Boletín WWST03 (NAVTEX) | Archivo | Ídem, inglés, sin cortes de renglón | Ídem | `…_WWST03_SABM_DDHHMM.txt` | 2 por día | 1,1 / 1,4 KB | Avisos y lo marcado para NAVTEX | Producto oficial |
| S4 | WWST01 + WWST02 | Archivo | Ídem | Descarga «Ambos» | `…_WWST_SABM_DDHHMM_ES_EN.txt` | 2 por día | 9,9 / 13,1 KB | S1 seguido de S2 | Producto oficial |
| S5 | Datos del boletín | Archivo | JSON UTF-8 | `data/boletines/` (para reabrirlo y armar el envío) | `AAAAMMDD_HHZ.json` | 2 por día | 31,6 / 36,6 KB | [El boletín como datos](arquitectura.md#4-el-boletín-como-datos), más `autor`, `guardado` (UTC) y `version_app` | Producto oficial |
| S6 | Numeración de avisos | Archivo | JSON UTF-8 | `data/registro_avisos.json` (+ `.anterior`, copia de la versión previa) | fijo | Se reescribe en cada corrida | ~1 KB por corrida (no se poda: ~0,7 MB por año) | Último número por serie, vigentes y lo emitido en cada corrida | Estado |
| S7 | Estadísticas de avisos | Archivo | CSV, separador «;», UTF-8 con BOM (se abre con Excel) | `data/estadisticas/` → pestaña «Estadísticas» | `avisos_AAAA.csv` | Una o más filas por corrida | ~1,2 KB por corrida | Una fila por aviso de temporal y de olas: corrida, emisión y validez UTC, serie, número, estado, causa, fuerza (Beaufort), dirección, ráfagas, zonas… | Registro |
| S8 | Estadísticas de pronósticos | Archivo | Ídem | Ídem | `pronosticos_AAAA.csv` | ~20 filas por corrida | ~6,8 KB por corrida | Una fila por zona o parte de zona: viento (fuerza mín./máx.), ráfagas, fenómenos, visibilidad | Registro |

### Generadas al pedirlas (no se guardan)

| ID | Nombre | Formato | Destino | Nombre | Tamaño típico / máximo |
| --- | --- | --- | --- | --- | --- |
| S9 | Páginas web del boletín | HTML con el formato del sistema anterior ([0010](decisiones/0010-navega-formato-anterior.md)), UTF-8 | Descarga; FTP a la web e INTRAMET | `navegae.htm` (castellano), `navegai.htm` (inglés) | 5,2 / 6,9 KB y 5,0 / 6,6 KB |
| S10 | Textos para difusión | Los mismos S1/S2/S3 con el nombre y la codificación de cada destino | FTP a WIS e INTRAMET | `BOLETINNAV.txt` (S1), `BULLETINNAV.txt` (S2), `BULLETINNAVTEX.txt` y `BOLNAVTEX.TXT` (S3) | Como S1–S3 |
| S11 | Mapa de avisos | SVG UTF-8 | Descarga; FTP a la web (nombre provisorio) | `mapa_avisos.svg`, `mapa_avisos_polar.svg` | 34 / 37 KB y 91 / 95 KB |
| S12 | Mapa con el pronóstico por zona | HTML (ASCII) | Descarga; FTP a la web (en un iframe del sitio) | `pronostico_navegante_mapa.html` (como el viejo), `pronostico_navegante_mapa_nuevo.html` | 8,8 / 10,5 KB y 56 / 61 KB |
| S13 | Plantilla del borrador | Word | Descarga | `borrador_navegantes_METAREA6.docx` | ~38 KB |
| S14 | Simulacro de envío | ZIP | Descarga (una carpeta por destino + `LEEME.txt`) | `envio_AAAAMMDD_HHZ.zip` | ~70 KB |
| S15 | Copia de seguridad | ZIP de todo `DATA_DIR` | Descarga desde «Archivo» | `memareavi_datos_AAAAMMDD_HHMMZ.zip` | Una fracción de `DATA_DIR` |
| S16 | Logs | Texto, un renglón por evento: `fecha UTC, nivel, módulo, mensaje` | Salida estándar → Docker (`docker compose logs`) o la terminal | — | Pocos renglones por corrida; Docker guarda como máximo 3 × 10 MB |

**El borrador (E1) nunca se guarda** (`almacen.NO_SE_GUARDA`).

## Intercambio con otros sistemas (envío por FTP, preparado)

| Destino | Servidor | Carpeta | Archivos | Estado |
| --- | --- | --- | --- | --- |
| Web pública | `www3.smn.gob.ar:21` | `/var/www/htdocs/pronosticos/` | S9, S11, S12 | sin implementar |
| WMO/WIS | `wis1.smn.gob.ar:21` | `/` | S10 (`BULLETINNAVTEX.txt`, `BULLETINNAV.txt`, `BOLETINNAV.txt`) | sin implementar |
| INTRAMET | `intramet.smn.gob.ar:21` (pasivo) | a confirmar | S9, S10, `pronostico_navegante_mapa.html` | sin implementar |

**Los nombres de archivo de cada destino los leen otros sistemas: no se
cambian.** Cambiar un formato de salida que otros consumen es un cambio MAYOR
de versión y se avisa antes. Detalle y pendientes en
[`DESARROLLO.md`](DESARROLLO.md#3-lo-que-falta-envío-por-ftp) y
[decisión 0012](decisiones/0012-envio-por-ftp.md).
