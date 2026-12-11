# meMareaVI — Guía para desarrolladores

Para quien toma el proyecto. Primero, cómo funciona por dentro; después, lo
que falta (el envío por FTP), con lo que ya está hecho y lo que hay que
averiguar.

Leer antes:

- **`README.md`**: qué hace la app, cómo se usa y cómo se pone en marcha.
- **`CLAUDE.md`**: reglas del proyecto y **decisiones ya tomadas**. El
  formato de los boletines, el vocabulario en inglés, la numeración y el
  orden de los avisos no se rediscuten sin pedido explícito de pronóstico.

---

## 1. En una frase

El pronosticador escribe el boletín en texto claro, como siempre. La app lo
interpreta **con reglas, sin IA**, a datos estructurados. Los controla y, con
reglas fijas y el vocabulario de `catalogo.yaml`, genera los boletines de
difusión con el formato exacto de lo emitido. Archiva solo los boletines
finales, numera los avisos y escribe las estadísticas.

## 2. Flujo de punta a punta

```mermaid
flowchart TD
    A["Borrador: Word / PDF / .txt / pantalla<br/>+ informe de hielos (SHN) + archivo de olas"] --> L
    L["interpretar.leer_archivo()<br/>Word: lo resaltado = NAVTEX"] --> T
    T["interpretar.interpretar_texto()<br/>→ reglas.py (sin IA)"] --> AB
    AB["interpretar.a_boletin()<br/>datos → boletín (dict, ver modelo.py)<br/>+ «dudas»: lo que no se reconoció"] --> AF
    AF["Ajuste fino (formulario)<br/>edita el mismo dict"] --> G
    G["app.generar_salida()"] --> N["registro.numerar()<br/>números de aviso nuevos"]
    N --> R["render.generar_todo()<br/>WWST01 · WWST02 · WWST03"]
    R --> V{"validar.validar()<br/>errores / advertencias"}
    V -- "con errores" --> X["se muestran; descargas bloqueadas;<br/>no se guarda nada"]
    V -- "sin errores" --> S["almacen.guardar()  → DATA_DIR/boletines/<br/>registro.registrar() → registro_avisos.json<br/>estadisticas.exportar() → estadisticas/*.csv"]
    S --> P["Pantalla: textos (retocables), mapa,<br/>páginas web, descargas"]
    P -- "descarga con retoques" --> GT["almacen.guardar_textos()<br/>el archivo queda con lo emitido"]
    GT --> E["Archivo → Envío por FTP<br/>envio.paquete() / plan() / simulacro()<br/>probar_conexion() · enviar() = FALTA"]
```

Puntos importantes:

- **El borrador nunca se guarda** (`almacen.NO_SE_GUARDA`): solo los
  boletines finales y sus datos `.json`.
- **Lo que se envía sale del archivo de boletines**, no de la pantalla. Así
  incluye los retoques que el pronosticador hizo a mano en el texto final.
- **`app.py` no tiene lógica de contenido**: solo muestra y conecta. Todo lo
  que define qué texto sale está en `core/` y en `config/catalogo.yaml`.
- **Escritura**: todo archivo de `DATA_DIR` se escribe con
  `core/disco.escribir()` (temporal + renombre atómico). Si
  `registro_avisos.json` no se puede leer, la app se detiene
  (`RegistroIlegible`) en vez de numerar desde 0.

## 3. El boletín como datos

Un `dict` serializable a JSON (`core/modelo.py`). Es lo que se archiva como
`DATA_DIR/boletines/AAAAMMDD_HHZ.json`:

| Clave | Qué es |
| --- | --- |
| `fecha`, `corrida` | Día del pronóstico y corrida (`"00"` / `"12"`) |
| `avisos` | Lista: número, estado (nuevo/actualizado/cesado), causa, fuerza, dirección, ráfagas, zonas… |
| `sinopsis` | Sistemas: depresiones, anticiclones, frentes, vaguadas, con posición, presión, movimiento y evolución |
| `zonas` | Por zona: subzonas con viento, fenómenos, visibilidad y cambios en el tiempo |
| `hielos` | Informe del SHN tal cual (texto) |
| `olas`, `olas_excluir`, `olas_incluir` | Archivo de olas y qué áreas van al boletín |
| `traducciones` | Textos libres traducidos a mano (o con IA, opcional) |

