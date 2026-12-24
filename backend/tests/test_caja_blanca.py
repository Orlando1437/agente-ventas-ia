"""Pruebas de caja blanca del agente de ventas.

Técnica: camino básico (McCabe). Cada caso recorre un camino independiente del grafo de flujo
de la función; los identificadores CB-xx coinciden con las tablas del anexo de pruebas.
"""
from datetime import date

import pytest

from app.agent import (bloque_datos_pago, buscar_productos, clasificar, detectar_intenciones, entrega_pedido,
                       extraer_fecha, items_pedido, limpiar_cierre, problema_fecha)
from app.models import Interaccion, Lead

HOY = date(2026, 11, 14)  # sábado: fecha fija para que las pruebas no dependan del día en que se corren


# ---------- clasificar(score) · V(G) = 3 ----------
@pytest.mark.parametrize("caso, score, esperado", [
    ("CB-01 camino 1: score >= 70", 85, "Caliente"),
    ("CB-02 camino 2: 40 <= score < 70", 55, "Tibio"),
    ("CB-03 camino 3: score < 40", 20, "Frío"),
    ("CB-04 límite: score = 70", 70, "Caliente"),
    ("CB-05 límite: score = 69", 69, "Tibio"),
    ("CB-06 límite: score = 40", 40, "Tibio"),
    ("CB-07 límite: score = 39", 39, "Frío"),
])
def test_clasificar(caso, score, esperado):
    assert clasificar(score) == esperado


# ---------- problema_fecha(f, hoy) · V(G) = 4 ----------
@pytest.mark.parametrize("caso, fecha, esperado", [
    ("CB-08 camino 1: fecha pasada", date(2026, 11, 13), "esa fecha ya pasó"),
    ("CB-09 camino 2: más de 7 días", date(2026, 11, 24), "solo se puede reservar hasta 7 días adelante"),
    ("CB-10 camino 3: domingo", date(2026, 11, 15), "los domingos la tienda está cerrada"),
    ("CB-11 camino 4: fecha válida", date(2026, 11, 17), None),
    ("CB-12 límite: hoy", date(2026, 11, 14), None),
    ("CB-13 límite: hoy + 7 días", date(2026, 11, 21), None),
])
def test_problema_fecha(caso, fecha, esperado):
    assert problema_fecha(fecha, HOY) == esperado


# ---------- bloque_datos_pago(mensaje, respuesta) · V(G) = 4 ----------
def test_cb14_banco_especifico():
    """CB-14 camino 1: el cliente nombra un banco → solo esa cuenta."""
    bloque = bloque_datos_pago("pago por transferencia al BCP")
    assert bloque.startswith("Datos para tu transferencia")
    assert "BCP" in bloque and "Interbank" not in bloque


def test_cb15_transferencia_sin_banco():
    """CB-15 camino 1 (otra condición): transferencia sin banco → todas las cuentas."""
    bloque = bloque_datos_pago("quiero pagar por transferencia")
    assert all(b in bloque for b in ("BCP", "Interbank", "BBVA", "Scotiabank"))


def test_cb16_yape():
    """CB-16 camino 2: Yape o Plin → número de Yape/Plin."""
    assert bloque_datos_pago("te pago por yape").startswith("Yape o Plin:")


def test_cb17_respuesta_promete_datos():
    """CB-17 camino 3: el cliente no eligió medio, pero la respuesta promete los datos → todos los medios."""
    bloque = bloque_datos_pago("recojo en tienda", "A continuación te muestro los datos para pagar.")
    assert "Yape o Plin" in bloque and "BCP" in bloque


def test_cb18_sin_datos_de_pago():
    """CB-18 camino 4: ni el cliente ni la respuesta hablan de pagar → no agrega nada."""
    assert bloque_datos_pago("hola, ¿qué horario tienen?", "Atendemos de 9 a 19 h.") is None


# ---------- extraer_fecha(texto, hoy) · V(G) = 8 ----------
@pytest.mark.parametrize("caso, texto, esperado", [
    ("CB-19 camino 1: pasado mañana", "lo recojo pasado mañana", date(2026, 11, 16)),
    ("CB-20 camino 2: formato dd/mm", "para el 17/11", date(2026, 11, 17)),
    ("CB-21 camino 3: día de mes", "el 19 de noviembre", date(2026, 11, 19)),
    ("CB-22 camino 4: el día N", "el día 18", date(2026, 11, 18)),
    ("CB-23 camino 5: día de la semana", "el martes", date(2026, 11, 17)),
    ("CB-24 camino 6: mañana", "mañana paso", date(2026, 11, 15)),
    ("CB-25 camino 7: hoy", "hoy en la tarde", date(2026, 11, 14)),
    ("CB-26 camino 8: sin fecha", "quiero reservar", None),
    ("CB-27 rama interna: el día N ya pasó → mes siguiente", "el día 3", date(2026, 12, 3)),
    ("CB-28 rama interna: dd/mm ya pasado → año siguiente", "el 2/1", date(2027, 1, 2)),
    ("CB-29 rama interna: fecha imposible", "el 31/02", None),
    ("CB-30 rama interna: 'en la mañana' no es mañana", "el lunes en la mañana", date(2026, 11, 16)),
])
def test_extraer_fecha(caso, texto, esperado):
    assert extraer_fecha(texto, HOY) == esperado


# ---------- Otras unidades del agente ----------
@pytest.mark.parametrize("caso, texto, esperado", [
    ("CB-31 intención de precio", "¿cuánto cuesta la laptop?", "precio"),
    ("CB-32 desinterés tiene prioridad", "gracias, lo voy a pensar", "desinteres"),
    ("CB-33 reserva", "sepárame el mouse", "reserva"),
    ("CB-34 sin intención conocida", "ok", "consulta"),
])
def test_detectar_intenciones(caso, texto, esperado):
    assert detectar_intenciones(texto)[0] == esperado


