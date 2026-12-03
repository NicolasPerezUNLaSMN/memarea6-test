# meMareaVI

<img src="app/static/logo.svg" width="96" alt="meMareaVI">

Boletín meteorológico para navegantes · METAREA VI

App web interna para que los pronosticadores escriban el boletín METAREA VI
en texto claro, como hoy, y obtengan los dos textos de difusión:

- `WWST01_SABM_DDHHMM.txt` en castellano
- `WWST02_SABM_DDHHMM.txt` en inglés

## Cómo funciona

1. El pronosticador arrastra su Word (o .txt) o escribe en la página, con su
   estilo de siempre: «Regulares a fuertes del sector W con ráfagas…».
2. El texto se **interpreta** a datos (dirección, fuerza, cambios, fenómenos,
   visibilidad, subdivisiones, avisos, sinopsis). Entiende las copias entre
   zonas («(copiar)» / «usar copia»), «oca», «sentido horario», «sin proba»,
   coordenadas «38-44», horas «el 25 a las 9», etc.
3. El **código** arma los dos .txt con reglas fijas a partir de esos datos y de
   `app/config/catalogo.yaml`.
4. Se muestra lo que hay que revisar (lo que no se reconoció, copias,
   suposiciones) y los controles automáticos. Para corregir: se edita el texto
   y se vuelve a interpretar, o se ajusta el dato en «Ajuste fino». Las
   descargas se habilitan cuando no hay errores.

### Dos formas de interpretar el texto (variable `INTERPRETE`)

- **`reglas`** (por defecto): sin IA, gratis y todo local. Reconoce las formas
  de escribir de los borradores reales de varios pronosticadores
  (`tests/borradores/`): oraciones completas, estilo telegráfico sin
  puntuación, abreviaturas (MOD, REG, MF, TEMP, SEC, RAF, CAMB, ANTIH, DD VAR,
  PROBA, VISI, OCA, FGB, FF, FO, CPF, SPF…), un renglón por elemento, PDF,
  «IDEM», copias, cuadrantes («NE del área»), coordenadas «38-44», «55/47»,
  «5126», «36S34W» y horas «el 25 a las 9», «14/1800», «9/00», «01 09Z»
  (`app/core/reglas.py`). Lo que no
  reconoce no lo inventa: lo informa para revisar. Si aparecen formas nuevas
  de escribir, se agregan a las tablas del principio de ese archivo.
- **`ia`**: con Claude (requiere `ANTHROPIC_API_KEY`, con costo por uso). Más
  tolerante a redacciones imprevistas. Devuelve los mismos datos, así que el
  resto de la app no cambia.

En los dos casos el boletín lo arma el código, no la IA.

### Palabras de fuerza del viento

Los pronosticadores escriben «leves, moderados, regulares, fuertes, muy
fuertes, temporal, temporal fuerte». La conversión a Beaufort está en el
catálogo (`viento.escala`) y es **tentativa**: hay que confirmarla con el área
de pronóstico y poner `confirmada: true`. Hasta entonces la app lo advierte en
cada boletín.

## Puesta en marcha

Hoy la app corre en dos lugares (no hay servidor en el SMN):

- **Una máquina personal**, con Python 3.11 o más:

  ```bash
  python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  streamlit run app/app.py                            # http://localhost:8501
  ```

  Los datos (archivo de boletines, numeración, estadísticas) quedan en
  `./data/`: hacer copia de esa carpeta.

- **Streamlit Cloud**, desde este repositorio, para pruebas: cada push a
  `master` la actualiza. Su `data/` **se borra** en cada reinicio o
  redespliegue (y si la app se duerme), así que no sirve como archivo.

Sin `.streamlit/secrets.toml` la app no pide ingreso (ver «Ingreso con cuenta
Microsoft o Google»). En Streamlit Cloud se puede, además, dejar la app
privada e invitar por correo desde *Share*.