Las zonas, la geometría del mapa y todo el vocabulario están en
`app/config/catalogo.yaml`.

## 4. Módulos

| Módulo | Entrada → salida |
| --- | --- |
| `reglas.py` | texto claro → datos. Tablas al principio (ABREVIATURAS, ERRATAS, FENOMENOS, MOMENTOS…). Una forma nueva de escribir se agrega acá, con un test |
| `interpretar.py` | archivo → texto; texto → datos (`reglas` o IA); datos → boletín (`a_boletin`) |
| `validar.py` | boletín → (errores, advertencias). Los errores bloquean descargas y archivo |
| `registro.py` | numeración de avisos (temporal correlativo anual; olas con serie propia; reinicio el 1/1) |
| `render.py` | boletín → WWST01/02/03; texto → `navegae.htm`/`navegai.htm` (`html()`) |
| `mapa.py` | boletín → SVG (rectangular o sector polar) |
| `web_mapa.py` | boletín → `pronostico_navegante_mapa.html` (como el viejo) y `_nuevo.html` |
| `olas.py` | archivo BOL_METAREA_VI_ING → avisos de olas (solo líneas WARNING) |
| `almacen.py` / `disco.py` | archivo de boletines, copia de seguridad, escritura atómica |
| `estadisticas.py` / `tablero.py` | CSV por año y resumen entre fechas |
| `acceso.py` | ingreso Microsoft/Google (solo si hay `.streamlit/secrets.toml`) |
| `envio.py` | **envío por FTP: preparado, `enviar()` sin implementar** (sección 6) |
| `palabras.py`, `plantilla.py`, `ia.py` | lista de palabras habilitadas, template de Word, traducción opcional con IA |

## 5. Tests: cómo saber que no se rompió nada

```bash
pip install -r requirements.txt pytest
pytest tests          # tienen que pasar todos antes de cada commit
```

- **Los tests reproducen boletines reales**:
  - `tests/ejemplos/` tiene modelos finales emitidos (WWST01/02/03, `.htm`,
    el mapa HTML viejo);
  - `tests/borradores/` tiene borradores reales de los pronosticadores.

  Si un cambio altera un solo carácter de esa reproducción, es una regresión.
- `test_modelo_301200.py` y `test_modelo_020000.py` son la referencia del
  formato: encabezados, renglones en blanco y espacios al final de renglón.
  Lo transmite otro programa, que depende de eso.
- **CI**:
  - `.github/workflows/tests.yml` y `.gitlab-ci.yml` hacen lo mismo y tienen
    que quedar iguales.
  - Corren los tests en cada push, más un `pip-audit` informativo.
- Los borradores están anonimizados («pronosticador A, B…») desde el
  10/12/2026, pero la historia de git todavía tiene los originales con
  nombres: el repositorio tiene que seguir **privado** hasta que se limpie.

---

## 6. Lo que falta: envío por FTP

### 6.1 Estado

| Pieza | Estado | Dónde |
| --- | --- | --- |
| Destinos, usuarios, rutas y nombres de archivo | ✅ confirmados el 10/12/2026 | `app/config/envio.yaml` |
| Armado de cada archivo (nombre final, codificación, fin de línea) | ✅ | `envio.paquete()` |
| Qué falta por destino | ✅ | `envio.plan()` |
| Simulacro: .zip con lo que se subiría | ✅ | `envio.simulacro()`, botón en «Archivo» |
| Prueba de conexión (entra, lista y sale; **no sube nada**) | ✅ (sin probar contra los servidores reales) | `envio.probar_conexion()`, botón en «Archivo» |
| **Subir los archivos** | ❌ | `envio.enviar()`: lanza `NotImplementedError`; la especificación está en su docstring |
| **Registro de envíos** | ❌ | `DATA_DIR/envios/envios_AAAA.csv` (especificado en `enviar()`) |
| **Botón «Enviar»** | ❌ (deshabilitado) | `app.py`, pestaña «Archivo» → «Envío por FTP» |
| `pronostico_navegante_mapa2.html` | — no corresponde: es de Marambio (sección 8) | **no se envía nunca**: pisaría el de ellos (test lo controla) |

