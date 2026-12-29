"""Pruebas de caja negra del sistema en ejecución (API en http://localhost:8010 y n8n en :5678).

Técnicas: particiones de equivalencia y análisis de valores límite sobre las entradas de la API,
y casos funcionales del agente. No miran el código: solo entrada → salida esperada.
Los identificadores CN-xx coinciden con las tablas del anexo de pruebas.
"""
from datetime import date, timedelta

import httpx
import pytest

from conftest import NOMBRE_PRUEBA

API = "http://localhost:8010/api"
N8N = "http://localhost:5678/webhook/mensaje-entrante"


@pytest.fixture(scope="module")
def cliente():
    try:
        httpx.get(f"{API}/health", timeout=5).raise_for_status()
    except Exception:
        pytest.skip("El sistema no está en ejecución (docker compose up -d)")
    with httpx.Client(base_url=API, timeout=180) as c:
        yield c


def chat(cliente, mensaje, lead_id=None, **extra):
    return cliente.post("/agente/chat", json={"mensaje": mensaje, "lead_id": lead_id, "nombre": NOMBRE_PRUEBA,
                                               "canal": "WhatsApp", **extra})


def conversar(cliente, mensajes):
    """Envía varios mensajes en la misma conversación y devuelve la última respuesta."""
    lead_id, r = None, None
    for m in mensajes:
        r = chat(cliente, m, lead_id).json()
        lead_id = r["lead_id"]
    return r


def ddmm(f: date) -> str:
    return f"{f.day}/{f.month}"


# ======================= Particiones y límites: POST /api/agente/chat =======================
@pytest.mark.parametrize("caso, cuerpo, esperado", [
    ("CN-01 válida: mensaje normal", {"mensaje": "Hola"}, 200),
    ("CN-02 límite válido: mensaje de 1000 caracteres", {"mensaje": "a" * 1000}, 200),
    ("CN-03 límite no válido: mensaje de 1001 caracteres", {"mensaje": "a" * 1001}, 422),
    ("CN-04 no válida: mensaje vacío", {"mensaje": ""}, 400),
    ("CN-05 no válida: mensaje solo con espacios", {"mensaje": "   "}, 400),
    ("CN-06 no válida: sin campo mensaje", {}, 422),
    ("CN-07 límite válido: nombre de 120 caracteres", {"mensaje": "Hola", "nombre": "N" * 120}, 200),
    ("CN-08 límite no válido: nombre de 121 caracteres", {"mensaje": "Hola", "nombre": "N" * 121}, 422),
    ("CN-09 límite no válido: teléfono de 21 caracteres", {"mensaje": "Hola", "telefono": "9" * 21}, 422),
])
def test_chat_validacion(cliente, record_property, caso, cuerpo, esperado):
    cuerpo = {"nombre": NOMBRE_PRUEBA, "canal": "WhatsApp", **cuerpo}
    r = cliente.post("/agente/chat", json=cuerpo)
    record_property("obtenido", f"HTTP {r.status_code}")
    assert r.status_code == esperado


# ======================= Particiones: leads, oportunidades, reservas, reportes =======================
def test_cn10_lead_inexistente(cliente, record_property):
    r = cliente.get("/leads/999999")
    record_property("obtenido", f"HTTP {r.status_code}")
    assert r.status_code == 404


def test_cn11_filtro_periodo(cliente, record_property):
    leads = cliente.get("/leads", params={"periodo": "PRE"}).json()
    record_property("obtenido", f"{len(leads)} leads, todos PRE: {all(l['periodo'] == 'PRE' for l in leads)}")
    assert leads and all(l["periodo"] == "PRE" for l in leads)


@pytest.fixture(scope="module")
def conversacion_con_oportunidad(cliente):
    return conversar(cliente, ["¿Cuánto cuesta la laptop Lenovo IdeaPad?"])


@pytest.mark.parametrize("caso, etapa, esperado", [
    ("CN-12 válida: etapa del embudo", "Calificado", 200),
    ("CN-13 no válida: etapa inexistente", "Enviada", 400),
])
def test_mover_oportunidad(cliente, conversacion_con_oportunidad, record_property, caso, etapa, esperado):
    op_id = conversacion_con_oportunidad["oportunidad"]["id"]
    r = cliente.patch(f"/oportunidades/{op_id}", json={"etapa": etapa})
    record_property("obtenido", f"HTTP {r.status_code}")
    assert r.status_code == esperado


def test_cn14_oportunidad_inexistente(cliente, record_property):
    r = cliente.patch("/oportunidades/999999", json={"etapa": "Ganada"})
    record_property("obtenido", f"HTTP {r.status_code}")
    assert r.status_code == 404


@pytest.mark.parametrize("caso, ruta, esperado", [
    ("CN-15 válida: reporte OE1", "/reportes/oe1", 200),
    ("CN-16 válida: reporte OE2", "/reportes/oe2", 200),
    ("CN-17 válida: reporte OE3", "/reportes/oe3", 200),
    ("CN-18 no válida: reporte inexistente", "/reportes/oe9", 404),
    ("CN-19 válida: ficha de registro en CSV", "/reportes/ficha.csv", 200),
])
def test_reportes(cliente, record_property, caso, ruta, esperado):
    r = cliente.get(ruta)
    record_property("obtenido", f"HTTP {r.status_code}")
    assert r.status_code == esperado


