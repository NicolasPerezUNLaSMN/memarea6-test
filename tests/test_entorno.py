"""El .env se lee también con «streamlit run» (Docker lo lee solo), sin pisar lo ya definido."""
from core import entorno


def test_cargar_env(tmp_path, monkeypatch):
    for v in ("PRUEBA_A", "PRUEBA_B", "PRUEBA_C", "PRUEBA_D", "PRUEBA_VACIA"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("PRUEBA_D", "de la terminal")
    env = tmp_path / ".env"
    env.write_text("# comentario\n\nPRUEBA_A=uno\nPRUEBA_B = \"dos = 2\"\nexport PRUEBA_C='tres'\n"
                   "PRUEBA_D=del archivo\nPRUEBA_VACIA=\nrenglon sin igual\n", encoding="utf-8")
    cargadas = entorno.cargar_env(env)
    import os
    assert cargadas == ["PRUEBA_A", "PRUEBA_B", "PRUEBA_C"]
    assert (os.environ["PRUEBA_A"], os.environ["PRUEBA_B"], os.environ["PRUEBA_C"]) == ("uno", "dos = 2", "tres")
    assert os.environ["PRUEBA_D"] == "de la terminal"           # no pisa lo definido
    assert "PRUEBA_VACIA" not in os.environ                      # vacío = no definido
    for v in cargadas:
        monkeypatch.delenv(v)


def test_sin_env_no_hace_nada(tmp_path):
    assert entorno.cargar_env(tmp_path / ".env") == []