### 6.2 Destinos

**Los nombres de archivo no se cambian: los leen otros sistemas.**

| Destino | Host | Ruta | Usuario | Contraseña (variable) | Archivos | Sistema anterior |
| --- | --- | --- | --- | --- | --- | --- |
| Web pública | `www3.smn.gob.ar:21` | `/var/www/htdocs/pronosticos/` | `interdpd` | `ENVIO_WEB_CLAVE` | `navegae.htm`, `navegai.htm`, `pronostico_navegante_mapa.html`, `pronostico_navegante_mapa_nuevo.html` (nuevo), `mapa_avisos.svg`, `mapa_avisos_polar.svg` (nuevos) | `transmitir_htm.php` |
| WMO/WIS | `wis1.smn.gob.ar:21` | `/` | `crtba` | `ENVIO_WIS_CLAVE` | `BULLETINNAVTEX.txt`, `BULLETINNAV.txt`, `BOLETINNAV.txt` | `transmitir_txt.php` |
| INTRAMET | `intramet.smn.gob.ar:21`, pasivo | **desconocida** (`ruta: null`) | `navegante` | `ENVIO_INTRAMET_CLAVE` | «varios (HTML y TXT)»: hoy se pusieron todos | `ftpfunc.php` |

Qué texto lleva cada archivo:

- `BOLETINNAV.txt`: WWST01 (castellano).
- `BULLETINNAV.txt`: WWST02 (inglés).
- `BULLETINNAVTEX.txt` y `BOLNAVTEX.TXT`: WWST03 (NAVTEX).

### 6.3 Qué hay que averiguar (en los PHP viejos o con cada área)

1. **WIS**:
   - la codificación (¿ASCII / latin-1?);
   - el fin de línea (¿CRLF?);
   - si lleva encabezado OMM con SOH/ETX (`\x01` … `\x03`) o el archivo
     plano.

   Se configura por destino (`codificacion`, `fin_de_linea` en
   `envio.yaml`). SOH/ETX habría que agregarlo en `paquete()`.
2. **INTRAMET**:
   - la ruta: la «Prueba de conexión» muestra la carpeta en la que entra el
     usuario;
   - qué archivos recibe exactamente: ver `ftpfunc.php`.
3. **Web**:
   - si se publican los `.svg` y `pronostico_navegante_mapa_nuevo.html`;
   - qué proceso lee `navegae/navegai`: el 10/12/2026 un formato con secciones
     lo rompió y el 11/12 se volvió al del sistema anterior
     (`catalogo.yaml` → `html.formato: anterior`). No cambiar el formato sin
     saber qué los lee.
4. **Modo pasivo o activo** en www3 y wis1: no lo dice nadie; hoy está en
   pasivo.
5. **¿FTP o FTPS?** El FTP plano manda la contraseña sin cifrar. Si los
   servidores aceptan FTPS, usar `ftplib.FTP_TLS`.
6. **Cuándo se envía**:
   - ¿a mano (botón) o automático al archivar?
   - ¿quién puede enviar?
   - ¿se puede reenviar una corrida corregida?

### 6.4 Cómo implementar `enviar()`

La especificación completa está en el docstring de `core/envio.py`. En
resumen:

1. Solo una corrida archivada y sin errores, con confirmación del usuario.
2. Por destino activo y listo (`plan()`):
   - `ftplib.FTP(host, puerto, timeout=30)`;
   - `login(usuario, os.environ[clave_env])`;
   - `set_pasv(pasivo)`;
   - `cwd(ruta)`.

   `probar_conexion()` ya hace estos pasos y se puede reusar.
3. Cada archivo se sube con un nombre temporal (`.tmp_<nombre>`) y después se
   renombra al definitivo, para que el que lo lee nunca encuentre uno a
   medias. Se verifica el tamaño con `size()`.
4. Un destino que falla no frena a los otros; se reintenta una vez.
5. Cada intento queda en `DATA_DIR/envios/envios_AAAA.csv`, escrito con
   `disco.escribir()`.
