# meMareaVI — Arquitectura

Cómo funciona por dentro: flujo de entradas a salidas, el boletín como datos,
módulos y relación con otros sistemas. Las decisiones que explican por qué
está hecho así están en [`decisiones/`](decisiones/README.md).

## 1. En una frase

El pronosticador escribe el boletín en texto claro, como siempre. La app lo
interpreta **con reglas, sin IA**, a datos estructurados. Los controla y, con
reglas fijas y el vocabulario de `catalogo.yaml`, genera los boletines de
difusión con el formato exacto de lo emitido. Archiva solo los boletines
finales, numera los avisos y escribe las estadísticas.

## 2. Vista general

```mermaid
flowchart LR
    subgraph ENTRADAS["Entradas (docs/entradas-salidas.md)"]
        E1["E1 Borrador del pronosticador<br/>Word · PDF · .txt · pantalla"]
        E2["E2 Informe de hielos (SHN)"]
        E3["E3 Archivo de olas"]
    end
    subgraph APP["App Streamlit (un contenedor)"]
        UI["app.py<br/>solo muestra y conecta"]
        CORE["core/<br/>interpretar · validar · render<br/>registro · mapa · web_mapa · envio"]
        CFG["config/<br/>catalogo.yaml · envio.yaml"]
    end
    DATA[("DATA_DIR (/data)<br/>boletines · registro_avisos.json<br/>estadisticas/*.csv")]
    E1 & E2 & E3 --> UI --> CORE
    CFG --> CORE
    CORE <--> DATA
    CORE --> DESC["Descargas: WWST01/02/03,<br/>.htm, mapas"]
    DATA -.-> FTP["Envío FTP: web · WIS · INTRAMET<br/>(preparado, sin implementar)"]
```

Un solo proceso (Streamlit) en un solo contenedor. Sin base de datos: todo lo
que persiste son archivos en `DATA_DIR` ([decisión 0007](decisiones/0007-archivos-sin-base-de-datos.md)).
Corre **una sola instancia** escribiendo en `DATA_DIR`.

## 3. Flujo de punta a punta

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
  que define qué texto sale está en `core/` y en `config/catalogo.yaml`
  (que se puede probar sin levantar la interfaz: es lo que hacen los tests).
- **Escritura**: todo archivo de `DATA_DIR` se escribe con
  `core/disco.escribir()` (temporal + renombre atómico). Si
  `registro_avisos.json` no se puede leer, la app se detiene
  (`RegistroIlegible`) en vez de numerar desde 0.
- **Al arrancar**, `core/entorno.py` lee el `.env` y controla los valores de
  las variables (`validar()`); si alguno está mal escrito, la app se detiene
  con el error. `core/logs.py` arma los logs (salida estándar, UTC).
- **Fechas**: todo en UTC (corridas 00/12 UTC, marcas «guardado» y
  «generado», logs).

## 4. El boletín como datos

Un `dict` serializable a JSON (`core/modelo.py`). Es lo que se archiva como
`DATA_DIR/boletines/AAAAMMDD_HHZ.json`:

| Clave | Qué es |
| --- | --- |
| `fecha`, `corrida` | Día del pronóstico y corrida (`"00"` / `"12"`, UTC) |
| `avisos` | Lista: número, estado (nuevo/actualizado/cesado), causa, fuerza, dirección, ráfagas, zonas… |
| `sinopsis` | Sistemas: depresiones, anticiclones, frentes, vaguadas, con posición, presión, movimiento y evolución |
| `zonas` | Por zona: subzonas con viento, fenómenos, visibilidad y cambios en el tiempo |
| `hielos` | Informe del SHN tal cual (texto) |
| `olas`, `olas_excluir`, `olas_incluir` | Archivo de olas y qué áreas van al boletín |
| `traducciones` | Textos libres traducidos a mano (o con IA, opcional) |
| `autor`, `guardado`, `version_app` | Quién lo generó (si se ingresó con cuenta), cuándo (UTC) y con qué versión |

Las zonas, la geometría del mapa y todo el vocabulario están en
`app/config/catalogo.yaml`.

## 5. Módulos

| Módulo | Entrada → salida |
| --- | --- |
| `app.py` | interfaz Streamlit: pestañas, botones, descargas. Sin lógica de contenido |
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
| `envio.py` | **envío por FTP: preparado, `enviar()` sin implementar** ([DESARROLLO.md](DESARROLLO.md#3-lo-que-falta-envío-por-ftp)) |
| `entorno.py` | lee `.env`, ambiente (`ENTORNO`), interruptor del envío (`ENVIO_HABILITADO`), control de la configuración |
| `logs.py` | logs a la salida estándar, con fecha UTC, nivel y módulo |
| `acceso.py` | ingreso Microsoft/Google (solo si hay `.streamlit/secrets.toml`) |
| `palabras.py`, `plantilla.py`, `ia.py` | lista de palabras habilitadas, template de Word, traducción opcional con IA |

## 6. Relación con otros sistemas

| Sistema | Dirección | Cómo | Estado |
| --- | --- | --- | --- |
| Servicio de Hidrografía Naval (hielos, olas) | entra | el pronosticador sube o pega los archivos | en uso |
| Web pública (www3) | sale | FTP: `navegae.htm`, `navegai.htm`, mapas | preparado; hoy no se envía |
| WMO/WIS (wis1) | sale | FTP: `BOLETINNAV.txt`, `BULLETINNAV.txt`, `BULLETINNAVTEX.txt` | preparado; hoy no se envía |
| INTRAMET | sale | FTP (ruta a confirmar) | preparado; hoy no se envía |
| Transmisión marítima (Iridium, Inmarsat) | sale | el pronosticador descarga y transmite como hoy; la app tiene los accesos | en uso |
| Proceso que lee `navegae/navegai` | lee | desconocido: depende del formato del sistema anterior ([decisión 0010](decisiones/0010-navega-formato-anterior.md)) | a averiguar |
| Base de datos histórica | lee | desconocido (¿después del envío a WIS?) | a averiguar |
| Sistema anterior (PHP) | convive | sigue en uso por Marambio (`pronostico_navegante_mapa2.html`) | [decisión 0011](decisiones/0011-marambio-sigue-con-el-sistema-anterior.md) |
| API de Claude (Anthropic) | sale | solo si `INTERPRETE=ia` (apagado) | opcional, no se usa |

Detalle de formatos, nombres y tamaños: [`entradas-salidas.md`](entradas-salidas.md).