def test_cb35_limpiar_cierre_quita_montos_y_cuentas():
    """CB-35: el texto del modelo pierde montos, cuentas y promesas de QR; queda la introducción."""
    texto = "Perfecto, aquí tienes los datos. Cuenta: 191-1911911911. El total es S/ 104.00. Escanea el código QR."
    assert limpiar_cierre(texto, permitir_asesor=False) == "Perfecto, aquí tienes los datos."


def test_cb36_limpiar_cierre_texto_vacio():
    """CB-36: si todo el texto era prohibido, usa la introducción por defecto."""
    assert limpiar_cierre("Total: S/ 50.00", permitir_asesor=False).startswith("Perfecto, a continuación")


@pytest.mark.parametrize("caso, mensaje, subtotal, esperado", [
    ("CB-37 recojo en tienda", "lo recojo en tienda", 300, ("Recojo en tienda", 0)),
    ("CB-38 delivery Lima con costo", "envíamelo a mi casa", 89, ("Delivery en Lima", 15)),
    ("CB-39 delivery gratis desde S/ 500", "envíamelo a mi casa", 600, ("Delivery en Lima", 0)),
    ("CB-40 provincia", "es para Arequipa", 89, ("Envío a provincia (desde)", 25)),
    ("CB-41 entrega no elegida", "ok gracias", 89, ("Entrega por confirmar", None)),
])
def test_entrega_pedido(caso, mensaje, subtotal, esperado):
    lead = Lead(interacciones=[Interaccion(emisor="cliente", mensaje=mensaje)])
    assert entrega_pedido(lead, subtotal) == esperado


# ---------- Unidades que consultan el catálogo (MySQL) ----------
@pytest.mark.parametrize("caso, texto, esperado", [
    ("CB-42 dos productos en un mensaje", "precio de la laptop Lenovo y el mouse Logitech",
     ["Laptop Lenovo IdeaPad Slim 3 Ryzen 5", "Mouse Logitech G203 Lightsync"]),
    ("CB-43 palabra genérica no suma producto", "audífonos gamer", ["Audífonos HyperX Cloud Stinger 2"]),
    ("CB-44 solo palabra genérica", "laptop gamer", ["Laptop ASUS TUF Gaming F15 RTX 4050"]),
    ("CB-45 sin productos", "hola", []),
])
def test_buscar_productos(db, caso, texto, esperado):
    assert [p.nombre for p in buscar_productos(db, texto)] == esperado


def test_cb46_items_pedido_cuadra_con_catalogo(db):
    """CB-46: el pedido se desglosa en productos con su precio de catálogo."""
    assert items_pedido(db, "Teclado mecánico Redragon Kumara K552 + Mouse Logitech G203 Lightsync", 248) == [
        ("Teclado mecánico Redragon Kumara K552", 159.0), ("Mouse Logitech G203 Lightsync", 89.0)]


def test_cb47_items_pedido_no_cuadra(db):
    """CB-47: si el monto no coincide con el catálogo, una sola línea con el total."""
    assert items_pedido(db, "Producto desconocido", 100) == [("Producto desconocido", 100)]


# ---------- atender_mensaje: flujo completo por el camino de reglas (sin LLM) ----------
def _conversar(db, mensajes):
    from app.agent import atender_mensaje
    from conftest import NOMBRE_PRUEBA
    lead_id, r = None, None
    for m in mensajes:
        r = atender_mensaje(db, m, lead_id, NOMBRE_PRUEBA, "", "WhatsApp")
        lead_id = r["lead_id"]
    return r


def test_cb48_consulta_crea_lead_y_oportunidad(db):
    """CB-48: primer mensaje con precio → lead nuevo, tiempo de respuesta medido y oportunidad en Cotización."""
    r = _conversar(db, ["¿Cuánto cuesta la laptop Lenovo IdeaPad?"])
    assert r["motor"].startswith("Reglas") and r["intencion"] == "precio"
    assert r["oportunidad"]["etapa"] == "Cotización" and r["oportunidad"]["monto"] == 2199


def test_cb49_compra_y_pago_agrega_datos(db):
    """CB-49: compra y luego pago por Yape → oportunidad en Negociación y datos de pago en la respuesta."""
    r = _conversar(db, ["precio del mouse Logitech", "lo quiero", "pago por yape"])
    assert r["oportunidad"]["etapa"] == "Negociación" and r["clasificacion"] == "Caliente"
    assert "Yape" in r["respuesta"]


def test_cb50_reserva_con_fecha_valida(db):
    """CB-50: reserva con día válido → registra la reserva con adelanto y el resumen."""
    r = _conversar(db, ["Quiero separar el monitor LG", "el martes"])
    assert r["reserva"]["adelanto"] == 50
    assert "Resumen de tu reserva" in r["respuesta"]


def test_cb51_reserva_sin_fecha_pregunta_el_dia(db):
    """CB-51: reserva sin día → no registra y pregunta qué día recogerá."""
    r = _conversar(db, ["Quiero separar el monitor LG"])
    assert r["reserva"] is None and "día" in r["respuesta"]


def test_cb52_asesor_y_desinteres(db):
    """CB-52: pedir asesor deja seguimiento manual; desistir resta 30 puntos."""
    r = _conversar(db, ["¿cuánto cuesta el teclado Redragon?", "quiero hablar con un asesor"])
    pasos = " ".join(" ".join(p["detalle"]) for p in r["traza"])
    assert "Derivado a un asesor" in pasos
    antes = r["score"]
    r2 = _conversar(db, ["¿cuánto cuesta el teclado Redragon?", "está caro, lo voy a pensar"])
    assert r2["score"] < antes
