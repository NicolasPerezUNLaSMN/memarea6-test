# meMareaVI — Runbook operativo

Cómo desplegar, actualizar, volver atrás, reiniciar, ver logs, resolver los
errores frecuentes y qué hacer si la app no anda. Guía de desarrollo del SMN,
sección 10. Comandos para Docker (la forma de correrlo en un servidor); los de
la máquina del COP están en el [README](../README.md#puesta-en-marcha).

> Hoy no hay servidor del SMN: la app corre en una máquina personal del COP
> ([decisión 0015](decisiones/0015-donde-corre.md)). Los pasos marcados
> **(con DIT)** se definen al pedir la infraestructura.

## 1. Datos clave

| Qué | Valor |
| --- | --- |
| Servicio / contenedor | `memareavi` |
| Imagen | `memareavi:<versión>` (p. ej. `memareavi:v0.10.0`); `dev` si no se indica |
| Puerto | 8501 (o `PUERTO`) |
| Chequeo de salud | `http://localhost:8501/_stcore/health` → `ok` (también lo usa el `HEALTHCHECK` de la imagen) |
| Datos | `./data` en la máquina → `/data` en el contenedor. **Lo único que hay que respaldar** |
| Configuración | `.env` en la carpeta del `docker-compose.yml` (no se versiona; modelo en `.env.example`) |
| Logs | `docker compose logs -f memareavi` (UTC; rotan solos, tope 30 MB) |

## 2. Desplegar por primera vez

```bash
git clone <repositorio> memareavi && cd memareavi
git checkout v0.10.0                 # siempre una versión etiquetada
cp .env.example .env                 # completar: ENTORNO, PUERTO, contraseñas…
VERSION=v0.10.0 docker compose up -d --build
docker compose ps                    # STATUS: «healthy» al rato
```

Primera vez con datos vacíos: en la app, barra lateral → «Numeración de
avisos», cargar el último número de aviso de temporal y de olas y los
vigentes **antes de emitir**.

**(Con DIT)**: cuando haya registro de imágenes, en vez de `--build` se baja
la imagen ya construida por el CI (`docker compose pull`).

## 3. Actualizar a una versión nueva

1. Leer el `CHANGELOG.md` de la versión nueva.
2. Hacer una copia de `data/` (sección 6).
3. Fuera de los horarios de emisión:

   ```bash
   git fetch --tags && git checkout v0.11.0
   VERSION=v0.11.0 docker compose up -d --build
   docker compose ps
   ```

4. Comprobar en la app: la versión (barra lateral), el «Archivo» con los
   boletines anteriores y la «Numeración de avisos».

Los datos no se pierden al recrear el contenedor: están en `./data`.

## 4. Volver a la versión anterior (rollback)

```bash
git checkout v0.10.0
VERSION=v0.10.0 docker compose up -d --build   # o sin --build si la imagen ya existe
```

Los datos de `./data` sirven para la versión anterior (el formato del `.json`
de los boletines y del registro solo agrega campos). Si una versión cambiara
ese formato, el CHANGELOG lo dice (cambio MAYOR).

## 5. Reiniciar, detener, ver logs

```bash
docker compose restart memareavi     # reiniciar
docker compose down                  # detener (los datos quedan)
docker compose up -d                 # levantar
docker compose logs -f --tail 200    # logs
docker compose ps                    # estado y salud
```

El contenedor vuelve a arrancar solo si se cae o se reinicia la máquina
(`restart: unless-stopped`).

## 6. Respaldo y restauración

- **Qué**: la carpeta `data/` entera (boletines, numeración, estadísticas).
  El resto sale del repositorio.
- **Hoy**: a mano. Copiar la carpeta, o en la app «Archivo» → «Copia de
  seguridad de los datos» (.zip).
- **Pendiente (con DIT)**: respaldo automático diario fuera de la máquina y
  una prueba de restauración por año (obligatoria en N3).

Restaurar:

```bash
docker compose down
# renombrar la carpeta actual por las dudas, y descomprimir la copia en data/
mv data data_rota_$(date -u +%Y%m%d)
mkdir data && unzip memareavi_datos_AAAAMMDD_HHMMZ.zip -d data
docker compose up -d
```

Después, comprobar en la app el «Archivo» y la «Numeración de avisos».

## 7. Errores frecuentes

| Síntoma | Causa | Qué hacer |
| --- | --- | --- |
| La app muestra «La configuración (.env o variables de entorno) tiene errores» y no sigue | Un valor mal escrito en `.env` (p. ej. `TXT_NEWLINE=cr`, `ENVIO_HABILITADO=true` fuera de producción) | Corregir el `.env` según el mensaje y `docker compose up -d` |
| «El registro de avisos está dañado» y la app no sigue | `registro_avisos.json` y su copia `.anterior` ilegibles (disco, corte de luz en un momento muy puntual, edición a mano) | Restaurar `data/` de la copia (sección 6). Si no hay copia: renombrar el archivo dañado y cargar el último número y los vigentes en «Numeración de avisos». **No emitir hasta resolverlo**: numerar desde 0 repetiría números |
| Los avisos salen con el número 1 | Se perdió o se borró `registro_avisos.json` (p. ej. se levantó desde otra carpeta) | Comprobar que `docker compose` se corre desde la carpeta del proyecto; si no, cargar la numeración a mano |
| El «Archivo» está vacío después de actualizar | Se levantó desde otra carpeta, o sin el volumen | `docker compose` siempre desde la carpeta del proyecto; revisar `docker compose config` (volumen `./data:/data`) |
| `TypeError` o errores raros después de un push (Streamlit Cloud) | Streamlit Cloud mezcla módulos viejos y nuevos | «Manage app» → «Reboot app» |
| «No se pudo interpretar el texto» | Archivo dañado o con un formato que no se puede leer | Probar con el texto pegado en pantalla. El log tiene el detalle (`docker compose logs`) |
| «Probar conexión» falla en «Conectar» | La máquina no llega al servidor FTP (fuera de la red del SMN, firewall) | Probar desde la red interna o con VPN |
| «Probar conexión» falla en «Listar la carpeta» | Firewall con el modo pasivo | Probar `pasivo: false` en ese destino (`config/envio.yaml`) |
| El puerto 8501 está ocupado | Otra app en el mismo puerto | `PUERTO=8502` en el `.env` |

## 8. Contingencia: si la app no anda

Los boletines no pueden dejar de salir.

1. **Intentar recuperarla** (5 minutos): `docker compose ps`,
   `docker compose logs --tail 200`, `docker compose restart memareavi`. Si
   el error es de configuración o de registro, ver la sección 7.
2. **Volver a la versión anterior** (sección 4) si el problema empezó con una
   actualización.
3. **Correrla en otra máquina**: clonar el repositorio en la versión
   etiquetada, copiar la última copia de `data/` y levantar con
   `streamlit run` o Docker (README, «Puesta en marcha»).
4. **Último recurso: armar el boletín a mano** con los modelos de
   `tests/ejemplos/` y el último boletín emitido como base (está en
   `data/boletines/` o en la copia). Anotar los números de aviso usados para
   cargarlos después en «Numeración de avisos».

   REVISAR con pronóstico: si el sistema anterior (PHP) sigue disponible,
   es la alternativa a este paso.
5. **Avisar** (sección 9) y, cuando vuelva, cargar en «Numeración de
   avisos» los números que se usaron mientras tanto.

## 9. A quién escalar

| Qué | Quién |
| --- | --- |
| Contenido del boletín, vocabulario, numeración | Responsable funcional (ver README, «Responsables») |
| Errores de la app, versiones, despliegue | Responsable técnico (ver README) |
| Servidor, red, disco, respaldos, FTP | DIT (A DEFINIR: canal de contacto) |