- **Docker**, en la misma máquina o en un servidor (requiere Docker Desktop
  o Docker Engine con Compose):

  ```bash
  docker compose up -d --build              # construye y levanta en http://localhost:8501
  PUERTO=8502 docker compose up -d --build  # en otro puerto, si el 8501 está ocupado
  docker compose logs -f                    # ver qué pasa
  docker compose down                       # detener
  ```

  Usa la misma carpeta `./data/` (montada en `/data`) y el `catalogo.yaml` del
  repositorio. El `.env` es opcional (ver `.env.example`). Arranca solo
  cuando se abre Docker (`restart: unless-stopped`). Después de cambiar el
  código hay que volver a construir (`--build`); el catálogo no.
  Los logs del contenedor rotan solos (máximo 3 archivos de 10 MB). Cada
  reconstrucción deja la imagen anterior: se borran con `docker image prune`.
  Espacio en disco: unos 46 MB de datos por año (documento «meMareaVI —
  Proyección de almacenamiento»).
  No conviene correr a la vez la app local y el contenedor: los dos escriben en
  `./data/` (numeración de avisos).

## Datos y persistencia

Todo lo que tiene que durar está en **una sola carpeta**, `DATA_DIR`
(`./data/` por defecto). No hay base de datos y nada importante queda dentro
del contenedor:

| Archivo | Qué es | Si se pierde |
| --- | --- | --- |
| `registro_avisos.json` | Numeración de avisos de temporal y de olas, y los vigentes | La serie vuelve a 1: hay que cargar el último número a mano |
| `registro_avisos.json.anterior` | La versión anterior del registro (copia automática) | — |
| `boletines/` | Boletines finales (WWST01/02/03, combinado y datos `.json`) | Se pierde el archivo (y lo que usaría el envío) |
| `estadisticas/*.csv` | Una fila por zona y por aviso, un archivo por año | Se pierden las estadísticas |

En Docker, `docker-compose.yml` monta `./data` (la carpeta junto al proyecto)
en `/data` dentro del contenedor:

| Situación | ¿Se pierden los datos? |
| --- | --- |
| Reiniciar el contenedor, la máquina o Docker | No |
| `docker compose down` y `up -d --build` (actualizar la app) | No |
| Borrar el contenedor o la imagen | No |
| Borrar o mover la carpeta `data/` de la máquina | **Sí** |
| Levantarlo desde otra carpeta (`./data` es relativa al `docker-compose.yml`) | Arranca vacío |
| Correrlo con `docker run` sin `-v …:/data` | **Sí**, al borrar el contenedor |
| Falla del disco | **Sí**, si no hay copia |
| Streamlit Cloud | **Sí**, en cada reinicio (solo para pruebas) |

Por eso:

- **Hacer copia de `data/`**: es lo único que hay que respaldar (el resto se
  reconstruye desde el repositorio). Copiar la carpeta a otro disco, o
  descargar el .zip desde «Archivo» → «Copia de seguridad de los datos». Para
  restaurar, se descomprime en `data/` con la app detenida.
- **Siempre `docker compose` desde la carpeta del proyecto**, y una sola
  instancia escribiendo en `data/`.
- **Escritura segura**: cada archivo se escribe en un temporal y se renombra
  (`core/disco.py`), así un corte de luz en medio de una escritura deja la
  versión vieja entera o la nueva entera, nunca un archivo a medias. El
  registro guarda además su versión anterior y, si el actual no se puede leer,
  usa esa. Si tampoco sirve, la app se detiene con un aviso en vez de volver a
  numerar desde 0 (repetiría números de aviso): restaurar la copia, o renombrar
  el archivo dañado y cargar el último número en «Numeración de avisos».

## Boletín NAVTEX (WWST03)

Además de WWST01 y WWST02, la app arma el boletín para estaciones NAVTEX en
inglés, con el formato del WWST03 emitido el 30/11 y el 02/12/2026 (ver «Formato del
texto»). Lleva:

- los avisos y sistemas marcados para NAVTEX. Se toman del borrador si dice
  «NAVTEX» al principio o «(NAVTEX)» al final, si está **resaltado en el Word**,
  o si se repite en una sección «NAVTEX» al final. Se pueden tildar o destildar
  en la pestaña «WWST03 · NAVTEX» del resultado;
- el pronóstico de una zona costera por estación, en este orden: Buenos Aires
  (Río de la Plata interior), Bahía Blanca, Mar del Plata, Comodoro Rivadavia
  (Golfo San Jorge), Río Gallegos (Patagonia Sur) y Ushuaia (Fin del Mundo).
  Está en `navtex.estaciones` del catálogo.

## Posiciones en la sinopsis

No siempre se ponen posiciones iniciales ni finales: la app no lo exige. Solo
advierte (sin bloquear) si una posición escrita tiene un formato raro.

## Numeración de avisos

La app numera sola, sin depender del sistema anterior:

- **Temporal**: correlativo anual. Un aviso nuevo (sin número en el borrador)
  toma el siguiente; uno que se actualiza conserva el suyo.
- **Olas**: serie propia («AVISO DE OLAS 12»). Se numeran solos por área: si
  el área ya tenía aviso vigente conserva el número (ACTUALIZADO), si es nueva
  toma el siguiente, y si deja de tener aviso sale el CESE.
- Las dos series vuelven a 1 el 1 de enero.
- Si un aviso vigente no aparece en el borrador, la app pregunta si cesó y
  ofrece agregar el cese con un botón.

El registro está en `data/registro_avisos.json` (con lo emitido en cada
corrida; volver a generar la misma corrida no gasta números). Solo se guardan
boletines sin errores. La primera vez se carga, en la barra lateral →
«Numeración de avisos», el último número usado y los avisos vigentes.

## Datos para estadísticas y verificación

Cada boletín generado sin errores agrega filas a dos CSV por año en
`data/estadisticas/` (se descargan desde la pestaña «Estadísticas» → «Datos
completos»):

- `avisos_AAAA.csv`: una fila por aviso de temporal y de olas en cada corrida
  (número, estado, causa, fuerza Beaufort, dirección, zonas, coordenadas,
  vigencia, NAVTEX, alturas de ola, autor y el texto emitido).
- `pronosticos_AAAA.csv`: una fila por zona o parte de zona en cada corrida
  (dirección inicial y final, fuerza mínima y máxima en Beaufort, máxima del
  período, ráfagas, cambios, fenómenos, probabilidad, visibilidad, si estaba
  en aviso, autor y el texto emitido).

Separador «;» y UTF-8 con BOM: se abren directo con Excel en castellano, y con
pandas o R. Sin base de datos; volver a generar una corrida reemplaza sus filas.

### Pestaña «Estadísticas»

Resumen entre dos fechas, calculado de esos CSV: boletines emitidos, avisos de
temporal y de olas (números distintos vigentes), corridas con aviso, fuerza
máxima pronosticada; avisos y fuerza máxima por día; por zona (fuerza máxima y
promedio, corridas con fuerza ≥ 8, con aviso, con fenómenos, con visibilidad
mala); fenómenos más pronosticados; boletines por cuenta (solo con ingreso); y la lista de
avisos del período con su último texto.

## Mapa de avisos

La pestaña «Mapa» del resultado dibuja el METAREA VI con las zonas en aviso de
temporal (relleno), de olas (rayado) y los avisos por coordenadas (recuadro
punteado), con el nombre de cada costa. Se descarga como .svg. Las áreas oceánicas son exactas; las costeras
usan sus límites norte-sur y un borde este aproximado del mapa de referencia del
SMN (`catalogo.yaml` → `mapa`). La costa es de Natural Earth (dominio público).

Un aviso por depresión con temporal alrededor de la misma (o sin dirección) puede
no indicar el área afectada: es una advertencia, no un error, y el mapa marca
solo el centro de la depresión (círculo con «D»). Si el aviso trae zonas o
coordenadas, se pinta el área.