6. Los tests usan un FTP falso (como `FTPFalso` en `tests/test_envio.py`) o
   `pyftpdlib`, **nunca los servidores reales**.
7. Habilitar un destino recién cuando funcione: `activo: true` en
   `envio.yaml` (hoy todos en `false`).

### 6.5 Contraseñas y red

- Las contraseñas van **solo** en las variables `ENVIO_WEB_CLAVE`,
  `ENVIO_WIS_CLAVE` y `ENVIO_INTRAMET_CLAVE`. Nunca van en `envio.yaml` ni en
  git; un test lo controla.
- En el archivo `.env` de la raíz del repositorio (está en `.gitignore`; ver
  `.env.example`). Lo leen Docker (`env_file`) y la app con `streamlit run`
  (`core/entorno.py`, sin pisar las variables ya definidas).
- O en la terminal, antes de arrancar:

  ```powershell
  $env:ENVIO_WIS_CLAVE = "..."
  ```

- Los servidores son internos. Desde fuera de la red del SMN (sin VPN) y
  desde Streamlit Cloud no responden. Probado el 10/12/2026 desde fuera:
  - www3 rechaza la conexión;
  - wis1 e intramet no contestan.

### 6.6 Probar sin enviar

En «Archivo», elegir un boletín y abrir «Envío por FTP»:

- **Probar conexión**: por destino. Informa cada paso y qué archivos del
  destino ya están en el servidor con el mismo nombre. Sirve para confirmar
  ruta y nombres.
- **Simulacro (.zip)**: lo que se subiría a cada destino, con un `LEEME.txt`.
  Sirve para mostrárselo a cada área y que confirme.

Desde código:

```python
from core import envio
conf = envio.cargar()
envio.plan(conf, "20261130_12Z")                 # qué falta
envio.probar_conexion(conf, "wis", clave="...")  # no sube nada
```

---

## 7. Otras tareas antes de producción (1.0.0)

Ver «Pendiente y por revisar» → «Falta implementar» en el README:

- respaldo automático de `DATA_DIR`;
- manual de contingencia;
- proteger `master`;
- limpiar la historia de git (tiene los borradores antes de anonimizarlos);
- definir dónde corre (hoy no hay servidor del SMN).

Opcional, no requisito: ingreso obligatorio con cuenta y registro de actividad
(ver «A futuro» en el README).

---

## 8. A futuro: Marambio (documentado, no resuelto)

La oficina de **Marambio** hace su propio pronóstico y sigue usando el
**sistema anterior**. Ese sistema genera y sube a la web
`pronostico_navegante_mapa2.html`.

Por eso, hoy:

- meMareaVI **no genera ni envía** `pronostico_navegante_mapa2.html`. Si lo
  subiera a la misma carpeta de www3, pisaría el de Marambio. No figura en
  `envio.yaml` y un test (`test_mapa2_de_marambio_nunca_se_envia`) lo
  controla.
- Mientras Marambio no se pase, **el sistema anterior no se puede apagar**:
  convive con meMareaVI.

La idea, si meMareaVI anda bien, es que Marambio también lo use. Queda por
definir (no es para ahora):

| Tema | Situación | Por definir |
| --- | --- | --- |
| Olas e hielos | Son los mismos archivos (SHN y BOL_METAREA_VI_ING) | Nada: se reusan `olas.py` y los hielos tal cual |
| Pronóstico | Marambio escribe el suyo | ¿Un **borrador propio** de Marambio (con sus zonas) o un pronóstico **centralizado** que incluya sus zonas? |
| Salidas | Marambio publica `pronostico_navegante_mapa2.html` (y lo que genere el sistema anterior) | ¿Salidas **propias** (otro juego de archivos) o se **unifican** con las de meMareaVI? |
| Numeración de avisos | Una serie anual para el boletín (`registro.py`) | ¿Serie compartida o propia de Marambio? |
| Zonas y mapa | El catálogo tiene las zonas de la METAREA VI que hoy se pronostican | ¿Qué zonas pronostica Marambio? Agregarlas al catálogo y al mapa |

Antes de encararlo: ver qué genera hoy el sistema anterior para Marambio
(contenido de `pronostico_navegante_mapa2.html` y otras salidas) y hablarlo
con esa oficina.