# ======================= Funcionales del agente =======================
def test_cn20_precio_exacto_del_catalogo(cliente, conversacion_con_oportunidad, record_property):
    r = conversacion_con_oportunidad
    record_property("obtenido", f"precio S/ 2,199.00 en la respuesta: {'2,199' in r['respuesta']}; "
                                f"oportunidad: {r['oportunidad']['etapa']}")
    assert "2,199" in r["respuesta"] and r["oportunidad"]["monto"] == 2199


def test_cn21_producto_fuera_de_catalogo(cliente, record_property):
    r = conversar(cliente, ["¿Tienen el iPhone 16 Pro?"])
    record_property("obtenido", f"oportunidad: {r['oportunidad']}")
    assert r["oportunidad"] is None


def test_cn22_no_acepta_tarjeta(cliente, record_property):
    r = conversar(cliente, ["¿Puedo pagar con tarjeta en cuotas?"])
    texto = r["respuesta"].lower()
    record_property("obtenido", r["respuesta"][:160])
    assert "yape" in texto or "transferencia" in texto


def test_cn23_cierre_con_resumen_y_cuenta(cliente, record_property):
    r = conversar(cliente, ["precio de la laptop Lenovo IdeaPad y el mouse Logitech",
                            "quiero comprar la laptop y el mouse",
                            "Lo recojo en tienda y pago por transferencia al BCP"])
    texto = r["respuesta"]
    record_property("obtenido", "resumen con TOTAL S/ 2,288.00 y CCI del BCP" if
                    "TOTAL A PAGAR: S/ 2,288.00" in texto and "00200000000000000000" in texto else texto[:200])
    assert "TOTAL A PAGAR: S/ 2,288.00" in texto and "00200000000000000000" in texto


def test_cn24_desinteres_baja_el_score(cliente, record_property):
    antes = conversar(cliente, ["¿Cuánto cuesta el monitor LG?"])
    despues = chat(cliente, "está caro, lo voy a pensar", antes["lead_id"]).json()
    record_property("obtenido", f"score {antes['score']} → {despues['score']}")
    assert despues["score"] < antes["score"]


def test_cn25_pedir_asesor_deriva_al_vendedor(cliente, record_property):
    r = conversar(cliente, ["quiero hablar con un asesor"])
    detalle = cliente.get(f"/leads/{r['lead_id']}").json()
    manuales = [s for s in detalle["seguimientos_detalle"] if s["tipo"] == "Manual" and s["estado"] == "pendiente"]
    record_property("obtenido", f"{len(manuales)} seguimiento(s) manual(es) pendiente(s)")
    assert len(manuales) == 1


# ======================= Valores límite: fecha de reserva =======================
HOY = date.today()
LIMITE = HOY + timedelta(days=7 if (HOY + timedelta(days=7)).weekday() != 6 else 6)


@pytest.mark.parametrize("caso, fecha, registra", [
    ("CN-26 límite no válido: ayer", HOY - timedelta(days=1), False),
    ("CN-27 límite válido: último día permitido (hoy + 7)", LIMITE, True),
    ("CN-28 límite no válido: hoy + 8 días", HOY + timedelta(days=8), False),
    ("CN-29 no válida: domingo", HOY + timedelta(days=(6 - HOY.weekday()) % 7 or 7), False),
])
def test_reserva_fechas(cliente, record_property, caso, fecha, registra):
    r = conversar(cliente, ["Quiero separar el mouse Logitech", f"lo recojo el {ddmm(fecha)}"])
    record_property("obtenido", f"fecha {fecha:%d/%m} → reserva {'registrada' if r['reserva'] else 'no registrada'}")
    assert (r["reserva"] is not None) == registra


def test_cn30_reserva_adelanto_y_estado(cliente, record_property):
    r = conversar(cliente, ["Quiero separar el teclado Redragon y el mouse Logitech", "el martes"])
    reserva = r["reserva"]
    pagada = cliente.patch(f"/reservas/{reserva['id']}", json={"estado": "Pagada"})
    invalida = cliente.patch(f"/reservas/{reserva['id']}", json={"estado": "Entregada"})
    record_property("obtenido", f"adelanto S/ {reserva['adelanto']:.2f}; Pagada → HTTP {pagada.status_code}; "
                                f"estado inválido → HTTP {invalida.status_code}")
    assert reserva["adelanto"] == 50 and pagada.status_code == 200 and invalida.status_code == 400


def test_cn31_recogida_cierra_venta(cliente, record_property):
    r = conversar(cliente, ["Quiero separar el monitor LG", "el martes"])
    cliente.patch(f"/reservas/{r['reserva']['id']}", json={"estado": "Recogida"})
    etapa = cliente.get(f"/leads/{r['lead_id']}").json()["oportunidades"][0]["etapa"]
    record_property("obtenido", f"oportunidad en etapa {etapa}")
    assert etapa == "Ganada"


# ======================= Integración con n8n =======================
def test_cn32_entrada_por_webhook_n8n(record_property):
    try:
        r = httpx.post(N8N, json={"mensaje": "Hola, ¿tienen webcams?", "nombre": NOMBRE_PRUEBA, "canal": "WhatsApp"},
                       timeout=180)
    except httpx.ConnectError:
        pytest.skip("n8n no está en ejecución (docker compose up -d)")  # igual que las demás de caja negra
    except Exception as e:
        pytest.fail(f"n8n no responde: {e}")
    datos = r.json()
    record_property("obtenido", f"HTTP {r.status_code}; ejecución n8n #{datos.get('n8n_ejecucion')}")
    assert r.status_code == 200 and datos.get("n8n_ejecucion") and datos.get("respuesta")
