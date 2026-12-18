# Cambios

Formato: [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/). Versionado
semántico (MAYOR.MENOR.PARCHE, ver `app/version.py`): mientras sea 0.x la app
está en prueba; la 1.0.0 es la primera puesta en operación. Cada versión se
etiqueta en git (`v0.9.0`).

## [Sin publicar]

Adecuación a la guía de desarrollo del SMN (lo que se resuelve desde el
repositorio). Los boletines, las páginas, los mapas, los paquetes de envío y las
estadísticas salen idénticos: se comprobó byte por byte sobre las corridas
archivadas y los borradores reales.

### Agregado
- Logs a la salida estándar con fecha UTC, nivel y módulo (`core/logs.py`,
  `LOG_LEVEL`): arranque, interpretación, archivo, numeración, estadísticas,
  prueba de conexión y errores. Sin contraseñas, borrador ni datos personales.
- Variables `ENTORNO` (desarrollo, testing o produccion; fuera de producción
  la app muestra una franja de aviso) y `ENVIO_HABILITADO` (interruptor general
  del envío por FTP, apagado por defecto; `true` solo se acepta en producción).
- Control de la configuración al arrancar: si una variable tiene un valor
  imposible, la app se detiene con un mensaje claro en vez de arrancar mal.
- `pyproject.toml`, `requirements-dev.txt` (pytest y ruff) y ruff en el CI
  (formato y lint). El CI además construye la imagen de Docker y prueba que
  arranque y responda.
- Documentación según la guía: `docs/arquitectura.md`, `entradas-salidas.md`,
  `almacenamiento.md`, `runbook.md` (con contingencia), `red-y-acceso.md` y
  `docs/decisiones/` (16 decisiones). El README declara el nivel (N1 – Piloto),
  los responsables (a definir) y la tabla de variables.
- `tests/test_proyecto.py`: versión y Python 3.12 coherentes en todos lados,
  `.env.example` completo, valores de las variables y formato de los logs.

### Cambiado
- Python 3.12 en todos lados (el README decía 3.11 o más; el devcontainer usaba 3.11).
- Fechas en UTC: «guardado» de los boletines y «generado» del registro (antes,
  hora local de la máquina), año por defecto de la numeración y rango de
  «Estadísticas».
- La imagen de Docker se etiqueta con la versión (`memareavi:v0.10.0`;
  `VERSION` en el `.env`) en vez de `latest`, con LABELs y chequeo de salud
  con tiempo de arranque.
- Código formateado con ruff (sin cambios de comportamiento).

### Corregido
- Numeración en el cambio de año: un aviso de diciembre que sigue en enero (actualizado,
  copiado sin «ACTUALIZADO» o cesado) ya no hace que los avisos nuevos del año sigan desde
  su número. Antes, el 1/1 a las 12 UTC el siguiente salía 521 en vez de 2.
- Intérprete: se leen los números de aviso de una cifra («AVISO 7: CESE», «AVISO 1
  ACTUALIZADO»), que antes quedaban como aviso nuevo sin número. Los ceros adelante se
  sacan («AVISO 001» → 1).
- Intérprete: las comas entre las partes de un pronóstico ya no hacen perder la
  visibilidad («visibilidad buena, a regular, ocasionalmente mala», «VIS REG, OCNL
  BUENA»); lo que viene después de la visibilidad, separado por coma, se interpreta
  aparte.
- Intérprete: el signo de grados (º, °, ª) se ignora. Una zona con sus coordenadas
  («GOLFO DE SAN JORGE(45ºS - 48ºS)», con o sin paréntesis) se reconoce aunque no
  lleve «:» después.
- `pronostico_navegante_mapa_nuevo.html` (va en el mismo iframe de la web que el
  mapa viejo): los enlaces al boletín completo y a las METAREAS abren en otra
  pestaña en vez de adentro del recuadro, y el mapa se achica para entrar en la
  altura de la ventana.
- `navegae.htm` / `navegai.htm` vuelven al formato del sistema anterior (un `<p>`
  por renglón, idéntico a lo que generaba): el formato por secciones de la 0.10.0
  rompió un proceso que lee esos archivos. El de secciones queda disponible
  (`catalogo.yaml` → `html.formato: secciones`) pero no se usa.
- Intérprete: un aviso con zonas y además un área por coordenadas («en Mar del
  Plata, Bahía Blanca y entre 35S-40S, 20W-40W») toma las dos; antes se perdían
  las coordenadas y había que agregarlas en «Ajuste fino».

### Cambiado
- Mapa: el lado de los símbolos de un frente que sale de una depresión se decide
  tramo por tramo (giro horario donde sale de ella, hacia afuera donde la rodea), no
  por la recta entre sus extremos. Un ocluido en gancho alrededor de la depresión
  ya no lleva los semicírculos hacia adentro. No depende del orden de las coordenadas.
- «Envío por FTP»: cada destino dice «faltan N cosas» y las enumera (archivo que
  no se genera, carpeta sin confirmar, contraseña, envío desactivado a propósito)
  en lugar de un número suelto. INTRAMET cuenta la carpeta sin confirmar.
