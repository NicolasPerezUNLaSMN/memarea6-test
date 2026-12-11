# meMareaVI

> **Nivel de madurez: N1 – Piloto** (guía de desarrollo del SMN). Objetivo: **N3 – Operativo**.

<img src="app/static/logo.svg" width="96" alt="meMareaVI">

Boletín meteorológico para navegantes · METAREA VI · Servicio Meteorológico Nacional

App web interna (Streamlit, Python) que reemplaza al formulario PHP del
sistema anterior. El pronosticador escribe el boletín **en texto claro, como
siempre** (Word, PDF, .txt o en pantalla) y la app arma los boletines de
difusión con el formato exacto de lo emitido:

- **WWST01** castellano, **WWST02** inglés y **WWST03** NAVTEX (inglés);
- las páginas web `navegae.htm` / `navegai.htm`, el mapa de avisos (.svg) y las
  páginas del mapa con el pronóstico de cada zona (`pronostico_navegante_mapa*.html`);
- el archivo de boletines, la numeración de avisos y los CSV de estadísticas.

Estado: **versión de prueba** (0.x, ver `CHANGELOG.md`). El envío por FTP
está preparado pero no implementado. Lo que falta está en
[Pendiente y por revisar](#pendiente-y-por-revisar).

**Para quién**: los pronosticadores del COP que arman el boletín para
navegantes (pronóstico marino), dos veces por día (00 y 12 UTC).

## Responsables

| Rol | Quién | Reemplazo |
| --- | --- | --- |
| Funcional (pronóstico marino, COP) | A DEFINIR | A DEFINIR |
| Técnico (mantenimiento del código) | A DEFINIR (DPS) | A DEFINIR |

## Documentación

| Documento | Para qué |
| --- | --- |
| [`docs/arquitectura.md`](docs/arquitectura.md) | Cómo funciona por dentro: flujo, datos, módulos, otros sistemas |
| [`docs/DESARROLLO.md`](docs/DESARROLLO.md) | Guía para desarrolladores: cómo trabajar, tests y **lo que falta del envío por FTP** |
| [`docs/entradas-salidas.md`](docs/entradas-salidas.md) | Ficha de cada archivo que entra o sale: formato, nombre, frecuencia, tamaño |
| [`docs/almacenamiento.md`](docs/almacenamiento.md) | Cuánto disco usa, retención y proyección |
| [`docs/runbook.md`](docs/runbook.md) | Operación: desplegar, actualizar, volver atrás, errores frecuentes, contingencia |
| [`docs/red-y-acceso.md`](docs/red-y-acceso.md) | Red, quién accede, login, puertos, conexiones |
| [`docs/decisiones/`](docs/decisiones/README.md) | Decisiones tomadas (ADR), con fecha |
| [`CHANGELOG.md`](CHANGELOG.md) | Historial de versiones |
| `CLAUDE.md` | Contexto para asistentes de IA: reglas del proyecto y decisiones |
| Pestaña «Tutorial» de la app | Manual de usuario (video) |
| «meMareaVI — Documentación del sistema» (`docs/`, PDF) | Documento funcional con diagramas |

## Configuración

Variables de entorno, todas opcionales (con valores por defecto seguros). La
lista completa con comentarios está en [`.env.example`](.env.example); se
copian a `.env` (que no se sube a git). Al arrancar, la app controla los
valores y se detiene con un mensaje claro si alguno está mal escrito.

| Variable | Para qué | Por defecto |
| --- | --- | --- |
| `ENTORNO` | `desarrollo`, `testing` o `produccion`; fuera de producción la app muestra una franja de aviso | vacío (sin franja) |
| `LOG_LEVEL` | Nivel de los logs (salida estándar, UTC) | `INFO` |
| `DATA_DIR` | Carpeta de datos | `./data` (`/data` en Docker) |
| `PUERTO`, `VERSION` | Puerto en la máquina y etiqueta de la imagen (Docker) | `8501`, `dev` |
| `INTERPRETE` | `reglas` (sin IA) o `ia` | `reglas` |
| `TXT_ENCODING`, `TXT_NEWLINE` | Codificación y fin de línea de los `.txt` | `utf-8`, `lf` |
| `ENVIO_HABILITADO` | Interruptor general del envío por FTP; `true` solo se acepta con `ENTORNO=produccion` | `false` |
| `ENVIO_WEB_CLAVE`, `ENVIO_WIS_CLAVE`, `ENVIO_INTRAMET_CLAVE` | Contraseñas FTP (nunca en el repositorio) | vacías |
| `ANTHROPIC_API_KEY`, `CLAUDE_MODEL` | Solo con `INTERPRETE=ia` | vacía |

---

## Qué hace (diagrama)

```mermaid
flowchart LR
    subgraph ENTRADA["Entrada"]
        B["Borrador del pronosticador<br/>Word · PDF · .txt · pantalla"]
        H["Informe de hielos<br/>(Hidrografía Naval, .txt)"]
        O["Archivo de olas<br/>BOL_METAREA_VI_ING .txt"]
    end

    B --> I["1. Interpretar<br/>reglas, sin IA<br/>core/reglas.py"]
    I --> D["Datos del boletín<br/>(zonas, avisos, sinopsis)"]
    D <--> AF["Ajuste fino<br/>(formulario en pantalla)"]
    H --> D
    O --> D
    D --> V{"2. Controles<br/>core/validar.py"}
    V -- "errores: corregir" --> B
    V -- "sin errores" --> G["3. Generar con reglas fijas<br/>core/render.py + catalogo.yaml"]

    subgraph SALIDA["Salida"]
        S1["WWST01 castellano"]
        S2["WWST02 inglés"]
        S3["WWST03 NAVTEX"]
        S4["navegae.htm · navegai.htm"]
        S5["Mapa de avisos .svg"]
        S6["pronostico_navegante_mapa.html<br/>y _nuevo.html"]
    end
    G --> S1 & S2 & S3 & S4 & S5 & S6

    G --> DATA[("DATA_DIR<br/>archivo · numeración · estadísticas")]
    S1 & S2 & S3 --> P["Pronosticador descarga<br/>y transmite como hoy"]
    DATA -.-> FTP["Envío por FTP: web, WIS, INTRAMET<br/>(preparado; falta subir)"]
    P -.-> SAT["Iridium GMDSS · Inmarsat MSDS<br/>(accesos desde la app)"]
```

## Qué está hecho y qué falta (diagrama)

```mermaid
flowchart LR
    classDef hecho fill:#d4edda,stroke:#2e7d32,color:#1b5e20,text-align:left
    classDef revisar fill:#e3f2fd,stroke:#1565c0,color:#0d47a1,text-align:left
    classDef falta fill:#fff3cd,stroke:#b8860b,color:#5d4200,text-align:left

    H["<b>Hecho</b><br/>• Interpretación sin IA de borradores reales<br/>• WWST01/02/03 idénticos a los modelos finales<br/>• Numeración de avisos de temporal y de olas<br/>• Hielos, olas y mapa de avisos<br/>• navegae.htm, navegai.htm, mapa .svg y mapas HTML<br/>• FTP: paquete, simulacro y prueba de conexión<br/>• Archivo, estadísticas CSV, copia de seguridad<br/>• Ingreso Microsoft/Google, Docker, CI, versiones"]:::hecho
    R["<b>Por revisar con otras áreas</b><br/>• Pronóstico: los REVISAR del catálogo<br/>• Web: delimitadores «p» de las .htm<br/>• Web: nombre y lugar del mapa .svg<br/>• Cómo llega el boletín a la base histórica<br/>• Modelo de aviso por depresión"]:::revisar
    F["<b>Falta</b><br/>• Envío por FTP: subir los archivos (enviar())<br/>• Respaldo automático de DATA_DIR<br/>• Manual de contingencia<br/>• Servidor donde correr (hoy no hay)"]:::falta

    H --> R --> F --> V1(["1.0.0<br/>puesta en operación"])
```

---

## Entrada

| Qué | Formato | De dónde | Obligatorio |
| --- | --- | --- | --- |
| Borrador del pronóstico | Word (.docx, o .doc que sea .docx renombrado; lo **resaltado** va al NAVTEX), PDF, .txt o escrito en pantalla | El pronosticador, con su redacción de siempre. Hay un template de Word en la app | Sí |
| Informe de hielos | .txt del Servicio de Hidrografía Naval (`NAVAREAVI_AAAAMMDD_SMN.txt`, castellano + inglés) o pegado | SHN | No |
| Archivo de olas | `BOL_METAREA_VI_ING…txt` o pegado; se usan solo las líneas `WARNING:` | SHN / modelo de olas | No |
| Fecha y corrida | 00 o 12 UTC, en la barra lateral | El pronosticador | Sí |
| Numeración inicial | Último aviso de temporal y de olas, y los vigentes | Se carga una sola vez (barra lateral → «Numeración de avisos») | La primera vez |
| Configuración | `.env` (ver `.env.example`), `.streamlit/secrets.toml` (ingreso), `app/config/*.yaml` | Desarrollo | — |

El intérprete **no inventa**: lo que no reconoce no lo escribe y lo muestra
como «duda» para revisar. Las formas de escribir que entiende están en las
tablas del principio de `app/core/reglas.py` y se consultan en la pestaña
«Palabras habilitadas».

## Salida

| Archivo | Qué es | Para qué / a dónde | Tamaño aprox. |
| --- | --- | --- | --- |
| `WWST01_SABM_DDHHMM.txt` | Boletín en castellano | Difusión (hoy la transmite el pronosticador; luego FTP a WIS e INTRAMET) | 5–7 KB |
| `WWST02_SABM_DDHHMM.txt` | Boletín en inglés | Ídem | 5–6 KB |
| `WWST03_SABM_DDHHMM.txt` | Boletín NAVTEX (inglés, sin cortes de renglón) | Ídem | ~1 KB |
| `WWST_SABM_DDHHMM_ES_EN.txt` | WWST01 + WWST02 juntos | Descarga «Ambos» | 11–13 KB |
| `navegae.htm` / `navegai.htm` | WWST01 / WWST02 en HTML, con un título por parte, avisos y zonas destacados y hielos en letra fija (sin colores); el formato del sistema anterior sigue disponible | Web pública (enlaces «Boletín en español/inglés» de smn.gob.ar/zonas_costeras) | 4–7 KB c/u |
| `mapa_avisos.svg` / `mapa_avisos_polar.svg` | Mapa de zonas en aviso (temporal, olas, hielos), rectangular y en sector polar con la Antártida | Descarga desde «Mapa» (los dos); previstos para la web (nuevos) | 20–25 KB / 70–80 KB |
| `pronostico_navegante_mapa.html` / `pronostico_navegante_mapa_nuevo.html` | Mapa con el pronóstico de cada zona al pasar el mouse: el del sistema viejo (sobre `sectorizado.jpg` del servidor web) y el nuevo, sobre el mapa de avisos | Descarga desde «Mapa»; paquete de la web | 9 KB / 50–70 KB |
| `DATA_DIR/…` | Archivo, numeración y estadísticas | Ver «Datos y persistencia» | ~50 MB por año |

Las descargas se habilitan solo si no hay errores. Si se retoca el texto en
pantalla antes de descargar, lo que se guarda y se enviaría es la versión
retocada.

---

## Datos y persistencia

Todo lo que tiene que durar está en **una sola carpeta**, `DATA_DIR`
(`./data/` por defecto; en Docker, `./data` de la máquina montada en `/data`).
No hay base de datos. **El borrador en texto claro nunca se guarda.**

| Archivo | Qué es | Si se pierde |
| --- | --- | --- |
| `registro_avisos.json` | Numeración de avisos de temporal y de olas, vigentes y lo emitido en cada corrida | La serie vuelve a 1: hay que cargar el último número a mano |
| `registro_avisos.json.anterior` | Versión anterior del registro (copia automática) | — |
| `boletines/AAAAMMDD_HHZ.json` | Datos del boletín final (para reabrirlo y armar el envío) | Se pierde el archivo |
| `boletines/AAAAMMDD_HHZ_*.txt` | WWST01, WWST02, WWST03 y el combinado, tal como se emitieron | Se pierde el archivo |
| `estadisticas/avisos_AAAA.csv` | Una fila por aviso de temporal y de olas en cada corrida | Se pierden las estadísticas |
| `estadisticas/pronosticos_AAAA.csv` | Una fila por zona (o parte de zona) en cada corrida | Se pierden las estadísticas |

Las estadísticas son **CSV** (separador «;», UTF-8 con BOM, se abren con
Excel); los `.json` son los datos de cada boletín archivado, no estadísticas.

### Cuánto ocupa

Medido con corridas reales de diciembre de 2026 (dos corridas por día):

| Qué | Por corrida | Por año (730 corridas) |
| --- | --- | --- |
| Datos del boletín (`.json`) | 27–36 KB | ~25 MB |
| Textos (`.txt`, los cuatro) | 23–27 KB | ~18 MB |
| `pronosticos_AAAA.csv` | ~5 KB (≈17 filas) | ~4 MB |
| `avisos_AAAA.csv` | ~0,6 KB (≈2 filas) | ~0,5 MB |
| `registro_avisos.json` (+ `.anterior`) | ~0,7 KB | ~0,5 MB c/u (no se poda: guarda todas las corridas) |
| **Total** | **~60 KB** | **~50 MB** |

Las páginas `.htm` y el mapa `.svg` no se guardan: se arman del archivo
cuando se piden. La copia de seguridad (.zip) comprime a una fracción de eso.

### ¿Qué pasa si se resetea el contenedor?

| Situación | ¿Se pierden los datos? |
| --- | --- |
| Reiniciar el contenedor, la máquina o Docker | No |
| `docker compose down` y `up -d --build` (actualizar la app) | No |
| Borrar el contenedor o la imagen | No |
| Borrar o mover la carpeta `data/` de la máquina | **Sí** |
| Levantarlo desde otra carpeta (`./data` es relativa al `docker-compose.yml`) | Arranca vacío |
| Correrlo con `docker run` sin `-v …:/data` | **Sí**, al borrar el contenedor |
| Falla del disco | **Sí**, si no hay copia |
| Streamlit Cloud | **Sí**, en cada reinicio o push (solo para pruebas) |

Por eso:

- **Respaldar `data/`**: es lo único que hay que respaldar (el resto sale del
  repositorio). Copiar la carpeta o descargar el .zip desde «Archivo» →
  «Copia de seguridad de los datos». Para restaurar se descomprime en `data/`
  con la app detenida. El respaldo automático está pendiente.
- **Una sola instancia** escribiendo en `data/` (no correr a la vez la app
  local y el contenedor) y `docker compose` siempre desde la carpeta del
  proyecto.
- **Escritura segura**: todo archivo de `DATA_DIR` se escribe con
  `core/disco.escribir()` (temporal + renombre atómico). Un corte de luz deja
  la versión vieja o la nueva, nunca una a medias. Si el registro no se puede
  leer, se usa `.anterior`; si tampoco, la app se detiene (`RegistroIlegible`)
  en vez de numerar desde 0 y repetir números de aviso.

---

## Pendiente y por revisar

### Por validar con otras áreas

- [ ] **Páginas web `navegae.htm` / `navegai.htm`**: salen con el formato del
      sistema anterior (`catalogo.yaml` → `html.formato: anterior`), carácter por
      carácter, con sus delimitadores raros: `<html><head /><body>` sin cerrar,
      `<p>` por renglón sin `</p>`, `<p><p>` antes de la raya en castellano y
      `<p></p>` en inglés, y los renglones de presión/Beaufort unidos en un mismo
      `<p>` (modelos en `tests/ejemplos/modelo_navega*_021200.htm`). **Hay un
      proceso que los lee así**: el 10/12/2026 se probó un formato con secciones
      (`formato: secciones`, sigue disponible) y lo rompió, por lo que el 11/12 se
      volvió al anterior. Averiguar qué proceso es antes de cambiar el formato.
- [ ] **Base histórica**: averiguar cómo y cuándo llega hoy el boletín a la
      base de datos histórica (probablemente un proceso que se dispara después
      del envío a WIS). Los CSV de `estadisticas/` son aparte, para el uso
      interno, y no dependen de eso.
- [ ] **Mapa `.svg` para la web (con web)**: nombre del archivo
      (`mapa_avisos.svg` es provisorio), carpeta y dónde se muestra.
- [ ] **Pronóstico**: los puntos `REVISAR` de `catalogo.yaml` (escala de
      viento → Beaufort, estaciones NAVTEX, redacción de avisos de olas,
      inglés, textos de avisos actualizados/cesados), con una validación por
      escrito.
- [ ] **Modelo final de un aviso por depresión** («EN … PROFUNDIZANDOSE»,
      «BETWEEN … AND …»).

### A futuro (documentado, no para resolver ahora)

- **Opcional, a evaluar**: hacer obligatorio el ingreso con cuenta (hoy es
  opcional, `core/acceso.py`) y llevar un registro de actividad (quién generó,
  retocó o descargó cada corrida). No es requisito para producción: cada
  boletín archivado ya guarda la versión de la app y, si se ingresó con
  cuenta, quién lo generó.
- **Marambio**: esa oficina sigue con el sistema anterior, que genera
  `pronostico_navegante_mapa2.html`. meMareaVI no lo genera ni lo envía, para
  no pisarlo, y el sistema anterior sigue vivo mientras tanto. Si meMareaVI anda
  bien, Marambio podría usarlo: olas e hielos son los mismos; falta definir si
  su pronóstico es un borrador propio o centralizado y si sus salidas son
  propias o se unifican. Detalle en
  [`docs/DESARROLLO.md`](docs/DESARROLLO.md#5-a-futuro-marambio-documentado-no-resuelto).

### Falta implementar

- [ ] **Envío por FTP** (web pública www3, WMO/WIS wis1, INTRAMET): destinos
      confirmados; paquete, plan, simulacro y prueba de conexión ya están
      (`core/envio.py`, `config/envio.yaml`). Falta `enviar()` (tiene la
      especificación), el registro de envíos, la ruta y los archivos
      de INTRAMET, codificación/CRLF/SOH-ETX de WIS y las contraseñas (variables
      `ENVIO_*_CLAVE`, nunca en el repositorio). Todo detallado en
      [`docs/DESARROLLO.md`](docs/DESARROLLO.md#3-lo-que-falta-envío-por-ftp).
- [ ] **Respaldo automático** y diario de `data/` fuera de la máquina, con una
      prueba de restauración.
- [x] **Manual de contingencia**: en [`docs/runbook.md`](docs/runbook.md#8-contingencia-si-la-app-no-anda)
      (falta confirmar con pronóstico si se vuelve al sistema anterior y a quién avisar).
- [ ] **Proteger `master`** y publicar en producción solo versiones
      etiquetadas (con DPS; el resto del checklist de la guía del SMN está en
      [`docs/DESARROLLO.md`](docs/DESARROLLO.md#4-otras-tareas-antes-de-producción-100)).
- [ ] Sacar del contenedor lo que no se usa con el intérprete por reglas
      (librería `anthropic`).
- [x] **Anonimizar** `tests/borradores/`: hecho el 10/12/2026 (nombres de
      archivo, autores de los Word y firmas → «pronosticador A, B…»).
- [ ] **Historia de git**: los commits anteriores al 10/12/2026 todavía tienen
      los borradores con nombres. Mientras no se limpie (o se arranque un
      repositorio nuevo sin esa historia), el repositorio tiene que ser
      **privado**.
- [ ] **Dónde corre**: hoy no hay servidor del SMN previsto; corre en una
      máquina personal del COP (local o Docker) y en Streamlit Cloud para pruebas.

Hecho: CI en cada push (ruff, tests, imagen de Docker con prueba de humo),
versión visible y guardada, escritura atómica y copia de seguridad manual,
dependencias sin vulnerabilidades conocidas, logs en UTC, control de la
configuración al arrancar, documentación según la guía de desarrollo del SMN.

---

## Estructura del código

Texto claro → interpretación (reglas, sin IA) → datos del boletín → controles → generación con reglas fijas.

| Archivo | Qué hace |
| --- | --- |
| `app/app.py` | Interfaz Streamlit (solo muestra y conecta; sin lógica de contenido) |
| `app/core/reglas.py` | Intérprete del texto claro sin IA; tablas al principio (ABREVIATURAS, ERRATAS, FENOMENOS…) |
| `app/core/interpretar.py` | Lee Word (resaltado = NAVTEX), PDF y .txt; modo IA opcional; `a_boletin()` |
| `app/core/render.py` | Arma WWST01/02/03, hielos, avisos de olas y las páginas `.htm` |
| `app/core/validar.py` | Errores (bloquean la descarga) y advertencias |
| `app/core/registro.py` | Numeración de avisos |
| `app/core/olas.py` | Lee el archivo de olas |
| `app/core/mapa.py` | Mapa SVG de zonas en aviso, situación sinóptica, hielos y referencias (letras A–G, NAVTEX, grilla) |
| `app/core/estadisticas.py` / `tablero.py` | CSV de estadísticas y su resumen entre fechas |
| `app/core/almacen.py` / `disco.py` | Archivo de boletines, copia de seguridad, escritura atómica |
| `app/core/acceso.py` | Ingreso con Microsoft/Google |
| `app/core/entorno.py` / `logs.py` | `.env`, ambiente, interruptor del envío y control de la configuración; logs a la salida estándar (UTC) |
| `app/core/web_mapa.py` | Páginas web del mapa con el texto de cada zona |
| `app/core/envio.py` | Envío por FTP: paquete, plan, simulacro y prueba de conexión (subir no está implementado) |
| `app/core/plantilla.py` | Template de Word para el borrador |
| `app/config/catalogo.yaml` | Todo el vocabulario, traducciones, zonas, estaciones NAVTEX, mapa |
| `app/config/envio.yaml` | Destinos FTP, archivos y accesos a Iridium/Inmarsat |
| `app/config/palabras_habilitadas.yaml` | Lista que consultan los pronosticadores |
| `tests/` | Reproducen boletines y borradores reales (`ejemplos/`, `borradores/`) |
| `pyproject.toml`, `requirements*.txt` | Metadatos, configuración de ruff y pytest; dependencias fijadas (ejecución y desarrollo) |
| `docs/` | Arquitectura, desarrollo, entradas y salidas, almacenamiento, runbook, red y acceso, decisiones |
| `scripts/grabar_tutorial.py` | Graba el video tutorial recorriendo la app (borrador inventado en `scripts/tutorial_borrador.txt`) |
| `app/static/tutorial/` | El video tutorial (.mp4, unos 4 MB) que muestra la pestaña «Tutorial» |

**Regla principal**: el texto del boletín sale del catálogo, nunca escrito a
mano en el código.

---

## Puesta en marcha

Hoy la app corre en (no hay servidor en el SMN):

- **Una máquina personal del COP**, con Python 3.12:

  ```bash
  python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  streamlit run app/app.py                            # http://localhost:8501
  ```

  En Windows, si PowerShell no deja activar el entorno («la ejecución de
  scripts está deshabilitada»), no hace falta activarlo:
  `.venv\Scripts\python -m streamlit run app/app.py`. La app lee el `.env`
  de la carpeta del repositorio (igual que Docker), sin pisar las variables ya
  definidas en la terminal.

- **Docker** (Docker Desktop o Docker Engine con Compose), en la misma máquina:

  ```bash
  docker compose up -d --build              # construye y levanta en http://localhost:8501
  PUERTO=8502 docker compose up -d --build  # en otro puerto, si el 8501 está ocupado
  VERSION=v0.10.0 docker compose up -d --build   # imagen etiquetada con la versión (si no, «dev»)
  docker compose logs -f                    # ver qué pasa
  docker compose down                       # detener
  ```

  Usa `./data/` (montada en `/data`) y el `catalogo.yaml` del repositorio. El
  `.env` es opcional. Arranca solo con Docker (`restart: unless-stopped`).

  La app muestra la «Última actualización». En Docker no hay git: sin más,
  muestra la fecha en que se construyó la imagen. Para que muestre el commit,
  construir así (PowerShell):

  ```powershell
  $env:APP_COMMIT = git log -1 --date=format:'%d/%m/%Y %H:%M' --format='%cd (%h)'; docker compose up -d --build
  ```
  Después de cambiar el código o `requirements.txt` hay que reconstruir
  (`--build`); el catálogo no. Los logs rotan solos (3 archivos de 10 MB);
  las imágenes viejas se borran con `docker image prune`.

- **Streamlit Cloud**, desde el repositorio de GitHub, para pruebas: cada push
  a `master` la actualiza. Su `data/` **se borra** en cada reinicio.
  Streamlit Cloud solo se conecta a GitHub.

## Pasar el repositorio a GitLab

La historia completa (commits, autores, fechas, ramas y etiquetas) se
conserva. Crear el proyecto **privado** y vacío en GitLab, y:

```bash
git remote add gitlab https://<servidor-gitlab>/<grupo>/memarea6-test.git
git push gitlab --all
git push gitlab --tags
```

- El CI de GitLab (`.gitlab-ci.yml`) arranca solo con el primer push; necesita
  un runner con Docker (en gitlab.com ya hay; en un GitLab propio, pedirlo).
  Tiene los mismos pasos que `.github/workflows/tests.yml`: mantenerlos iguales.
- Volver a configurar: protección de `master`, miembros y permisos, y los
  secretos (variables de CI) si se usan.
- Streamlit Cloud sigue leyendo GitHub: mientras se use, empujar a los dos
  remotos (`git push origin` y `git push gitlab`).

---

## Cómo funciona (detalle)

1. El pronosticador arrastra su Word, PDF o .txt, o escribe en la página, con
   su estilo de siempre: «Regulares a fuertes del sector W con ráfagas…».
2. El texto se **interpreta** a datos (dirección, fuerza, cambios, fenómenos,
   visibilidad, subdivisiones, avisos, sinopsis). Entiende las copias entre
   zonas («(copiar)» / «usar copia»), «oca», «sentido horario», «sin proba»,
   coordenadas «38-44», horas «el 25 a las 9», etc.
3. El **código** arma los boletines con reglas fijas a partir de esos datos y
   de `app/config/catalogo.yaml`.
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
  «5126», «36S34W» y horas «el 25 a las 9», «14/1800», «9/00», «01 09Z».
  Si aparecen formas nuevas de escribir, las agrega desarrollo a las tablas
  del principio de `reglas.py`, con un caso en `tests/`.
- **`ia`**: con Claude (requiere `ANTHROPIC_API_KEY`, con costo por uso).
  Apagado por decisión del proyecto. Devuelve los mismos datos, así que el
  resto de la app no cambia.

En los dos casos el boletín lo arma el código, no la IA.

### Palabras de fuerza del viento

Los pronosticadores escriben «leves, moderados, regulares, fuertes, muy
fuertes, temporal, temporal fuerte, temporal muy fuerte» («temporal fuerte» es
una sola intensidad). La conversión a Beaufort está en el catálogo
(`viento.escala`) y es **tentativa**: hay que confirmarla con pronóstico y
poner `confirmada: true`. Hasta entonces la app lo advierte en cada boletín.

## Uso diario (pronosticador)

1. Elegir fecha y corrida en la barra lateral (o **Partir del último
   boletín**, que trae los datos anteriores a «Ajuste fino» y avanza la corrida).
2. Arrastrar el Word, PDF o .txt, o escribir el texto, y cargar hielos y olas.
   Se recomienda el **template de Word** («⬇ Template en Word»): trae las
   secciones y todas las zonas en el orden que mejor entiende la app; lo del
   NAVTEX se resalta con color, y los renglones de ayuda (los que empiezan con
   «»») se ignoran.
3. **Interpretar y generar**. Revisar dudas y controles, y descargar.
4. Para los canales satelitales, debajo de las descargas están los accesos a
   **Iridium GMDSS** y **Inmarsat MSDS** (la app no se conecta a ellas;
   direcciones en `app/config/envio.yaml` → `plataformas`).

Los boletines finales se consultan en la pestaña «Archivo» (por período, con
búsqueda en los textos y descarga en .zip).

### Video tutorial

La pestaña **«Tutorial»** tiene un video subtitulado (unos 5 minutos) que
recorre la app con un borrador inventado: carga del borrador, qué es lo
**amarillo** (dudas y advertencias: no bloquean, hay que revisarlas) y lo
**rojo** (errores: bloquean la descarga hasta corregirlos), los tres boletines,
el mapa, la descarga, «Ajuste fino», «Palabras habilitadas», «Archivo» y
«Estadísticas».

Se graba de nuevo cuando cambia la app (no se edita a mano):

```bash
pip install playwright imageio-ffmpeg     # solo para grabar; la app no los necesita
python -m playwright install ffmpeg
python scripts/grabar_tutorial.py         # usa el Edge instalado (o --navegador chrome)
```

El script levanta otra copia de la app con una carpeta de datos temporal (no
toca `./data`), la maneja como un pronosticador, dibuja los subtítulos, el
cursor y los resaltados dentro de la página y deja
`app/static/tutorial/tutorial_memareavi.mp4`. Si cambian textos de botones o
pestañas, hay que ajustar los pasos de `guion()`. `tests/test_tutorial.py`
comprueba que el borrador del video siga dando la duda y el error que explica.

## Boletín NAVTEX (WWST03)

Lleva:

- los avisos y sistemas marcados para NAVTEX: «NAVTEX» al principio o
  «(NAVTEX)» al final del renglón, **resaltado en el Word**, o repetidos en
  una sección «NAVTEX» al final. Se tildan o destildan en la pestaña
  «WWST03 · NAVTEX»;
- el pronóstico de una zona costera por estación: Buenos Aires (Río de la
  Plata interior), Bahía Blanca, Mar del Plata, Comodoro Rivadavia (Golfo San
  Jorge), Río Gallegos (Patagonia Sur) y Ushuaia (Fin del Mundo)
  (`navtex.estaciones` del catálogo).

## Numeración de avisos

- **Temporal**: correlativo anual. Un aviso nuevo (sin número en el borrador)
  toma el siguiente; «actualizar N» conserva el número.
- **Olas**: serie propia («AVISO DE OLAS 12»), numerados solos por área: si el
  área ya tenía aviso conserva el número (ACTUALIZADO), si es nueva toma el
  siguiente, y si deja de tener aviso sale el CESE.
- Las dos series vuelven a 1 el 1 de enero.
- Si un aviso vigente no aparece en el borrador, la app pregunta si cesó y
  ofrece agregar el cese.

Volver a generar la misma corrida no gasta números. Solo se registran
boletines sin errores.

### Avisos sin dirección y sin área

Una depresión da temporal en todas las direcciones: el borrador dice
«alrededor de la misma» o no dice dirección, y las dos formas son válidas
(«VIENTO FUERZA 9 ALREDEDOR DE LA MISMA» / «WINDS FORCE 9 AROUND ITSELF»).
En ese caso **el área es opcional**: si falta, es una advertencia (no un
error) y el mapa marca solo el centro de la depresión. Con una dirección
(«del sector N») el área sigue siendo obligatoria.

## Estadísticas

Cada boletín generado sin errores agrega filas a los CSV del año en
`data/estadisticas/` (se descargan desde «Estadísticas» → «Datos completos»):

- `avisos_AAAA.csv`: número, estado, causa, fuerza Beaufort, dirección, zonas,
  coordenadas, vigencia, NAVTEX, alturas de ola, autor y el texto emitido.
- `pronosticos_AAAA.csv`: dirección inicial y final, fuerza mínima y máxima,
  máxima del período, ráfagas, cambios, fenómenos, probabilidad, visibilidad,
  si estaba en aviso, autor y el texto emitido.

Volver a generar una corrida reemplaza sus filas. La pestaña «Estadísticas»
resume entre dos fechas: boletines, avisos, fuerza máxima por día y por zona,
fenómenos más pronosticados, boletines por cuenta (solo con ingreso) y la
lista de avisos del período.

## Mapa de avisos

La pestaña «Mapa» dibuja el METAREA VI con las zonas en aviso de temporal
(relleno), de olas (rayado), los avisos por coordenadas (recuadro punteado) y,
para los avisos por depresión sin área, el centro de la depresión (círculo con
«B»). Se descarga como `.svg` y entra en el paquete de la web. Las áreas
oceánicas son exactas; las costeras usan sus límites norte-sur y un borde este
aproximado del mapa de referencia del SMN (`catalogo.yaml` → `mapa`). La costa
es de Natural Earth (dominio público).

Hay una segunda vista: **sector polar** (estereográfica polar con el meridiano 44°W
hacia arriba, hasta 75°S, con la Antártida). En la pestaña «Mapa» se ve una u otra y
se descargan las dos; las dos van en el paquete de la web. La que se muestra primero
sale de `catalogo.yaml` → `mapa.proyeccion`. Su costa
(`static/costa_polar.json`) se arma con `scripts/costa_natural_earth.py` a partir de
`ne_50m_land.geojson` de Natural Earth.

Tiene las referencias del mapa de la METAREA VI del SMN: letras A–G de las
áreas costeras (con sus latitudes en la leyenda), estaciones NAVTEX, grilla
cada 10° y los países. Además dibuja la **situación sinóptica** (se puede
ocultar con una casilla): depresiones (B) y anticiclones (A) con su presión,
frentes frío, cálido y ocluido, vaguadas, ejes de cuña, y el movimiento hacia
la posición esperada (o según «MOV»). Solo se dibuja lo que tiene posición;
lo ubicado solo por zona o el gradiente no. Colores y referencias en
`catalogo.yaml` → `mapa`.

Los frentes se dictan con 2 a 4 puntos, pero se trazan **curvos** pasando por
esos puntos (Catmull-Rom; con dos puntos, un arco hacia donde avanza, con una
flecha del 22 % del largo: `ARCO` en `mapa.py`). Llevan la simbología
habitual, del lado hacia donde avanzan: el frío en azul con triángulos, el
cálido en rojo con semicírculos y el ocluido en violeta con triángulos y
semicírculos intercalados. El lado sale de la **circulación** de la depresión
de la que sale el frente (hemisferio sur: sentido horario), sea asociado o
dictado aparte desde el centro o desde el extremo de otro de sus frentes (el
frío desde el punto triple del ocluido); si no sale de ninguna, del «MOV» del
frente y, si no lo hay, del avance típico (frío al NE, cálido al SE, ocluido
al E; `avance` en el catálogo). Los ejes de cuña van rectos, como unión de las
coordenadas, y sin símbolos. Las estaciones NAVTEX van en bordó, cursiva y
más chicas, para no confundirlas con los nombres de las áreas.

Con informe de hielos, el mapa se estira hasta 67S y suma el límite del hielo
marino, las áreas de témpanos y los témpanos (con nombre los mayores a 10 MN).
Es solo de referencia: el texto del boletín no cambia.

## Hielos

Cada idioma toma su bloque del archivo del SHN y lo pone dos veces al
principio de la parte 2, como en lo emitido: tal como llega (renglón por
renglón) y después en una sola línea, sin el título. Se quita el pedido final
de informar témpanos. Si se pega solo el castellano, el inglés se arma por
reemplazos.

## Avisos de olas

Se toman **solo las líneas `WARNING:`**, con una casilla cada una para
destildar las que no van, y se ubican debajo de los avisos de temporal:

    AVISO DE OLAS:
    AREA PASAJE DE DRAKE (55S- 60S Y 60W- 67W) 15/0900-15/2100 UTC: EN EL S 5.0/6.0M DECRECIENDO, DESPLAZANDOSE AL NE

Áreas del archivo → zonas del boletín: A Mar del Plata, B Bahía Blanca,
C Península Valdés, D Golfo San Jorge, E Patagonia Sur, F Fin del Mundo,
G Malvinas, más Río de la Plata y las oceánicas. Las subáreas antárticas
(Zona 1 a 5, Weddell, Bellingshausen) no son del boletín y aparecen
destildadas. Título y traducciones en `olas` del catálogo (REVISAR).

## Formato del texto

Los boletines los lee otro programa para transmitirlos: el formato tiene que
ser **idéntico** a los modelos finales revisados del 30/11/2026 12 UTC y del
02/12/2026 00 UTC (`tests/ejemplos/modelo_WWST0*_301200.txt` y `…_020000.txt`,
comprobados renglón por renglón en `tests/test_modelo_301200.py` y
`test_modelo_020000.py`). Si un modelo final y una decisión anterior no
coinciden, manda el modelo.

- **WWST01 y WWST02**: encabezado de varias líneas; dos renglones en blanco
  antes de la 2.ª y la 3.ª parte y uno antes de «AREAS OCEANICAS». Corrida de
  00 con la hora 00:00 del día del pronóstico («WWST01 SABM 020000»). Avisos
  del más nuevo al más viejo (496, 495, 494). Los cesados no se escriben; si
  no queda ninguno, «NO HAY AVISOS» / «NO WARNINGS». Fecha final sin cero en
  el día («1-12-2026»). En una zona dividida solo el primer renglón lleva el
  nombre («␣RESTO DEL AREA: …»).
- **WWST03**: sin cortes de renglón. Avisos del más viejo al más nuevo (494,
  495, 496) tras «GALE WARNING:␣». Fecha con cero («DECEMBER 02,
  00:00UTC␣»). «GENERAL SINOPSIS:» (así, como en lo emitido). Separadores y
  terminación de cada estación como en el modelo.

Se ajusta en `encabezado` y `navtex` del catálogo. Los caracteres SOH/ETX del
sistema anterior están desactivados (`encabezado.caracteres_control`).

## Controles automáticos

Bloquean la descarga: falta de viento, fenómenos o visibilidad en una zona,
formatos inválidos (fuerza, horas `DD/HHMM`, latitudes y longitudes,
posiciones), avisos sin número o con números repetidos, y avisos sin área
(salvo los de depresión sin dirección). Advierten sin bloquear: zonas no
incluidas, zonas con aviso cuyo pronóstico no llega a esa fuerza o con fuerza
8 o más que ningún aviso nombra, horas fuera del período, palabras en
castellano en los hielos traducidos y textos libres sin traducir.

## Ingreso con cuenta Microsoft o Google

Opcional, con el login nativo de Streamlit (OpenID Connect). Si existe
`.streamlit/secrets.toml` con proveedores en `[auth]`, la app pide ingresar y
la cuenta queda registrada en el archivo, el registro y las estadísticas. Sin
ese archivo no se registra ningún nombre.

1. Registrar la app en **Microsoft Entra ID** (tenant del SMN, tipo «Web») y/o
   en **Google Cloud** (cliente OAuth «Aplicación web»), con la URI de
   redirección `https://<dirección de la app>/oauth2callback`.
2. Copiar `.streamlit/secrets.toml.example` como `.streamlit/secrets.toml` y
   completar `client_id`, `client_secret`, el tenant y un `cookie_secret`.
3. Limitar quién entra en `[acceso]` (`dominios = ["smn.gob.ar"]` y cuentas
   sueltas en `correos`). Con Google es imprescindible.

`secrets.toml` no se sube a git. En Streamlit Cloud va en *Settings →
Secrets*; en Docker se monta (línea comentada en `docker-compose.yml`).

## Envío por FTP (preparado, todavía no envía)

Estado, preguntas abiertas y cómo implementarlo: [`docs/DESARROLLO.md`](docs/DESARROLLO.md#3-lo-que-falta-envío-por-ftp).

Destinos del sistema anterior en `app/config/envio.yaml`:

| Destino | Archivos |
| --- | --- |
| Web pública (www3) | `navegae.htm`, `navegai.htm`, `mapa_avisos.svg` y `mapa_avisos_polar.svg` (nuevos), `pronostico_navegante_mapa.html`, `pronostico_navegante_mapa_nuevo.html` (nuevo). `pronostico_navegante_mapa2.html` **no**: es de Marambio (ver «Pendiente y por revisar» → «A futuro») |
| WMO/WIS (wis1) | `BULLETINNAVTEX.txt`, `BULLETINNAV.txt`, `BOLETINNAV.txt` |
| INTRAMET | textos y páginas (a confirmar) |

«Archivo» → «Envío por FTP (en preparación)» muestra, para el boletín elegido,
qué iría a cada destino y qué falta. Todo sale del archivo de boletines (lo
emitido, con los retoques). Las contraseñas irán en `ENVIO_WEB_CLAVE`,
`ENVIO_WIS_CLAVE` y `ENVIO_INTRAMET_CLAVE`; cada destino tiene
`activo: false` hasta que se implemente `core/envio.enviar()`.

Los nombres de archivo los leen otros sistemas: no se cambian sin acordarlo.

Desde el mismo panel:

- **Probar conexión** (por destino): entra al servidor, va a la carpeta, la
  lista y sale. No sube ni borra nada. Informa cada paso y qué archivos del
  destino ya están en el servidor con el mismo nombre (sirve para confirmar
  carpeta y nombres). La contraseña sale de la variable `ENVIO_*_CLAVE` o se
  escribe en el panel solo para la prueba (no se guarda). Los servidores son
  internos: desde fuera de la red del SMN (sin VPN) o desde Streamlit Cloud no
  responden, y un firewall puede cortar el modo pasivo. FTP manda la
  contraseña sin cifrar.
- **Simulacro**: un .zip con una carpeta por destino y los archivos tal cual
  se subirían, más un `LEEME.txt` con el destino y lo que falta.

## Cambiar vocabulario o textos fijos

Todo está en `app/config/catalogo.yaml`. La app lo vuelve a leer cuando
cambia, sin reiniciar. Después de cambiarlo, correr los tests: reproducen
boletines reales y avisan si un cambio altera el formato.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
ruff format . && ruff check .     # formato y lint
pytest tests
```

Tienen que pasar todos antes de cualquier commit. Corren en cada push (GitHub
Actions y GitLab CI), junto con la construcción de la imagen de Docker (con
una prueba de humo: arranca y responde) y una revisión informativa de
vulnerabilidades en las dependencias (`pip-audit`; si aparece una, el job
«dependencias» queda en rojo sin frenar el resto).

- `test_modelo_301200.py`, `test_modelo_020000.py`: reproducen los boletines
  finales carácter por carácter.
- `test_reglas.py`, `test_borrador_*.py`: interpretan borradores reales.
- `test_ejemplos.py`: boletines reales del 23/11 y 24/11 desde datos.
- `test_persistencia.py`, `test_envio.py`, `test_html_web.py`, `test_estilos.py`…
- `test_proyecto.py`: coherencia con la guía del SMN (versión, Python 3.12,
  `.env.example`, variables, logs).

Para probar borradores a mano (deja la salida en `./prueba_ia/`, que no se sube):

```bash
python scripts/probar_borradores.py --fecha 2026-07-24 --corrida 12 tests/borradores/navegante_24-7.docx
```

## Versiones

Versionado semántico en `app/version.py`. Mientras sea 0.x la app está en
prueba; la 1.0.0 es la primera puesta en operación. La versión se ve en la
barra lateral, junto con la «Última actualización» (fecha y commit, de git
o de `APP_COMMIT`; en Docker sin git, la fecha de la imagen) y los «Últimos
cambios» (el primer bloque del `CHANGELOG.md`), y queda guardada en cada
boletín y en el registro (`version_app`). Para publicar: subir el número en
`app/version.py` y `pyproject.toml`, pasar lo de «Sin publicar» del
`CHANGELOG.md` a la versión nueva, commit, `git tag v0.10.0`, y construir la
imagen con la misma etiqueta (`VERSION=v0.10.0 docker compose up -d --build`).

## Diferencias con los boletines anteriores

El vocabulario es el de lo emitido, incluso donde el inglés es literal o
tiene erratas (`WITH GUST`, `STRONG BARIC GRADIENT … WILL PROVOKE`, `SPELLS OF
GOOD WEATHER`, `RAIN AND SNOW MIXTURE`, `STARTING NIGTH`, «RAIN STORMS»),
porque el formato tiene que ser idéntico. Errores del sistema anterior
corregidos a propósito: fecha de validez truncada (`24-1--2026`), «SOBRE» /
«ON» colgado, espacios faltantes (`LUEGOPROB`), longitud sin `W`, «LUEGO»
siempre `NXT`, y texto sobrante en el encabezado de hielos en inglés.