Si se cargó el informe de hielos, el mapa se estira hasta 67S y suma el límite
del hielo marino (línea y sombreado al sur), las áreas de témpanos (punteado) y
los témpanos (triángulos; con nombre los mayores a 10 MN). Se toma el bloque en
castellano. Es solo de referencia: el texto del boletín no cambia.

## Hielos

Se adjunta el archivo del Servicio de Hidrografía Naval (por ejemplo
`NAVAREAVI_20260922_SMN.txt`, que trae el informe en inglés y en castellano)
o se pega el texto. Cada idioma del boletín toma su bloque y lo pone dos
veces al principio de la parte 2, como en lo emitido: primero tal como llega
(renglón por renglón, con título y espacios) y después todo en una sola línea,
sin el título (se conserva la hora). En los dos casos se quita el pedido final
de informar témpanos. Si se pega en un solo renglón, va solo esa línea. Si se
pega solo el castellano, el inglés se arma por reemplazos.

## Avisos de olas

Se adjunta el archivo de olas (`BOL_METAREA_VI_ING…txt`) o se pega su texto.
La app toma **solo las líneas `WARNING:`** (no «IN THE REST» ni los períodos
sin aviso), las lista con una casilla cada una para destildar las que no van,
y las ubica debajo de los avisos de temporal, en castellano y en inglés:

    AVISO DE OLAS:
    AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W) 15/0900-15/2100 UTC: EN EL S 5.0/6.0M DECRECIENDO, DESPLAZANDOSE AL NE

Las áreas del archivo se pasan a las zonas del boletín según el mapa de
referencia del SMN: Río de la Plata, A Mar del Plata, B Bahía Blanca,
C Península Valdés, D Golfo San Jorge, E Patagonia Sur, F Fin del Mundo,
G Malvinas, y las áreas oceánicas. Las subáreas antárticas (Zona 1 a 5, mares
de Weddell y Bellingshausen) no son del boletín: aparecen destildadas. Avisa también si la fecha del archivo no corresponde al boletín.
Título, forma de la línea y traducciones están en `olas` del catálogo (REVISAR:
no había boletines emitidos con avisos de olas para tomar como modelo).

## Formato del texto

Los boletines los lee otro programa para transmitirlos, así que el formato
tiene que ser **idéntico** a los modelos finales (ya revisados) del 30/11/2026
12 UTC, sin avisos en el NAVTEX, y del 02/12/2026 00 UTC, con avisos. Están en
`tests/ejemplos/modelo_WWST0*_301200.txt` y `…_020000.txt`, y
`tests/test_modelo_301200.py` y `tests/test_modelo_020000.py` comprueban renglón
por renglón que la app los reproduzca. Si un modelo final y una decisión
anterior no coinciden, manda el modelo.

- **WWST01 y WWST02**: encabezado de varias líneas, dos renglones en blanco
  antes de la 2.ª y la 3.ª parte y uno antes de «AREAS OCEANICAS». Nada más:
  sin renglones en blanco después de los hielos, entre sistemas ni entre zonas
  (el espaciado pedido el 01/12 se sacó el 02/12 porque los modelos finales no
  lo tienen; se vuelve a poner en `encabezado.renglones_en_blanco`).
  Encabezado de la corrida de 00 con la hora 00:00 del día del pronóstico
  («WWST01 SABM 020000», «2-12-2026, 00:00 UTC.», «2026-12-2, 00:00 UTC.»; antes
  salía «012359 / 23:59»). Avisos del más nuevo al más viejo (496, 495, 494).
  Los avisos cesados no se escriben; si no queda ninguno, «1 PARTE / NO HAY
  AVISOS» y «PART 1 / NO WARNINGS» (en el NAVTEX, «NO WARNINGS»). Antes del
  pie, un renglón en blanco en castellano y ninguno en inglés. La fecha final
  de validez va sin cero adelante en el día («1-12-2026», «2026-12-1»). En una
  zona dividida, solo el primer renglón lleva el nombre; los demás arrancan con
  un espacio («␣RESTO DEL AREA: …»).
