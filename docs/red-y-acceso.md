# meMareaVI — Ficha de red y acceso

Guía de desarrollo del SMN, secciones 8.5 a 8.9. Los campos marcados
**A DEFINIR** se completan con DPS y DIT al pedir la infraestructura.

| Campo | Valor |
| --- | --- |
| Red de la versión final | **Producción (10.10.100.X)**: un solo servicio (la app). No necesita DMZ: no lo usa el público. Lo público (páginas web, mapas) se publica en la web del SMN por FTP, no desde la app |
| Justificación | Herramienta interna de una oficina para armar boletines oficiales («una o pocas oficinas internas», guía 8.6) |
| Ambientes | Desarrollo y testing en 10.10.101.X y 10.10.221.X con la misma imagen; solo cambia el `.env` (`ENTORNO`, `ENVIO_HABILITADO`, contraseñas). En desarrollo y testing la app muestra una franja de aviso y **no puede enviar** (`ENVIO_HABILITADO=true` solo se acepta con `ENTORNO=produccion`) |
| Hoy | Máquina personal del COP (`streamlit run` o Docker) y Streamlit Community Cloud solo para pruebas, sin credenciales reales ([decisión 0015](decisiones/0015-donde-corre.md)) |
| Quién accede | Pronosticadores del COP (pronóstico marino) que arman el boletín. Cantidad: A DEFINIR (REVISAR: unas 15 personas) |
| Desde dónde | Oficina de pronóstico (red interna del SMN) |
| Requiere login | **Hoy, opcional** (Microsoft o Google, `core/acceso.py`, activo si hay `.streamlit/secrets.toml`; acceso limitado por dominio o correo). La guía (8.9) lo exige para una herramienta que emite productos: hay que activarlo para N2/N3 o pedir excepción ([decisión 0009](decisiones/0009-ingreso-con-cuenta-opcional.md)) |
| Roles y permisos | Hoy un solo perfil: todos pueden interpretar, generar, descargar y cargar la numeración inicial. Propuesta para N2/N3: pronosticador (genera y descarga) y jefe de turno (además corrige la numeración y envía). A DEFINIR |
| Puertos que expone | 8501/HTTP (Streamlit), configurable con `PUERTO`. El puerto definitivo lo asigna DIT; HTTPS por el proxy que defina DIT si hace falta |
| Conexiones salientes | FTP (21/TCP) a `www3.smn.gob.ar`, `wis1.smn.gob.ar` e `intramet.smn.gob.ar` (preparado, sin implementar; [decisión 0012](decisiones/0012-envio-por-ftp.md)). API de Anthropic solo si `INTERPRETE=ia` (apagado). Nada más: no lee NAS ni bases |
| Datos sensibles o personales | El nombre y el correo de quien generó cada boletín (campo `autor`) si se ingresa con cuenta; se guardan en el `.json` del boletín y en los CSV de estadísticas. No se escriben en los logs. Nombres de servidores y usuarios FTP en `config/envio.yaml`: el repositorio tiene que ser privado. Ver [decisión 0016](decisiones/0016-historia-de-git-con-nombres.md) por la historia de git |
| Horario de uso y criticidad | Todos los días, 2 corridas (00 y 12 UTC). Nivel objetivo **N3 – Operativo** (genera boletines oficiales y un envío internacional). Hoy **N1 – Piloto** |

## Variables de entorno por ambiente

La misma imagen (`memareavi:vX.Y.Z`) en los tres ambientes; cambia el `.env`
de cada máquina (lista completa en [`.env.example`](../.env.example)).

| Variable | Desarrollo | Testing | Producción |
| --- | --- | --- | --- |
| `ENTORNO` | `desarrollo` | `testing` | `produccion` |
| `ENVIO_HABILITADO` | `false` | `false` | `true` (cuando el envío esté implementado) |
| `ENVIO_*_CLAVE` | de prueba o vacías | de prueba | las reales (solo DIT y el responsable) |
| `LOG_LEVEL` | `DEBUG` | `INFO` | `INFO` |
| `DATA_DIR` | `/data` (datos de prueba) | `/data` (copia de datos reales) | `/data` (datos reales) |
| `INTERPRETE` | `reglas` | `reglas` | `reglas` |

Desarrollo y testing **no deben** escribir en la carpeta de datos ni en los
destinos FTP de producción.