- `pronostico_navegante_mapa2.html` sale del envío a la web: es de la oficina
  de Marambio, que sigue con el sistema anterior; meMareaVI lo pisaría.

## [0.10.0] - 2026-12-10

Versión que se entrega a los desarrolladores (ver `docs/DESARROLLO.md`).

### Agregado
- Con `streamlit run` la app lee el `.env` de la carpeta del repositorio, como
  Docker (`core/entorno.py`). Lo ya definido en la terminal manda.
- Envío por FTP (sigue sin enviar): «Archivo» → «Envío por FTP» tiene, por
  destino, el botón «Probar conexión» (entra al servidor, va a la carpeta, la
  lista y sale, sin subir ni borrar nada; dice qué archivos del destino ya están
  con el mismo nombre) y la descarga de un simulacro (.zip con lo que se subiría
  a cada destino). La contraseña se toma de `ENVIO_*_CLAVE` o se escribe solo
  para la prueba. INTRAMET sin ruta: se queda en la carpeta en la que entra.
- Páginas web del mapa con el pronóstico de cada zona al pasar el mouse
  (`core/web_mapa.py`, descarga en la pestaña «Mapa» y en el paquete de la web):
  `pronostico_navegante_mapa.html`, con la estructura del sistema viejo (imagen
  `sectorizado.jpg` del servidor con un círculo por zona y el texto en castellano
  e inglés), y `pronostico_navegante_mapa_nuevo.html`, la misma idea sobre el mapa
  de avisos de la app (zonas, avisos, sinopsis, hielos), que además muestra el
  texto al tocar una zona y lista todas las zonas.
- Mapa: situación sinóptica (depresiones y anticiclones con su presión, frentes,
  vaguadas, ejes de cuña y movimiento), con una casilla para ocultarla, y las
  referencias del mapa de la METAREA VI del SMN (letras A–G de las costas con
  sus latitudes, estaciones NAVTEX, grilla cada 10° y países).
- Frentes curvos con su simbología, del lado hacia donde avanzan (hemisferio
  sur): frío azul con triángulos, cálido rojo con semicírculos, ocluido violeta
  con los dos intercalados. El lado sale de la circulación horaria de la
  depresión de la que salen (también el frío dictado aparte desde el punto
  triple). Con dos puntos, arco marcado. Los ejes de cuña, rectos y sin símbolos.
- Estaciones NAVTEX en bordó, cursiva y más chicas que los nombres de las áreas.
- Mapa: nota al pie con la fuente de olas y hielos (Servicio de Hidrografía
  Naval) y la indicación de consultarlo para más información y precisión.
- Barra lateral: fecha y commit de la última actualización del programa y los
  últimos cambios.
- Pestaña «Tutorial» con un video subtitulado que recorre la app (borrador,
  amarillos y rojos, resultados, mapa, ajuste fino, palabras habilitadas,
  archivo y estadísticas). Se graba con `scripts/grabar_tutorial.py`.
- Mapa de avisos en SVG (`mapa_avisos.svg`) en el paquete de envío a la web
  (nombre provisorio, a confirmar con web; el envío sigue sin implementar).
- Intérprete: formas de los borradores de la noche y dictados (oct–dic 2026):
  tormentas «algunas fuertes», «aisladas, algunas fuertes», «(aisladas)
  ocasionalmente fuertes» y lo mismo con «intensas» (en inglés SOME HVY / OCNL
  HVY, a revisar); «chaparrones de lluvia y nieve»; «depre», «depr», «dep.»;
  coordenadas «35 Sur», «31 Sur 43 oeste», «35s 40s 20w 30w» y
  «50S- 60S Y 30W- 50W»; sección «ALERTAS»; «cambio - AVISO 461» (actualiza);
  «aviso número 505»; «vientos de temporal fuerza 8/9/10»; «cambia hor»; «vis reg
  a ocas mala»; «PASAJE DRAKE»; título de área con el paréntesis sin cerrar;
  «07/12z» sin «el»; «el ocho a las 9», «el 8 las 6»; «moderados noreste» sin
  «del»; «… cambiando el 8 a las 21:00 sw»; movimiento al final («al noreste»);
  «asociado a frente cálido»; frentes que llegan a 20S; erratas (mejroando,
  emjroando, pob, vprob, ptob, dfe, dle, vsi, uy fuertes, kluego, cabia…).
  También en «Palabras habilitadas».
- Se pueden arrastrar archivos «.doc»: los que en realidad son .docx (casi todos)
  se leen; un .doc viejo de Word 97-2003 pide guardarlo como .docx.
- Advertencia cuando una hora cae fuera del período de validez aunque el día sea
  válido (corrida de 00: de 00 a 00 UTC; de 12: de 12 a 12), p. ej. «26/1200»
  en la corrida del 25 a las 00.
- Mapa: aviso si hay información de hielos pero no se encontraron posiciones
  para dibujarla; las posiciones de hielos aceptan también «54°17'S 020°00'W» y
  «54 17 S 020 00 W».

