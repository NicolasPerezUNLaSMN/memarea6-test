# meMareaVI — Guía para desarrolladores

Para quien toma el proyecto: cómo trabajar, cómo saber que no se rompió nada y
lo que falta (el envío por FTP), con lo que ya está hecho y lo que hay que
averiguar.

Leer antes:

- **[`README.md`](../README.md)**: qué hace la app, cómo se usa y cómo se pone en marcha.
- **[`arquitectura.md`](arquitectura.md)**: cómo funciona por dentro (flujo,
  datos, módulos, otros sistemas).
- **[`decisiones/`](decisiones/README.md)** y **`CLAUDE.md`**: reglas del
  proyecto y **decisiones ya tomadas**. El formato de los boletines, el
  vocabulario en inglés, la numeración y el orden de los avisos no se
  rediscuten sin pedido explícito de pronóstico.
- Operación: [`runbook.md`](runbook.md), [`entradas-salidas.md`](entradas-salidas.md),
  [`almacenamiento.md`](almacenamiento.md), [`red-y-acceso.md`](red-y-acceso.md).

---

## 1. Cómo trabajar

Sigue la guía de desarrollo del SMN (secciones 4, 6 y 9).

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
ruff format . && ruff check .                         # formato y lint (el CI falla si no pasan)
pytest tests                                          # tienen que pasar todos antes de cada commit
```

- **Python 3.12**: el mismo en `pyproject.toml`, `Dockerfile`, CI, devcontainer
  y README (un test lo controla).
- **Ramas**: la principal (`master`; `main` en la organización del SMN) se
  protege; cada cambio en una rama corta (`feat/…`, `fix/…`, `docs/…`) que
  vuelve por PR/MR revisado por otra persona y con el CI en verde.
- **Commits**: uno por cambio, en castellano, con Conventional Commits
  (`feat: …`, `fix: …`, `docs: …`, `test: …`, `chore: …`). Los commits
  anteriores al 11/12/2026 no siguen ese formato.
- **Versiones**: `app/version.py` y `pyproject.toml` (un test controla que
  coincidan); cada cambio para el usuario va a `CHANGELOG.md` → «Sin
  publicar»; al publicar, etiqueta `vX.Y.Z` y la imagen con la misma etiqueta.
- **Configuración**: todo lo que cambia entre ambientes va en variables de
  entorno; una variable nueva se agrega a `.env.example` (un test lo controla)
  y, si tiene valores posibles fijos, a `entorno.validar()`.
- **Logs**: `log = logs.logger(__name__)` y `log.info(...)`, nunca `print`.
  Nunca contraseñas, el texto del borrador ni datos personales.
- **Fechas**: en UTC (`dt.datetime.now(dt.UTC)`).
- **Errores, pedidos y mejoras**: como issues del repositorio.

## 2. Tests: cómo saber que no se rompió nada

```bash
pip install -r requirements.txt -r requirements-dev.txt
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
  - En cada push: `ruff format --check`, `ruff check`, los tests, la
    construcción de la imagen de Docker con una prueba de humo (arranca y
    responde el chequeo de salud) y un `pip-audit` informativo.
- `test_proyecto.py` controla la coherencia con la guía del SMN: versión,
  Python 3.12 en todos lados, `.env.example` completo, valores de las
  variables y formato de los logs.
- Los borradores están anonimizados («pronosticador A, B…») desde el
  10/12/2026, pero la historia de git todavía tiene los originales con
  nombres: el repositorio tiene que seguir **privado** hasta que se limpie.

---

## 3. Lo que falta: envío por FTP

### 3.1 Estado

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
| `pronostico_navegante_mapa2.html` | — no corresponde: es de Marambio (sección 5) | **no se envía nunca**: pisaría el de ellos (test lo controla) |

### 3.2 Destinos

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

### 3.3 Qué hay que averiguar (en los PHP viejos o con cada área)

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

### 3.4 Cómo implementar `enviar()`

La especificación completa está en el docstring de `core/envio.py`. En
resumen:

0. Solo con `ENVIO_HABILITADO=true` (`entorno.envio_habilitado()`), que la
   app acepta únicamente con `ENTORNO=produccion`: en desarrollo y testing
   nunca se envía.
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
8. Cada envío también al log (`log.info`): destino, archivo, bytes y
   resultado, nunca la contraseña.

La guía del SMN pide SFTP (o rsync sobre SSH) en vez de FTP plano: preguntar a
cada área si lo acepta; si no, pedir la excepción a DPS
([decisión 0012](decisiones/0012-envio-por-ftp.md)).

### 3.5 Contraseñas y red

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

### 3.6 Probar sin enviar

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
envio.plan(conf, "20261130_12Z")  # qué falta
envio.probar_conexion(conf, "wis", clave="...")  # no sube nada
```

---

## 4. Otras tareas antes de producción (1.0.0)

Lo que falta del checklist de pase a producción de la guía del SMN (17.2).
Lo del repositorio ya está hecho (estructura, ruff, CI con imagen, Python
3.12, `.env.example`, logs, UTC, documentación); esto depende de DPS, DIT o
del área:

| Pendiente | Con quién |
| --- | --- |
| Repositorio en la organización del SMN (GitLab), privado, con dos administradores. Subir una copia **sin la historia** que tiene los borradores con nombres ([0016](decisiones/0016-historia-de-git-con-nombres.md)) | DPS |
| Proteger la rama principal: solo por PR/MR revisado y con CI en verde | DPS |
| Registro de imágenes y publicar la imagen desde el CI al crear una etiqueta `v*` | DIT |
| Servidores de testing y producción, puerto, disco (1 GB para `DATA_DIR`, [almacenamiento](almacenamiento.md)) | DIT |
| Respaldo automático diario de `data/` fuera de la máquina, con una prueba de restauración por año | DIT |
| Monitoreo y alertas (servicio caído, corrida que no se generó, disco > 80 %) | DIT |
| Envío por FTP: `enviar()` y la excepción por FTP plano ([0012](decisiones/0012-envio-por-ftp.md)) | Desarrollo, cada área |
| Ingreso obligatorio con roles y registro de acciones, o excepción ([0009](decisiones/0009-ingreso-con-cuenta-opcional.md)) | Área, DPS |
| Responsables funcional y técnico, con reemplazo (README) | Área, DPS |
| Validación por escrito de los `REVISAR` del catálogo y acta de validación del área usuaria | Pronóstico |
| Procedimiento de contingencia con el sistema anterior ([runbook](runbook.md#8-contingencia-si-la-app-no-anda)) | Pronóstico |

---

## 5. A futuro: Marambio (documentado, no resuelto)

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
