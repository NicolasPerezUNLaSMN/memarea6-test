"""Versión de meMareaVI (versionado semántico: MAYOR.MENOR.PARCHE).

- MAYOR: cambio que rompe algo que ya se usaba (formato de los boletines, datos guardados).
- MENOR: algo nuevo que no rompe lo anterior.
- PARCHE: corrección.

Mientras sea 0.x la app está en prueba; la 1.0.0 es la primera puesta en operación.
Al cambiarla: actualizar CHANGELOG.md y etiquetar el commit (git tag v0.10.0).
Se muestra en la app y queda guardada en cada boletín archivado y en el registro de avisos.
"""

__version__ = "0.10.0"


def actualizacion() -> str:
    """Cuándo se actualizó el programa, para mostrarlo en la app: «03/12/2026 18:40 (226f029)».

    En orden: la variable APP_COMMIT (se puede pasar al construir la imagen de Docker), el último
    commit si hay git (local y Streamlit Cloud) o la fecha en que se construyó la imagen. Si no hay
    nada de eso, vacío.
    """
    import os
    import subprocess
    from pathlib import Path

    if os.environ.get("APP_COMMIT", "").strip():
        return os.environ["APP_COMMIT"].strip()
    raiz = Path(__file__).resolve().parent.parent
    try:
        r = subprocess.run(
            ["git", "log", "-1", "--date=format:%d/%m/%Y %H:%M", "--format=%cd (%h)"],
            cwd=raiz,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    construida = Path(__file__).resolve().parent / ".construida"
    if construida.exists():
        return construida.read_text(encoding="utf-8").strip() + " (imagen)"
    return ""


def cambios_recientes() -> str:
    """El primer bloque de CHANGELOG.md (lo último que cambió), o vacío si no está el archivo."""
    import re
    from pathlib import Path

    for lugar in (Path(__file__).resolve().parent.parent, Path(__file__).resolve().parent):
        f = lugar / "CHANGELOG.md"
        if f.exists():
            texto = f.read_text(encoding="utf-8")
            m = re.search(r"^## .*?(?=^## |\Z)", texto, re.S | re.M)
            return m.group(0).strip() if m else ""
    return ""
