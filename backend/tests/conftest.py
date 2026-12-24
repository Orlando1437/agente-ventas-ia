"""Configuración común de las pruebas.

Las pruebas de caja blanca importan el código del agente directamente; las de caja negra
llaman al sistema en ejecución por HTTP (http://localhost:8010).
"""
import os
import sys

# Sin LLM: las pruebas unitarias ejercitan las reglas y no deben depender de Ollama
os.environ["OLLAMA_URL"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

# Contraseña de MySQL desde el .env de la raíz (no se guarda en el código)
_env = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
if "MYSQL_PASSWORD" not in os.environ and os.path.exists(_env):
    with open(_env, encoding="utf-8") as f:
        for linea in f:
            if linea.startswith("MYSQL_PASSWORD="):
                os.environ["MYSQL_PASSWORD"] = linea.split("=", 1)[1].strip()

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

NOMBRE_PRUEBA = "Prueba Automatizada"


@pytest.fixture(scope="session")
def db():
    """Sesión contra el MySQL del sistema (puerto 3307); omite la prueba si no está disponible."""
    from sqlalchemy import text

    from app.database import SessionLocal
    sesion = SessionLocal()
    try:
        sesion.execute(text("SELECT 1"))
    except Exception:
        pytest.skip("MySQL del sistema no disponible en localhost:3307")
    yield sesion
    sesion.close()


def borrar_leads_de_prueba():
    """Elimina los clientes que crean las pruebas, para no alterar los datos del sistema."""
    from sqlalchemy import text

    from app.database import SessionLocal
    with SessionLocal() as s:
        # También el cliente de la prueba de límite de nombre (120 caracteres)
        ids = [r[0] for r in s.execute(text("SELECT id FROM leads WHERE nombre IN (:n, :limite)"),
                                       {"n": NOMBRE_PRUEBA, "limite": "N" * 120})]
        if not ids:
            return
        lista = ",".join(str(i) for i in ids)
        for tabla in ("reservas", "interacciones", "seguimientos", "oportunidades"):
            s.execute(text(f"DELETE FROM {tabla} WHERE lead_id IN ({lista})"))
        s.execute(text(f"DELETE FROM leads WHERE id IN ({lista})"))
        s.commit()


@pytest.fixture(scope="session", autouse=True)
def limpiar_al_final():
    yield
    try:
        borrar_leads_de_prueba()
    except Exception:
        pass