- **WWST03**: sin cortes de renglón. Sin avisos: cuatro renglones en blanco,
  «NO WARNINGS» y uno en blanco. Con avisos: uno en blanco, «GALE WARNING:␣»
  (con espacio), los avisos del más viejo al más nuevo (494, 495, 496) y tres
  en blanco. La fecha lleva el día con cero («DECEMBER 02, 00:00UTC␣»). «GENERAL
  SINOPSIS:» (así, como en lo emitido), y cada estación con su separador y
  terminación: Buenos Aires con dos espacios y sin punto, las demás con
  cuatro espacios y «.␣» al final. La fecha termina con un espacio.

Todo se ajusta en `encabezado` y `navtex` del catálogo. Los caracteres de
control SOH/ETX que agregaba el sistema anterior están desactivados
(`encabezado.caracteres_control`).

## Uso diario (pronosticador)

1. Elegir fecha y corrida en la barra lateral (o **Partir del último
   boletín**, que trae los datos anteriores a «Ajuste fino» y avanza la corrida).
2. Arrastrar el Word o escribir el texto, y pegar el bloque de hielos. Se
   recomienda escribir el borrador en el **template de Word** (botón «⬇ Template
   en Word» en la pestaña «Boletín»): trae las secciones y todas las zonas ya
   escritas en el orden que mejor entiende la app; se completa a la derecha de
   cada zona, lo del NAVTEX se resalta con color, y los renglones de ayuda
   (los que empiezan con «»») se ignoran. Se arma desde el catálogo
   (`core/plantilla.py`), así que los nombres de las zonas siempre están al día.
3. **Interpretar y generar**. Revisar dudas y controles, y descargar.
4. Para transmitir por los canales satelitales, debajo de las descargas están
   los accesos a **Iridium GMDSS** y a **Inmarsat MSDS** (se abren en otra
   pestaña; la app no se conecta a ellas). Las direcciones están en
   `app/config/envio.yaml` → `plataformas`.

Solo se guardan los boletines finales (generados sin errores), en
`./data/boletines/`: WWST01, WWST02, el combinado y WWST03 en `.txt`, y sus
datos en `.json` para reabrirlos. Si se retoca el texto antes de descargarlo,
se guarda la versión retocada. **El borrador en texto claro no se guarda.**
Se consultan en la pestaña «Archivo» (por período, con búsqueda en los textos
y descarga en .zip).

## Ingreso con cuenta Microsoft o Google

Opcional, con el login nativo de Streamlit (OpenID Connect). Si existe
`.streamlit/secrets.toml` con proveedores en `[auth]`, la app pide ingresar y
el nombre de la cuenta queda registrado (quién generó) en el archivo, el registro y
las estadísticas. Sin ese archivo no se registra ningún nombre: no hay campo
para escribirlo a mano.

1. Registrar la app en **Microsoft Entra ID** (tenant del SMN, tipo «Web») y/o
   en **Google Cloud** (cliente OAuth «Aplicación web»), con la URI de
   redirección `https://<dirección de la app>/oauth2callback`.
2. Copiar `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml` y
   completar `client_id`, `client_secret`, el tenant y un `cookie_secret`.
3. Limitar quién entra en `[acceso]` (`dominios = ["smn.gob.ar"]`, y cuentas
   sueltas en `correos`). Con Google es imprescindible.

`secrets.toml` no se sube a git. En la máquina local va en `.streamlit/`; en
Streamlit Cloud se carga en *Settings → Secrets* (con `redirect_uri =
"https://<app>.streamlit.app/oauth2callback"`). Si algún día se usa Docker,
tampoco entra en la imagen: se monta (descomentar la línea en `docker-compose.yml`).

## Envío por FTP (preparado, todavía no envía)

