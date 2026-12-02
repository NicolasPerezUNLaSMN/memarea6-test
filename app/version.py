"""Versión de meMareaVI (versionado semántico: MAYOR.MENOR.PARCHE).

- MAYOR: cambio que rompe algo que ya se usaba (formato de los boletines, datos guardados).
- MENOR: algo nuevo que no rompe lo anterior.
- PARCHE: corrección.

Mientras sea 0.x la app está en prueba; la 1.0.0 es la primera puesta en operación.
Al cambiarla: actualizar CHANGELOG.md y etiquetar el commit (git tag v0.10.0).
Se muestra en la app y queda guardada en cada boletín archivado y en el registro de avisos.
"""
__version__ = "0.9.0"