- Mapa: vista en sector polar («porción de pizza») que suma la Antártida. En la
  pestaña «Mapa» se ve una u otra y se descargan las dos (botones separados), y
  las dos van en el paquete de la web (`mapa_avisos.svg` y
  `mapa_avisos_polar.svg`, nombres provisorios). Costa con la Antártida de Natural Earth
  en `static/costa_polar.json` (`scripts/costa_natural_earth.py`).

### Documentación
- Guía para desarrolladores (`docs/DESARROLLO.md`): flujo interno de punta a
  punta, datos del boletín, módulos, tests y lo que falta del envío por FTP
  (estado, destinos, preguntas abiertas por área y cómo implementar `enviar()`).
- README reorganizado para desarrollo: diagramas de qué hace y qué falta,
  entrada y salida, datos y persistencia con tamaños, lo pendiente y por
  revisar (delimitadores de las páginas web, base histórica) y cómo pasar a GitLab.

### Cambiado
- Borradores de prueba anonimizados (`tests/borradores/`): archivos con nombre
  de pronosticador renombrados («pronosticador_a.docx»…), sin autores en los
  Word ni firmas. La historia de git todavía tiene los originales.
- Páginas web `navegae.htm` / `navegai.htm`: ahora son una página HTML completa con
  secciones, sin colores: título y fecha, un título por parte, avisos y zonas con
  el nombre en negrita, sistemas en lista y el informe de hielos en letra fija. El
  texto es el del boletín (sin el resumen de hielos en un renglón, la raya ni
  NNNN=). El formato del sistema anterior sigue disponible (`html.formato: anterior`).
- Parte 2 (sinopsis) de WWST01/WWST02 y páginas web: el informe de hielos va
  después de los sistemas (frentes, depresiones, anticiclones…), no antes.
- Encabezado de los boletines: «INFORMACION DE OLAS, HIELOS MARINOS Y TEMPANOS
  SUMINISTRADA POR EL SHN,» / «WAVES, SEA ICE AND ICEBERGS ISSUED BY SHN»
  (antes solo hielos), también en el NAVTEX y en las páginas web.
- Aviso por depresión con temporal alrededor de la misma (o sin dirección) sin
  área afectada: pasa de error a advertencia, y el mapa marca solo el centro de
  la depresión.

### Corregido
- «SUDESTE» a secas (por ejemplo «EN SUDOESTE Y SUDESTE») se tomaba como la
  Costa Sudeste del Uruguay y el Área Sudeste no se pintaba en el mapa. Ahora
  es el Área Sudeste; la costa uruguaya sigue con «costa sudeste (del
  Uruguay)». Un punto cardinal de otra área («el sudeste del área sudoeste»,
  «sector sudeste») ya no se toma como zona.

### Seguridad
- Dependencias actualizadas por vulnerabilidades publicadas (`pip-audit`):
  streamlit 1.68.0, pypdf 6.21.4, Authlib 1.9.11 y pillow 13.0.0 (ahora fijado
  en `requirements.txt`; lo trae streamlit).

## [0.9.0] - 2026-12-02

Primera versión numerada. Reúne todo lo hecho desde el 25/11/2026, probado con
los boletines finales del 30/11 y del 02/12 y con borradores reales.

### Agregado
- Versión visible en la barra lateral y guardada en cada boletín archivado y
  en el registro de avisos (`version_app`).
- CI: tests en cada push (GitHub Actions y GitLab CI) y revisión informativa
  de vulnerabilidades en las dependencias (`pip-audit`).
- Accesos a Iridium GMDSS e Inmarsat MSDS en «Resultado».
- Persistencia: escritura atómica de todo `DATA_DIR`, copia anterior del
  registro de avisos y copia de seguridad (.zip) desde «Archivo».
- Páginas web `navegae.htm` y `navegai.htm` con el formato del sistema anterior.
- Avisos sin dirección: «ALREDEDOR DE LA MISMA» / «AROUND ITSELF», o sin
  dirección si el borrador no dice nada.
- Mapa con hielo marino, áreas de témpanos y témpanos.
- Envío por FTP preparado (paquete y plan por destino); el envío no está implementado.
- Template de Word para el borrador; marcado NAVTEX por resaltado.
- Archivo de boletines finales, estadísticas entre fechas, ingreso con
  Microsoft/Google, numeración de avisos, mapa de avisos, Docker.

### Cambiado
- Formato idéntico a los modelos finales del 30/11 12 UTC y del 02/12 00 UTC
  (encabezados, NAVTEX, orden de avisos, renglones en blanco, inglés).
- «Temporal fuerte/muy fuerte» y las tres fuerzas en un tramo: mensaje de duda más claro.

### Quitado
- Campo manual «Pronosticador/a»: con ingreso se registra la cuenta; sin
  ingreso no se guarda ningún nombre.

### Corregido
- Borrador del 02/12 en PDF: avisos bajo «TEMPORAL», partes de un área con el
  nombre repetido, «RESTO DEL AREA» sin dos puntos, «PROB BAJA DE», causa
  «DEPRESIÓN DE 987HP A» y número de aviso duplicado.