Los destinos del sistema anterior están en `app/config/envio.yaml`: la web
pública (`navegae.htm`, `navegai.htm` y dos mapas HTML), WMO/WIS
(`BULLETINNAVTEX.txt`, `BULLETINNAV.txt`, `BOLETINNAV.txt`) e INTRAMET. La
pestaña «Archivo» → «Envío por FTP (en preparación)» muestra, para el boletín
elegido, qué archivo iría a cada destino y qué falta. Lo enviado sale del
archivo de boletines (lo emitido, con los retoques). Las contraseñas irán en
variables de entorno (`ENVIO_WEB_CLAVE`, `ENVIO_WIS_CLAVE`,
`ENVIO_INTRAMET_CLAVE`), nunca en el repositorio, y cada destino tiene
`activo: false` hasta que se implemente `core/envio.enviar()`.

Las páginas `navegae.htm` y `navegai.htm` ya se generan: son el WWST01 y el
WWST02 finales en HTML, con la forma del sistema anterior (`<p>` por renglón,
encabezado de hielos/presión en un mismo `<p>`, raya y `NNNN=`; ver
`catalogo.yaml` → `html` y `tests/ejemplos/modelo_navega*_021200.htm`). Se
descargan desde «Resultado» («⬇ Web castellano», «⬇ Web inglés») y entran en
el paquete de la web.

Falta: el formato de los mapas HTML, qué recibe exactamente INTRAMET, la
codificación y el fin de línea que espera WIS, y las contraseñas.

## Probar la interpretación con borradores reales

```bash
python scripts/probar_borradores.py --fecha 2026-07-24 --corrida 12 tests/borradores/navegante_24-7.docx
python scripts/probar_borradores.py tests/borradores/*.docx
```

Usa el intérprete configurado en `INTERPRETE`. Guarda en `./prueba_ia/` los datos interpretados y los .txt, muestra dudas y
controles, y si hay un `<borrador>_esperado_ia.json` compara contra él línea
por línea. Conviene correrlo con varios borradores reales antes de poner la
app en uso, y cada vez que se cambie el modelo o las instrucciones.

## Controles automáticos

Antes de generar, la app bloquea si falta viento, fenómenos o visibilidad en
alguna zona, o si hay formatos inválidos (fuerza Beaufort, horas `DD/HHMM`,
latitudes y longitudes, posiciones de la sinopsis). Además advierte, sin
bloquear, sobre:

- zonas no incluidas;
- zonas con aviso de temporal cuyo pronóstico no llega a esa fuerza, y zonas
  con fuerza 8 o más que ningún aviso nombra;
- horas fuera del período de validez;
- palabras en castellano que quedaron en el bloque de hielos traducido;
- textos libres sin traducir.

## Cambiar vocabulario o textos fijos

Todo está en `app/config/catalogo.yaml` (zonas, direcciones, fenómenos,
visibilidad, causas de avisos, sistemas de la sinopsis, encabezados y
reemplazos para los hielos). La app vuelve a leer el catálogo cuando cambia
el archivo: no hace falta reiniciarla.

Después de cambiar el catálogo, correr los tests (ver abajo): reproducen dos
boletines reales y avisan si un cambio altera el formato.

## Tests

```bash
pip install -r requirements.txt pytest
pytest tests
```

Corren solos en cada push: GitHub Actions (`.github/workflows/tests.yml`) y,
cuando el repositorio pase a GitLab, GitLab CI (`.gitlab-ci.yml`, mismos pasos;
necesita un runner con Docker). Los dos revisan además, a modo informativo,
vulnerabilidades conocidas en las dependencias (`pip-audit`). Conviene proteger
`master` para que no se integre nada con tests en rojo.

## Versiones

Versionado semántico en `app/version.py` (MAYOR.MENOR.PARCHE). Mientras sea
0.x la app está en prueba; la 1.0.0 es la primera puesta en operación. La
versión se ve en la barra lateral y queda guardada en cada boletín archivado y
en el registro de avisos (`version_app`), así se sabe qué versión generó cada
boletín. Para publicar una versión: subir el número, pasar lo de «Sin
publicar» del `CHANGELOG.md` a la versión nueva, commit y `git tag v0.10.0`.

