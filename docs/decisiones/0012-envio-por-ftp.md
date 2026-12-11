# 0012. Envío por FTP plano (excepción a pedir)

Fecha: 2026-12-11 · Estado: propuesta

## Contexto

Los destinos (web www3, WMO/WIS wis1, INTRAMET) reciben hoy los archivos por FTP desde el sistema
anterior (`transmitir_htm.php`, `transmitir_txt.php`, `ftpfunc.php`). La guía de desarrollo del SMN (15.3)
pide SFTP o rsync sobre SSH, nunca FTP plano, salvo que el destino no admita otra cosa.

## Decisión

Se prepara el envío por FTP (`core/envio.py`, `config/envio.yaml`) porque es lo que aceptan hoy los
destinos. Antes de implementarlo, preguntar a cada área si acepta SFTP o FTPS; si no, pedir la excepción
a DPS con este registro.

## Alternativas consideradas

- SFTP: preferido por la guía; depende de que cada destino lo acepte.
- FTPS (`ftplib.FTP_TLS`): cifra sin cambiar de protocolo, si el servidor lo admite.

## Consecuencias

- El envío se apaga con `ENVIO_HABILITADO=false` (por defecto; solo se acepta `true` con
  `ENTORNO=produccion`) y por destino con `activo: false`.
- La especificación de `enviar()` ya incluye subida atómica (nombre temporal y renombre), registro de
  envíos y reintento.
- Las contraseñas solo en variables de entorno (`ENVIO_*_CLAVE`).
