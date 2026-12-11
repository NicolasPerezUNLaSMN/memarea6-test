# meMareaVI — contexto para Claude Code

App interna del Servicio Meteorológico Nacional (SMN, Argentina) que arma el
Boletín Meteorológico para Navegantes del METAREA VI a partir del borrador en
texto claro que escribe el pronosticador. Genera WWST01 (castellano),
WWST02 (inglés) y WWST03 (NAVTEX, inglés). Reemplaza a un formulario PHP viejo.

Todo el proyecto (código, comentarios, mensajes, commits) está en castellano
rioplatense. Respondé en castellano.

## Comandos

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
ruff format . && ruff check .      # formato y lint (el CI falla si no pasan)
pytest tests                       # tienen que pasar todos antes de cualquier commit
streamlit run app/app.py           # app local en http://localhost:8501
python scripts/probar_borradores.py --fecha 2026-07-24 tests/borradores/navegante_24-7.docx
docker compose up -d --build       # en contenedor (PUERTO=8502 si el 8501 está ocupado)
python scripts/grabar_tutorial.py  # vuelve a grabar el video de la pestaña «Tutorial» (pip install playwright imageio-ffmpeg)
```

## Arquitectura

Texto claro → interpretación (reglas, sin IA) → datos del boletín → controles → generación con reglas fijas.

| Archivo | Qué hace |
| --- | --- |
| `app/app.py` | Interfaz Streamlit (solo muestra y conecta; no tiene lógica de contenido) |
| `app/core/reglas.py` | Intérprete del texto claro sin IA. Tablas al principio: ABREVIATURAS, PRE_ERRATAS, ERRATAS, FENOMENOS, MOMENTOS, EVOLUCIONES… |
| `app/core/interpretar.py` | Lee Word (con resaltado = NAVTEX), PDF y .txt; modo IA opcional; `a_boletin()` arma el boletín desde los datos |
| `app/core/render.py` | Arma WWST01/02/03, hielos y avisos de olas |
| `app/core/validar.py` | Errores (bloquean la descarga) y advertencias |
| `app/core/registro.py` | Numeración de avisos: temporal correlativo anual, olas serie propia, reinicio el 1 de enero |
| `app/core/olas.py` | Lee el archivo de olas (BOL_METAREA_VI_ING), solo líneas WARNING |
| `app/core/web_mapa.py` | Páginas web del mapa con el texto de cada zona: `pronostico_navegante_mapa.html` (como el viejo, image map sobre sectorizado.jpg) y `_nuevo.html` (sobre el mapa de avisos) |
| `app/core/mapa.py` | Mapa SVG de zonas en aviso, sinopsis, hielos y referencias del mapa de la METAREA VI |
| `app/core/estadisticas.py` | CSV para estadísticas y verificación |
| `app/core/tablero.py` | Resumen de estadísticas entre fechas (pestaña «Estadísticas») |
| `app/core/almacen.py` | Archivo de boletines finales (sin borradores) y copia de seguridad de `DATA_DIR` |
| `app/core/disco.py` | Escritura atómica de todo lo que va a `DATA_DIR` |
| `app/core/acceso.py` | Ingreso con Microsoft/Google y quién puede entrar |
| `app/core/palabras.py` | Palabras habilitadas (`config/palabras_habilitadas.yaml`) |
| `app/core/entorno.py` | Lee el `.env` al correr con `streamlit run` (Docker lo lee solo; no pisa lo ya definido); `ENTORNO`, `ENVIO_HABILITADO` y `validar()` de la configuración al arrancar |
| `app/core/logs.py` | Logs a la salida estándar con fecha UTC (`log = logs.logger(__name__)`; nunca `print`, contraseñas, borrador ni datos personales) |
| `app/core/envio.py` | Envío por FTP preparado: paquete, plan, simulacro (.zip) y prueba de conexión por destino (`config/envio.yaml`; la prueba no sube nada); el envío no está implementado |
| `app/core/plantilla.py` | Template de Word para el borrador (renglones de ayuda con «»», que el intérprete ignora) |
| `scripts/grabar_tutorial.py` | Graba el video tutorial (Playwright + Edge, subtítulos dentro del video) → `app/static/tutorial/tutorial_memareavi.mp4`; regrabarlo si cambia la interfaz |
| `app/config/catalogo.yaml` | Todo el vocabulario, traducciones, zonas, estaciones NAVTEX, geometría del mapa |

## Reglas del proyecto

- **El texto del boletín sale del catálogo, nunca escrito a mano en el código.** Un término nuevo o una traducción van en `catalogo.yaml`.
- **El intérprete no inventa.** Lo que no reconoce se omite y se informa como «duda».
- **Una forma nueva de escribir de los pronosticadores** se suma a las tablas de `reglas.py`, con un caso en `tests/`.
- **Los tests reproducen boletines reales** (`tests/ejemplos/`, `tests/borradores/`). Si un cambio rompe esa reproducción, es una regresión salvo que se decida otra cosa explícitamente.
- Los datos viven en `DATA_DIR` (por defecto `./data`; en Docker, `./data` montada en `/data`): archivo de boletines, `registro_avisos.json` (+ `.anterior`), `estadisticas/*.csv`. No hay base de datos y corre una sola instancia. **Todo archivo de `DATA_DIR` se escribe con `core/disco.escribir()`** (temporal + renombre atómico), nunca con `write_text`/`open("w")`. Si el registro no se puede leer, la app se detiene (`RegistroIlegible`) en vez de numerar desde 0. Ver «Datos y persistencia» en el README.
- `tests/borradores/` tiene borradores reales, anonimizados el 10/12/2026 («pronosticador_a.docx»…, sin autores en los Word ni firmas). Un borrador nuevo se agrega anonimizado. La historia de git todavía tiene los originales con nombres: el repo tiene que ser privado.

## Decisiones ya tomadas (no volver a discutirlas sin pedido explícito)

- **Sin IA por defecto.** El texto claro se interpreta con reglas (`INTERPRETE=reglas`). El modo IA existe pero está apagado.
- **Entrada libre.** El pronosticador escribe como siempre (Word, PDF, .txt o en pantalla); el formulario quedó solo como «Ajuste fino».
- **Numeración**: temporal correlativo anual como el sistema viejo; olas con serie propia («AVISO DE OLAS N»), numeradas solas por área; las dos series vuelven a 1 el 1 de enero. Un aviso nuevo sin número toma el siguiente; «actualizar N» conserva el número.
- **Olas**: solo las líneas WARNING. Áreas A–G del archivo = Mar del Plata, Bahía Blanca, Península Valdés, Golfo San Jorge, Patagonia Sur, Fin del Mundo, Malvinas (mapa de referencia del SMN). Zona 1–5, Weddell y Bellingshausen son subáreas antárticas fuera del boletín (destildadas por defecto).
- **Inglés**: el vocabulario de lo emitido, aunque sea literal o tenga erratas (WITH GUST en avisos y WITH GUSTS en zonas, GUST WITH 8 INTENSITY, STRONG BARIC GRADIENT … WILL PROVOKE, SPELLS OF GOOD WEATHER, RAIN AND SNOW MIXTURE, STORMS, «RAIN STORMS», STARTING NIGTH, STARTING EARLY MORNING (también para «a partir de la mañana»), WORSENING, TOWARDS THE END OF THE PERIOD, NXT, ASOCIATED WITH). Se cambió el 30/11/2026: antes se usaba un inglés de boletín marino (GUSTS FORCE 8, SLEET, TSTM…), que se descartó.
- **Formato**: idéntico a los modelos finales (ya revisados) del 30/11/2026 12 UTC y del 02/12/2026 00 UTC (`tests/ejemplos/modelo_WWST0*_301200.txt` y `_020000.txt`, comprobados en `tests/test_modelo_301200.py` y `test_modelo_020000.py`), porque los transmite otro programa: encabezados, renglones en blanco, espacios (también al final de renglón), separadores y nombres de zonas. Si un modelo final contradice una decisión anterior, manda el modelo. Corrida de 00 = «SABM 020000 / 00:00» del día del pronóstico; avisos 496-495-494 en WWST01/02 y 494-495-496 en NAVTEX. El espaciado pedido el 01/12 se sacó el 02/12 (los finales no lo tienen). Los avisos cesados no se escriben (quedan en los datos); si no queda ninguno, «NO HAY AVISOS» / «NO WARNINGS». Errores de contenido del sistema viejo siguen corregidos a propósito («SOBRE» colgado, NIGTH, LUEGOPROB…). Única diferencia pedida con los modelos (04/12/2026): el renglón del SHN incluye las olas («INFORMACION DE OLAS, HIELOS MARINOS Y TEMPANOS SUMINISTRADA POR EL SHN,» / «WAVES, SEA ICE AND ICEBERGS ISSUED BY SHN»); los tests de los modelos lo aplican como corrección. Otra diferencia pedida (10/12/2026): en la parte 2 los hielos van **después** de los sistemas (frentes, depresiones…), no antes como en los modelos; los tests lo aplican con `ayudas.hielos_al_final`.
- **Orden de los avisos**: el de los modelos (del más nuevo al más viejo; al revés en NAVTEX). La OMM (WMO-No. 558, 2.2.21 y 3.5.2) solo recomienda («should») el orden de mayor a menor amenaza, sin obligación ni orden por número: se deja así.
- **Estadísticas**: CSV por año en `DATA_DIR/estadisticas/`, sin base de datos; la pestaña «Estadísticas» los resume entre fechas (`core/tablero.py`).
- **Archivo**: se guardan solo los boletines finales (WWST01/02/03 + datos .json), nunca el borrador en texto claro (`almacen.NO_SE_GUARDA`).
- **Vocabulario**: las formas nuevas (tablas de `reglas.py`, catálogo, `palabras_habilitadas.yaml`) las agrega el equipo de desarrollo, con test. Los pronosticadores solo consultan la lista desde la app.
- **Ingreso**: login nativo de Streamlit con Microsoft y/o Google (`core/acceso.py`), activo solo si hay `.streamlit/secrets.toml`; acceso limitado por dominio/correo en `[acceso]`.
- **navegae.htm / navegai.htm** (11/12/2026): formato del sistema anterior (`html.formato: anterior`, idéntico a `tests/ejemplos/modelo_navega*_021200.htm`, con los `<p>` mal puestos). Un proceso los lee así: el formato «secciones» del 10/12 lo rompió. No cambiarlo sin saber qué los lee.
- **Marambio** (10/12/2026): `pronostico_navegante_mapa2.html` es de la oficina de Marambio, que sigue con el sistema anterior: meMareaVI **no lo genera ni lo envía** (lo pisaría; `test_mapa2_de_marambio_nunca_se_envia`). Que Marambio use meMareaVI es a futuro y está solo documentado (`docs/DESARROLLO.md`, sección 5): olas e hielos son los mismos; falta definir borrador propio o centralizado y salidas propias o unificadas. No implementarlo sin pedido.
- **Ingreso obligatorio y registro de actividad** (10/12/2026): no son requisito para producción; quedan como opcionales a evaluar (README, «A futuro»).
- **Dónde corre**: no hay servidor del SMN ni está previsto por ahora. Corre en la máquina personal del desarrollador (`streamlit run`, datos en `./data`) y en Streamlit Cloud (repo personal `memarea6-test`, se actualiza con cada push a `master`; su `data/` se borra en cada reinicio, solo para pruebas). También se puede correr en Docker en la misma máquina (`docker compose up -d --build`, usa `./data`); no proponer pasos de despliegue en un servidor del SMN.

## Documentación

- `README.md`: uso, instalación y funcionamiento.
- `docs/DESARROLLO.md`: guía para desarrolladores: cómo trabajar (ramas, commits, ruff), tests y **lo que falta del envío por FTP** (estado, destinos, preguntas abiertas, cómo implementar `enviar()`); checklist de producción.
- Según la guía de desarrollo del SMN: `docs/arquitectura.md`, `docs/entradas-salidas.md`, `docs/almacenamiento.md`, `docs/runbook.md`, `docs/red-y-acceso.md` y `docs/decisiones/` (ADR, una por decisión de esta lista). Una decisión nueva va también como ADR.
- Documento funcional con diagramas: «meMareaVI — Documentación del sistema» (Claude Doc).

## Pendiente

- Envío por FTP (web pública www3, WMO/WIS wis1, INTRAMET): **preparado, sin implementar**. Destinos y archivos en `app/config/envio.yaml` (contraseñas en variables `ENVIO_*_CLAVE`, nunca en el repo); `core/envio.py` arma el paquete desde el archivo de boletines y el plan por destino (panel en «Archivo»); `enviar()` tiene la especificación y lanza NotImplementedError. «Probar conexión» (`probar_conexion()`: connect, login, cwd, nlst, quit; nunca sube) y el simulacro .zip ya están. Los nombres de archivo de cada destino los leen otros sistemas (confirmados el 10/12/2026): no cambiarlos. Ruta de INTRAMET desconocida (`ruta: null`). navegae.htm y navegai.htm ya se generan (`render.html`, formato del sistema anterior; ver «Decisiones»), y los mapas `mapa_avisos.svg` y `mapa_avisos_polar.svg` (nuevos, para la web; nombres provisorios). También `pronostico_navegante_mapa.html` y `pronostico_navegante_mapa_nuevo.html` (`core/web_mapa.py`). Faltan: archivos de INTRAMET, codificación/CRLF/SOH-ETX de WIS y las contraseñas (ver los PHP viejos transmitir_htm.php, transmitir_txt.php, ftpfunc.php). No implementar el envío sin pedido explícito.
- Averiguar qué proceso lee navegae/navegai (el formato por secciones lo rompió) y validar con web el nombre del .svg; averiguar cómo llega hoy el boletín a la base histórica (¿proceso posterior al envío a WIS?). Los CSV de estadísticas son aparte y no tienen vínculo con esa base.
- Confirmar con pronóstico los puntos marcados `REVISAR` en `catalogo.yaml` (escala de viento, estaciones NAVTEX, redacción de avisos de olas, inglés).
- Camino a producción (1.0.0): checklist en `docs/DESARROLLO.md` (sección 4): organización del SMN, proteger la rama principal, registro de imágenes, servidores, respaldo automático, monitoreo, ingreso obligatorio o excepción, responsables (hoy «A DEFINIR» en el README).
- Reglas de la guía del SMN ya aplicadas (11/12/2026): Python 3.12 en todos lados, ruff en el CI, logs a stdout en UTC, fechas en UTC, `.env.example` completo (un test lo controla), `ENVIO_HABILITADO` apagado salvo `ENTORNO=produccion`, imagen etiquetada con la versión.

## Versiones y CI

- Versión en `app/version.py` (0.x = en prueba). Todo cambio para el usuario va a `CHANGELOG.md` → «Sin publicar». Se guarda en cada boletín y en el registro (`version_app`).
- CI: `.github/workflows/tests.yml` (hoy) y `.gitlab-ci.yml` (cuando pase a GitLab): mismos pasos, tienen que quedar iguales.