## Camino a producción (pendiente)

Lo que falta para la puesta en operación (1.0.0), además del envío por FTP:

- [x] Tests automáticos en cada push (CI) y versión visible y guardada.
- [x] Escritura atómica y copia de seguridad manual de `data/`.
- [ ] Respaldo automático y diario de `data/` fuera de la máquina (tarea
      programada), y una prueba de restauración.
- [ ] Manual de contingencia: qué hacer si la app no levanta, cómo restaurar
      una copia, cómo volver al sistema anterior y a quién avisar.
- [ ] Ingreso obligatorio en producción (hoy sin `secrets.toml` no pide ingreso).
- [ ] Registro de actividad: quién generó, retocó o descargó cada corrida, y
      los errores.
- [ ] Proteger `master` en el repositorio (sin integrar con tests en rojo) y
      publicar en producción solo versiones etiquetadas.
- [ ] Sacar del contenedor lo que no se usa con el intérprete por reglas
      (librería `anthropic`) y revisar lo que marque `pip-audit`.
- [ ] Cerrar con pronóstico los `REVISAR` de `catalogo.yaml` (escala de viento,
      estaciones NAVTEX, avisos de olas, inglés) con una validación por escrito.
- [ ] Anonimizar los borradores reales de `tests/borradores/` (tienen nombres
      de pronosticadores) sin romper los tests.
- [ ] Modelo final revisado de un aviso por depresión («EN … PROFUNDIZANDOSE»,
      «BETWEEN … AND …») y formato de los dos mapas HTML de la web.

`tests/test_reglas.py` interpreta sin IA los cuatro borradores reales de
`tests/borradores/` y verifica el resultado.

`tests/test_interpretar.py` prueba todo lo que pasa después de la interpretación (escala
de viento, copias entre zonas, armado del boletín) con la respuesta esperada
para el borrador real del 24/7. No llama a la IA.

`tests/test_ejemplos.py` vuelve a generar los boletines reales del 23/11 12 UTC
y del 24/11 00 UTC (en `tests/ejemplos/`) a partir de datos estructurados y
compara el texto completo, carácter por carácter. Las únicas diferencias
aceptadas son las correcciones listadas abajo.

## Diferencias con los boletines anteriores

El vocabulario en castellano y en inglés es el de lo emitido, incluso donde el
inglés es literal o tiene erratas (`WITH GUST` en los avisos, `STRONG BARIC
GRADIENT … WILL PROVOKE`, `SPELLS OF GOOD WEATHER`, `RAIN AND SNOW MIXTURE`,
`STARTING NIGTH`, «RAIN STORMS»), porque el formato tiene que ser idéntico.

Correcciones de errores del sistema anterior:

- Fecha de validez truncada (`24-1--2026`, `2026-1--24`) → `24-11-2026`, `2026-11-24`.
- «FUERTE GRADIENTE BARICO SOBRE PROVOCARA…»: se quita el «SOBRE» / «ON» colgado.
- Espacios faltantes (`LUEGOPROB`, `PROB OFISOL`) y longitud sin `W` (`E DE 30`).
- «LUEGO» se traduce siempre `NXT`, como el modelo final del 02/12 (antes alternaba NXT y NEXT).
- Encabezado de hielos en inglés con texto sobrante (`EA ICE AND ICEBERGS`).

Decisiones a confirmar con el área de pronóstico (marcadas `REVISAR` en el catálogo):

- La tabla de palabras de viento → Beaufort (ver arriba).
- Textos de avisos actualizados, cesados y fuera del área, y «HASTA EL».
- Fenómenos nuevos vistos en los borradores: chaparrones de nieve y de
  granizo, bancos de niebla, «desmejorando con probabilidad de», ciclogénesis.
