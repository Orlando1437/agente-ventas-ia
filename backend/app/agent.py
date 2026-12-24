"""Agente inteligente de ventas: detección de intenciones, lead scoring y respuesta.

La respuesta la redacta un modelo de lenguaje local (Qwen3 14B en Ollama); si no está disponible,
usa Claude cuando hay ANTHROPIC_API_KEY y, como respaldo final, reglas sobre el catálogo.
Las reglas siempre clasifican la intención, puntúan al lead y gestionan la oportunidad.
"""
import os
import re
import time
import unicodedata
from datetime import date, datetime, timedelta

import httpx
from sqlalchemy.orm import Session

from .models import Interaccion, Lead, Oportunidad, Producto, Reserva, Seguimiento

EMPRESA = os.getenv("EMPRESA_NOMBRE", "TecnoMarket Lima")
PERIODO_ACTUAL = os.getenv("PERIODO_ACTUAL", "POST")
SEGUIMIENTO_MINUTOS = int(os.getenv("SEGUIMIENTO_MINUTOS", "1440"))
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
OLLAMA_URL = os.getenv("OLLAMA_URL", "").strip().rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:14b")
OLLAMA_NOMBRE = os.getenv("OLLAMA_NOMBRE", "Qwen3 14B (Ollama)")

# Datos de pago de la MYPE (.env). Los valores por defecto son de ejemplo, con ceros.
PAGO_TITULAR = os.getenv("PAGO_TITULAR", "TecnoMarket Lima S.A.C.")
PAGO_YAPE_PLIN = os.getenv("PAGO_YAPE_PLIN", "900 000 000")
PAGO_CUENTAS = [c.strip() for c in os.getenv(
    "PAGO_CUENTAS",
    "BCP: cuenta corriente en soles 000-0000000-0-00, CCI 00200000000000000000;"
    "Interbank: cuenta corriente en soles 000-0000000000, CCI 00300000000000000000;"
    "BBVA: cuenta corriente en soles 0011-0000-0000000000, CCI 01100000000000000000;"
    "Scotiabank: cuenta corriente en soles 000-0000000, CCI 00900000000000000000",
).split(";") if c.strip()]
RECOJO_TIENDA = os.getenv("RECOJO_TIENDA", "true").lower() == "true"
DIRECCION_TIENDA = "Av. Garcilaso de la Vega 1348, Cercado de Lima"
# Reserva: el cliente separa con un adelanto (se descuenta del total) y recoge en tienda el día que indica
RESERVA_ADELANTO = float(os.getenv("RESERVA_ADELANTO", "50"))
RESERVA_DIAS_MAX = int(os.getenv("RESERVA_DIAS_MAX", "7"))
# Tarifas de envío (.env). Valores por defecto de ejemplo: confirmar con la MYPE.
ENVIO_GRATIS_DESDE = float(os.getenv("ENVIO_GRATIS_DESDE", "500"))
ENVIO_COSTO_LIMA = float(os.getenv("ENVIO_COSTO_LIMA", "15"))
ENVIO_COSTO_PROVINCIA = float(os.getenv("ENVIO_COSTO_PROVINCIA", "25"))


def texto_envios() -> str:
    return (f"Delivery en Lima Metropolitana en 24-48 h: S/ {ENVIO_COSTO_LIMA:,.2f}, gratis en compras desde "
            f"S/ {ENVIO_GRATIS_DESDE:,.2f}. Envío a provincia por Olva o Shalom en 2-4 días hábiles: desde "
            f"S/ {ENVIO_COSTO_PROVINCIA:,.2f} según el destino (también gratis desde S/ {ENVIO_GRATIS_DESDE:,.2f}).")


BANCOS = {"bcp": "BCP", "interbank": "Interbank", "bbva": "BBVA", "scotiabank": "Scotiabank"}


PROMESA_DATOS = ("a continuacion", "datos para pagar", "datos de pago", "datos para el pago", "datos para realizar")


def bloque_datos_pago(mensaje: str, respuesta: str = "") -> str | None:
    """Datos de pago exactos (desde la configuración) según lo que pidió el cliente.

    El LLM nunca escribe números de cuenta: el sistema los agrega para evitar errores o datos inventados.
    Si el cliente no eligió medio pero la respuesta promete los datos, se agregan todos los medios.
    """
    t = normalizar(mensaje)
    elegidos = [c for c in PAGO_CUENTAS for clave, banco in BANCOS.items() if clave in t and c.startswith(banco)]
    if elegidos or any(k in t for k in ("transfer", "deposit", "cuenta", "cci", "numero de cuenta")):
        lineas = "\n".join(f"• {c}" for c in (elegidos or PAGO_CUENTAS))
        return f"Datos para tu transferencia o depósito a nombre de {PAGO_TITULAR}:\n{lineas}"
    if "yape" in t or "plin" in t:
        return f"Yape o Plin: {PAGO_YAPE_PLIN} (a nombre de {PAGO_TITULAR})"
    r = normalizar(respuesta)
    if any(k in r for k in PROMESA_DATOS) and any(k in r for k in ("pag", "yape", "transfer")):
        lineas = "\n".join(f"• {c}" for c in PAGO_CUENTAS)
        return (f"Datos para pagar a nombre de {PAGO_TITULAR}:\n• Yape o Plin: {PAGO_YAPE_PLIN}\n"
                f"Transferencia o depósito:\n{lineas}")
    return None


def texto_medios_pago() -> str:
    cuentas = "\n".join(f"- {c}" for c in PAGO_CUENTAS)
    return f"Yape o Plin al {PAGO_YAPE_PLIN}, o transferencia/depósito a nombre de {PAGO_TITULAR}:\n{cuentas}"

INTENCIONES = {
    # El desinterés va primero: "lo voy a pensar, gracias" es desinterés, no una despedida neutra
    "desinteres": ["lo voy a pensar", "lo pienso", "lo pensare", "lo dejo", " caro", "no gracias", "no me interesa",
                   "solo estaba viendo", "solo miraba", "mas adelante", "despues veo", "otro dia", "por ahora no"],
    "reserva": ["reserva", "separar", "separo", "separa", "separame", "apartar", "aparta", "apartame"],
    "compra": ["comprar", "lo llevo", "la llevo", "pedido", "quiero uno", "quiero el",
               "quiero la", "quiero los", "quiero las", "los dos", "las dos", "me lo llevo", "me la llevo",
               "lo quiero", "la quiero"],
    "pago": ["pago", "pagar", "yape", "plin", "tarjeta", "transferencia", "cuotas", "efectivo"],
    "precio": ["precio", "cuanto", "cuesta", "costo", "vale", "cotizacion", "cotizar"],
    "stock": ["stock", "disponible", "tienen", "hay ", "queda", "disponibilidad"],
    "envio": ["envio", "delivery", "despacho", "llega", "entrega", "provincia"],
    "garantia": ["garantia", "devolucion", "falla"],
    "catalogo": ["catalogo", "productos", "que venden", "ofertas", "modelos", "recomienda", "recomiendas"],
    "horario": ["horario", "atienden", "direccion", "tienda fisica", "ubicacion", "donde estan"],
    "humano": ["asesor", "humano", "persona", "vendedor"],
    "saludo": ["hola", "buenas", "buenos dias", "que tal"],
    "despedida": ["gracias", "chau", "adios", "hasta luego"],
}
PRIORIDAD = list(INTENCIONES.keys())
PUNTOS = {"compra": 30, "reserva": 25, "pago": 25, "precio": 15, "stock": 10, "envio": 10,
          "garantia": 5, "catalogo": 5, "humano": 5, "producto": 10, "desinteres": -30}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def detectar_intenciones(texto: str) -> list[str]:
    t = f" {normalizar(texto)} "
    encontradas = [i for i, claves in INTENCIONES.items() if any(k in t for k in claves)]
    return sorted(encontradas, key=PRIORIDAD.index) or ["consulta"]


CLAVES_GENERICAS = {"gamer", "gaming", "disco", "memoria", "camara", "wifi", "auriculares", "mecanico", "curvo"}


def buscar_productos(db: Session, texto: str) -> list[Producto]:
    """Productos mencionados en el mensaje, del más al menos evidente.

    Las palabras clave se comparan como palabras completas y se ignoran las solo numéricas
    ("27" coincidiría con fechas). Cuenta todo producto nombrado por una palabra propia
    ("lenovo", "asus", "mouse"); los que solo coinciden por una palabra genérica se descartan
    si hay otro mejor (p. ej. "audífonos gamer" no debe sumar la laptop "gamer").
    """
    t = normalizar(texto)
    puntuados = []
    for p in db.query(Producto).all():
        claves = [normalizar(k.strip()) for k in (p.palabras_clave or "").split(",") if k.strip()]
        halladas = [k for k in claves if not k.isdigit() and re.search(rf"(?<!\w){re.escape(k)}(?!\w)", t)]
        if halladas:
            puntuados.append((sum(len(k) for k in halladas), any(k not in CLAVES_GENERICAS for k in halladas), p))
    puntuados.sort(key=lambda x: -x[0])
    propios = [p for _, propia, p in puntuados if propia]
    return propios or [p for _, _, p in puntuados[:1]]


def buscar_producto(db: Session, texto: str) -> Producto | None:
    productos = buscar_productos(db, texto)
    return productos[0] if productos else None


def clasificar(score: int) -> str:
    if score >= 70:
        return "Caliente"
    if score >= 40:
        return "Tibio"
    return "Frío"


def soles(monto: float) -> str:
    return f"S/ {monto:,.2f}"


DIAS_SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
NOMBRE_DIA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre",
         "noviembre", "diciembre"]


def fecha_texto(f: date) -> str:
    return f"{NOMBRE_DIA[f.weekday()]} {f.day} de {MESES[f.month - 1]}"


def extraer_fecha(texto: str, hoy: date) -> date | None:
    """Día de recojo escrito por el cliente: "mañana", "el sábado", "7/11", "7 de noviembre", "el día 7"."""
    t = normalizar(texto).replace("septiembre", "setiembre")

    def con_anio(dia: int, mes: int, anio: int | None = None) -> date | None:
        try:
            f = date(anio or hoy.year, mes, dia)
        except ValueError:
            return None
        return f.replace(year=f.year + 1) if anio is None and f < hoy else f

    if "pasado manana" in t:
        return hoy + timedelta(days=2)
    if m := re.search(r"\b(\d{1,2})\s*[/-]\s*(\d{1,2})(?:\s*[/-]\s*(\d{2,4}))?\b", t):
        anio = int(m[3]) if m[3] else None
        return con_anio(int(m[1]), int(m[2]), anio + 2000 if anio and anio < 100 else anio)
    if m := re.search(rf"\b(\d{{1,2}})\s+de\s+({'|'.join(MESES)})\b", t):
        return con_anio(int(m[1]), MESES.index(m[2]) + 1)
    if m := re.search(r"\bdia\s+(\d{1,2})\b", t):
        # "el día 3": de este mes, o del siguiente si ese día ya pasó
        dia, mes, anio = int(m[1]), hoy.month, hoy.year
        if dia < hoy.day:
            mes, anio = (1, anio + 1) if mes == 12 else (mes + 1, anio)
        return con_anio(dia, mes, anio)
    for i, d in enumerate(DIAS_SEMANA):
        if re.search(rf"\b{d}\b", t):
            return hoy + timedelta(days=(i - hoy.weekday()) % 7 or 7)
    if re.search(r"(?<!la )\bmanana\b", t):
        return hoy + timedelta(days=1)
    if re.search(r"\bhoy\b", t):
        return hoy
    return None


def problema_fecha(f: date, hoy: date) -> str | None:
    if f < hoy:
        return "esa fecha ya pasó"
    if f > hoy + timedelta(days=RESERVA_DIAS_MAX):
        return f"solo se puede reservar hasta {RESERVA_DIAS_MAX} días adelante"
    if f.weekday() == 6:
        return "los domingos la tienda está cerrada"
    return None


RESUMEN_TITULO = "🧾 Resumen de tu"  # el chat del sistema dibuja como cuadro el bloque que empieza así
CIUDADES_PROVINCIA = ("provincia", "arequipa", "trujillo", "cusco", "piura", "chiclayo", "ica", "huancayo", "tacna",
                      "puno", "iquitos", "cajamarca", "chimbote", "ayacucho", "huaraz", "tarapoto", "pucallpa")


def items_pedido(db: Session, titulo: str, monto: float) -> list[tuple[str, float]]:
    """Productos del pedido con su precio; si el título no cuadra con el catálogo, una sola línea con el monto."""
    nombres = titulo.split(" + ")
    precios = {p.nombre: p.precio for p in db.query(Producto).filter(Producto.nombre.in_(nombres))}
    items = [(n, precios[n]) for n in nombres if n in precios]
    return items if len(items) == len(nombres) and abs(sum(p for _, p in items) - monto) < 0.01 else [(titulo, monto)]


def entrega_pedido(lead: Lead, subtotal: float) -> tuple[str, float | None]:
    """Entrega elegida por el cliente (la última que mencionó) y su costo; None si aún no la eligió."""
    gratis = subtotal >= ENVIO_GRATIS_DESDE
    for it in reversed(lead.interacciones):
        if it.emisor != "cliente":
            continue
        t = normalizar(it.mensaje)
        if re.search(r"recoj|recog|en tienda", t):
            return "Recojo en tienda", 0
        if any(re.search(rf"\b{c}\b", t) for c in CIUDADES_PROVINCIA):
            return ("Envío a provincia", 0) if gratis else ("Envío a provincia (desde)", ENVIO_COSTO_PROVINCIA)
        if re.search(r"delivery|envio|envia|domicilio|direccion|\bcasa\b", t):
            return ("Delivery en Lima", 0) if gratis else ("Delivery en Lima", ENVIO_COSTO_LIMA)
    return "Entrega por confirmar", None


def resumen_pedido(db: Session, titulo: str, monto: float, entrega: str, costo: float | None,
                   adelanto: float | None = None, encabezado: str = "pedido") -> str:
    lineas = [f"{RESUMEN_TITULO} {encabezado}"]
    lineas += [f"{n}. {nombre}: {soles(precio)}" for n, (nombre, precio) in enumerate(items_pedido(db, titulo, monto), 1)]
    total = monto + (costo or 0)
    lineas += [f"Subtotal: {soles(monto)}",
               f"{entrega}: " + ("por confirmar" if costo is None else "sin costo" if costo == 0 else soles(costo)),
               f"TOTAL A PAGAR: {soles(total)}"]
    if adelanto:
        lineas += [f"Adelanto para reservar: {soles(adelanto)}", f"Saldo al recoger: {soles(max(total - adelanto, 0))}"]
    return "\n".join(lineas)


CIERRE_PROHIBIDO = re.compile(r"S/|\d{3,}|^\s*[-•*]|^\s*(cuenta|cci|nombre|titular|banco|total|subtotal|env[ií]o)\b"
                              r"|\bqr\b|c[oó]digo|escane|enlace|link|🧾|^\d+\.$|a nombre de|sin costo", re.I)
# Inicio de los bloques que agrega el sistema debajo de la respuesta del modelo
BLOQUE_SISTEMA = re.compile(r"\n\n(?=🧾 Resumen de tu|Datos para|Yape o Plin:)")


def limpiar_cierre(texto: str, permitir_asesor: bool) -> str:
    """Cuando el sistema agrega el resumen y los datos de pago, el texto del modelo queda solo como introducción:
    se quitan las frases con montos, cuentas o listas (pueden estar mal o ser inventadas) y promesas que no
    existen (QR, códigos, enlaces)."""
    frases = []
    for linea in texto.splitlines():
        for f in re.split(r"(?<=[.!?])\s+", linea.strip()):
            if f and not CIERRE_PROHIBIDO.search(f) and (permitir_asesor or "asesor" not in f.lower()):
                frases.append(re.sub(r":$", ".", f))
    limpio = " ".join(frases).strip()
    return limpio or "Perfecto, a continuación tienes el resumen de tu pedido y los datos para pagar."


def bloque_reserva(db: Session, r: Reserva) -> str:
    lineas = "\n".join(f"• {c}" for c in PAGO_CUENTAS)
    resumen = resumen_pedido(db, r.titulo, r.monto_total, f"Recojo en tienda el {fecha_texto(r.fecha_recojo)}", 0,
                             r.adelanto, f"reserva N.° {r.id}")
    return (f"{resumen}\n\n"
            f"Recoges de 9:00 a 19:00 en {DIRECCION_TIENDA}.\n"
            f"Paga el adelanto a nombre de {PAGO_TITULAR}:\n• Yape o Plin: {PAGO_YAPE_PLIN}\n"
            f"Transferencia o depósito:\n{lineas}\n"
            "Envíanos la foto de la constancia por este chat para confirmar tu reserva.")


def respuesta_reglas(db: Session, intencion: str, producto: Producto | None, nombre: str) -> str:
    saludo = f"¡Hola {nombre.split()[0]}! " if nombre else "¡Hola! "
    if producto:
        ficha = f"{producto.nombre} a {soles(producto.precio)}"
        disponibilidad = (f"tenemos {producto.stock} unidades disponibles" if producto.stock > 0
                          else "por ahora está agotado, pero puedo avisarte cuando llegue")
    if intencion == "compra" and producto:
        entrega = "tu dirección de entrega (o si prefieres recoger en tienda)" if RECOJO_TIENDA else "tu dirección de entrega"
        return (f"¡Excelente elección! Te separo {ficha}. Para confirmar tu pedido necesito {entrega} "
                "y el medio de pago: Yape, Plin o transferencia bancaria. Un asesor validará tu pedido en breve.")
    if intencion == "pago":
        return (f"Puedes pagar con {texto_medios_pago()}\nNo aceptamos tarjetas de crédito ni débito. "
                "Cuando pagues, envíanos la foto de la constancia por este chat.")
    if intencion in ("precio", "stock") and producto:
        return (f"{saludo}{producto.nombre} está a {soles(producto.precio)}; {disponibilidad}. {producto.descripcion}. "
                "¿Deseas que te lo separe o prefieres que te envíe una cotización?")
    if intencion == "envio":
        return texto_envios()
    if intencion == "humano":
        return ("Claro, ya avisé a un asesor de ventas; te escribirá por este mismo chat en horario de atención "
                "(lunes a sábado de 9:00 a 19:00). Mientras tanto, ¿en qué producto estás interesado?")
    if intencion == "desinteres":
        return "Entiendo, no hay problema. Si más adelante quieres retomar tu compra, aquí estaré para ayudarte."
    if intencion == "garantia":
        return "Todos nuestros productos tienen garantía oficial de 12 meses y 7 días para cambios por falla de fábrica."
    if intencion == "horario":
        recojo = " También puedes recoger tu pedido ahí sin costo." if RECOJO_TIENDA else ""
        return (f"Atendemos de lunes a sábado de 9:00 a 19:00 en {DIRECCION_TIENDA}.{recojo} "
                "Por este chat te respondo las 24 horas.")
    if intencion == "despedida":
        return "¡Gracias por escribirnos! Si tienes otra consulta, aquí estaré para ayudarte."
    if intencion == "catalogo" or (intencion in ("precio", "stock") and not producto):
        top = db.query(Producto).filter(Producto.stock > 0).order_by(Producto.precio.desc()).limit(4).all()
        lista = "; ".join(f"{p.nombre} ({soles(p.precio)})" for p in top)
        return f"{saludo}Algunos de nuestros productos destacados: {lista}. ¿Qué producto buscas?"
    if producto:
        return f"{saludo}Sí, contamos con el {ficha}. ¿Quieres conocer el precio de envío o las formas de pago?"
    return (f"{saludo}Soy el asistente virtual de {EMPRESA}. Puedo darte precios, stock, formas de pago "
            "y separar tu pedido. ¿Qué producto estás buscando?")


def _prompt_sistema(db: Session, lead: Lead) -> str:
    catalogo = "\n".join(f"- {p.nombre}: {soles(p.precio)}, stock {p.stock}. {p.descripcion}"
                         for p in db.query(Producto).all())
    nombre = (lead.nombre or "").split()[0] if lead.nombre and lead.nombre != "Cliente web" else ""
    return (
        f"Eres el agente de ventas virtual de {EMPRESA}, una tienda de tecnología en Lima, Perú. "
        "Respondes en español peruano, cordial y en máximo 3 oraciones, sin markdown ni listas. "
        f"{f'El cliente se llama {nombre}. ' if nombre else ''}"
        "Usa solo este catálogo, con sus precios exactos en soles:\n"
        f"{catalogo}\n"
        f"Políticas de envío: {texto_envios()} Si el cliente pregunta por el envío, dile el costo que le "
        "corresponde según el monto de su compra. "
        + (f"Recojo en tienda: disponible sin costo en {DIRECCION_TIENDA}, de lunes a sábado de 9:00 a 19:00. "
           if RECOJO_TIENDA else f"Tienda en {DIRECCION_TIENDA}, lunes a sábado de 9:00 a 19:00; no hay recojo en tienda. ")
        + "Garantía de 12 meses.\n"
        "Medios de pago (los únicos aceptados): Yape, Plin y transferencia o depósito bancario. "
        "NO se aceptan tarjetas de crédito ni débito, ni pagos en cuotas; si el cliente lo pide, dilo con amabilidad "
        "y ofrece Yape, Plin o transferencia.\n"
        f"La MYPE tiene cuentas en {', '.join(c.split(':')[0] for c in PAGO_CUENTAS)}, y también recibe Yape y Plin. "
        "NUNCA escribas números de cuenta, CCI ni número de Yape/Plin: cuando el cliente elige su medio de pago, "
        "el sistema agrega automáticamente los datos exactos debajo de tu respuesta, junto con un resumen del pedido "
        "con cada producto, su precio y el total. En ese caso, solo di que a continuación tiene el resumen y los "
        "datos para pagar, sin repetir la lista de productos ni los montos. "
        "Nunca le pidas su número de cuenta, su tarjeta ni ningún dato bancario suyo. Después de pagar, "
        "debe enviar la foto de la constancia por este chat. No prometas enviar QR, enlaces de pago ni nada que no "
        "esté en estas políticas.\n"
        + (f"Reservas: el cliente puede separar productos con un adelanto de {soles(RESERVA_ADELANTO)}, que se "
           f"descuenta del total, y recogerlos en tienda de lunes a sábado dentro de los próximos {RESERVA_DIAS_MAX} "
           "días. Para reservar, el cliente debe decir qué día recogerá; si no lo dijo, pregúntale el día. "
           "Tú no registras la reserva ni escribes sus datos: el sistema la registra y agrega el detalle debajo.\n"
           if RECOJO_TIENDA else "No hay reservas con recojo en tienda.\n")
        + "Si el cliente quiere comprar, pide su dirección de entrega (o si prefiere recojo) y su medio de pago; cuando "
        "ya los dio, resume el pedido (productos, monto total incluido el envío si corresponde, entrega y pago) e "
        "indica el siguiente paso. No digas que el pedido está confirmado hasta que el cliente envíe la constancia. "
        "Si el cliente pide hablar con un asesor o una persona, NO digas que tú eres el asesor: dile que ya avisaste "
        "a un asesor de ventas, que le escribirá por este mismo chat en horario de atención, y mientras tanto "
        "ofrece ayudarle. "
        "Si preguntan por algo que no está en el catálogo, dilo y ofrece la alternativa más cercana. "
        "Si el mensaje del cliente está incompleto, pregúntale qué quiso decir; nunca escribas como si fueras el cliente. "
        "Nunca inventes productos, precios, stock ni datos de pago."
    )


def _historial(lead: Lead, mensaje: str) -> list[dict]:
    historial = []
    for it in lead.interacciones[-10:]:
        rol = "user" if it.emisor == "cliente" else "assistant"
        # Los bloques que agrega el sistema (resumen, datos de pago) no van al modelo: tendería a copiarlos
        texto = it.mensaje if rol == "user" else BLOQUE_SISTEMA.split(it.mensaje, 1)[0].strip() or "(datos del pedido)"
        if historial and historial[-1]["role"] == rol:
            historial[-1]["content"] += "\n" + texto
        else:
            historial.append({"role": rol, "content": texto})
    if not historial or historial[-1]["role"] != "user":
        historial.append({"role": "user", "content": mensaje})
    if historial[0]["role"] != "user":
        historial = historial[1:]
    return historial


def _ollama(sistema: str, historial: list[dict]) -> str | None:
    if not OLLAMA_URL:
        return None
    try:
        r = httpx.post(
            f"{OLLAMA_URL}/api/chat",
            json={"model": OLLAMA_MODEL, "stream": False, "think": False, "keep_alive": "24h",
                  "messages": [{"role": "system", "content": sistema}, *historial],
                  # num_predict holgado: la lista de cuentas bancarias no puede quedar cortada
                  "options": {"temperature": 0.3, "num_ctx": 4096, "num_predict": 500}},
            timeout=90,
        )
        r.raise_for_status()
        texto = r.json().get("message", {}).get("content", "")
        texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.S)
        texto = texto.replace("**", "")  # el chat y WhatsApp no interpretan markdown
        texto = re.sub(r"[ \t]+\n", "\n", texto)
        return texto.strip() or None
    except Exception:
        return None


def _claude(sistema: str, historial: list[dict]) -> str | None:
    if not ANTHROPIC_API_KEY:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": ANTHROPIC_MODEL, "max_tokens": 300, "system": sistema, "messages": historial},
            timeout=20,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or None
    except Exception:
        return None


def respuesta_ia(db: Session, lead: Lead, mensaje: str, contexto: str = "") -> tuple[str | None, str | None, dict]:
    """Prueba los modelos en orden: Ollama local, Claude (si hay API key).

    Devuelve (texto, motor, info); info registra el prompt y cada intento para la traza.
    """
    sistema, historial = _prompt_sistema(db, lead) + (f"\n{contexto}" if contexto else ""), _historial(lead, mensaje)
    info = {"prompt_sistema": sistema, "mensajes_historial": len(historial), "intentos": []}
    proveedores = [(OLLAMA_NOMBRE, _ollama, bool(OLLAMA_URL)), (f"Claude ({ANTHROPIC_MODEL})", _claude, bool(ANTHROPIC_API_KEY))]
    for motor, generar, configurado in proveedores:
        if not configurado:
            continue
        t0 = time.perf_counter()
        texto = generar(sistema, historial)
        info["intentos"].append({"motor": motor, "ok": bool(texto), "ms": round((time.perf_counter() - t0) * 1000)})
        if texto:
            return texto, motor, info
    return None, None, info


def estado_ollama() -> dict:
    """Indica si Ollama responde y si el modelo configurado está descargado."""
    if not OLLAMA_URL:
        return {"disponible": False, "modelo_listo": False}
    try:
        tags = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=3).json().get("models", [])
        return {"disponible": True, "modelo_listo": any(m.get("name") == OLLAMA_MODEL for m in tags)}
    except Exception:
        return {"disponible": False, "modelo_listo": False}


def calentar_modelo() -> None:
    """Carga el modelo en la GPU al iniciar, para que la primera respuesta no espere la carga.

    Si el modelo aún se está descargando, reintenta cada 20 s durante una hora.
    """
    if not OLLAMA_URL:
        return
    for _ in range(180):
        if estado_ollama()["modelo_listo"]:
            try:
                httpx.post(f"{OLLAMA_URL}/api/generate", json={"model": OLLAMA_MODEL, "keep_alive": "24h"}, timeout=180)
            except Exception:
                pass
            return
        time.sleep(20)


def siguiente_codigo(db: Session) -> str:
    ultimo = db.query(Lead).order_by(Lead.id.desc()).first()
    return f"L-{(ultimo.id if ultimo else 0) + 1:04d}"


def atender_mensaje(db: Session, mensaje: str, lead_id: int | None, nombre: str, telefono: str, canal: str) -> dict:
    ahora = datetime.now()
    t_inicio = time.perf_counter()
    lead = db.get(Lead, lead_id) if lead_id else None
    lead_nuevo = lead is None
    if lead is None:
        lead = Lead(codigo=siguiente_codigo(db), nombre=nombre or "Cliente web", telefono=telefono,
                    canal=canal, periodo=PERIODO_ACTUAL, estado="nuevo", score=10,
                    clasificacion="Frío", fecha_consulta=ahora, atendido_por="Agente IA")
        db.add(lead)
        db.flush()

    intenciones = detectar_intenciones(mensaje)
    intencion = intenciones[0]
    productos = buscar_productos(db, mensaje)
    producto = productos[0] if productos else (lead.producto_interes if intencion in ("compra", "pago", "reserva") else None)
    db.add(Interaccion(lead_id=lead.id, fecha=ahora, emisor="cliente", mensaje=mensaje, intencion=intencion))
    db.flush()
    db.refresh(lead)
    ms_reglas = round((time.perf_counter() - t_inicio) * 1000)
    score_antes = lead.score or 10
    etapa_antes = next((o.etapa for o in lead.oportunidades if o.etapa not in ("Ganada", "Perdida")), None)

    # Reserva: el cliente la pide en este mensaje o en los anteriores, y el día de recojo se lee de este mensaje
    hoy = ahora.date()
    reserva_activa = next((r for r in lead.reservas if r.estado in ("Pendiente de pago", "Pagada")), None)
    previas = [i.intencion for i in lead.interacciones[:-1] if i.emisor == "cliente"][-3:]
    quiere_reservar = RECOJO_TIENDA and reserva_activa is None and ("reserva" in intenciones or "reserva" in previas)
    abierta = next((o for o in lead.oportunidades if o.etapa not in ("Ganada", "Perdida")), None)
    nuevos = productos or ([producto] if producto else [])
    a_reservar = ((abierta.titulo, abierta.monto) if abierta else
                  (" + ".join(p.nombre for p in nuevos), sum(p.precio for p in nuevos)) if nuevos else None)
    fecha_recojo = extraer_fecha(mensaje, hoy) if quiere_reservar else None
    falla_fecha = problema_fecha(fecha_recojo, hoy) if fecha_recojo else None
    reserva = None
    contexto = ""
    if reserva_activa:
        contexto = (f"El cliente ya tiene la reserva N.° {reserva_activa.id} ({reserva_activa.titulo}) para el "
                    f"{fecha_texto(reserva_activa.fecha_recojo)}, estado: {reserva_activa.estado}.")
    elif quiere_reservar and not a_reservar:
        contexto = "El cliente quiere reservar, pero aún no dijo qué producto: pregúntale cuál."
    elif quiere_reservar and fecha_recojo and not falla_fecha:
        reserva = Reserva(lead_id=lead.id, titulo=a_reservar[0], monto_total=a_reservar[1],
                          adelanto=min(RESERVA_ADELANTO, a_reservar[1]), fecha_recojo=fecha_recojo,
                          estado="Pendiente de pago", fecha_creacion=ahora)
        db.add(reserva)
        db.flush()
        contexto = (f"El sistema YA registró la reserva de {a_reservar[0]} para recoger el {fecha_texto(fecha_recojo)}. "
                    "Dilo en una oración y di que debajo tiene el detalle y los datos para pagar el adelanto. "
                    "No digas que está confirmada: se confirma cuando envíe la constancia del adelanto.")
    elif quiere_reservar and falla_fecha:
        contexto = f"El cliente pidió reservar para el {fecha_texto(fecha_recojo)}, pero {falla_fecha}: pídele otro día."
    elif quiere_reservar:
        contexto = f"El cliente quiere reservar {a_reservar[0]}: pregúntale qué día recogerá en tienda."

    texto, motor, info_ia = respuesta_ia(db, lead, mensaje, contexto)
    # Al cerrar (reserva o datos para pagar en línea) siempre va el resumen con cada producto y el total
    def resumen_cierre() -> str:
        return resumen_pedido(db, a_reservar[0], a_reservar[1], *entrega_pedido(lead, a_reservar[1]))

    datos_pago = (bloque_reserva(db, reserva) if reserva else bloque_datos_pago(mensaje, texto)) if texto else None
    if datos_pago:
        # El modelo a veces deja un marcador como "[datos de pago]" donde irían los datos
        texto = limpiar_cierre(re.sub(r":?\s*\[[^\]]*\]", "", texto), "humano" in intenciones)
        if reserva:  # momento crítico: la introducción la pone el sistema, no el modelo
            nombre = (lead.nombre or "").split()[0] if lead.nombre and lead.nombre != "Cliente web" else ""
            texto = (f"¡Listo{' ' + nombre if nombre else ''}! Registré tu reserva para recoger el "
                     f"{fecha_texto(reserva.fecha_recojo)}. Debajo tienes el resumen y los datos para pagar el adelanto.")
        if not reserva and a_reservar:
            datos_pago = f"{resumen_cierre()}\n\n{datos_pago}"
            # Cierre de compra: la introducción la pone el sistema, como en la reserva
            t = normalizar(mensaje)
            banco = next((b for clave, b in BANCOS.items() if clave in t), None)
            medio = (f"por transferencia al {banco}" if banco else "por transferencia" if "transfer" in t
                     else "con Yape o Plin" if "yape" in t or "plin" in t else "")
            nombre = (lead.nombre or "").split()[0] if lead.nombre and lead.nombre != "Cliente web" else ""
            texto = (f"¡Perfecto{' ' + nombre if nombre else ''}! Aquí tienes el resumen de tu pedido y los datos "
                     f"para pagar{' ' + medio if medio else ''}.")
        texto = f"{texto}\n\n{datos_pago}"
        if "constancia" not in normalizar(texto):
            texto += "\nCuando pagues, envíanos la foto de la constancia por este chat."
    if not texto:
        motor = "Reglas + catálogo (respaldo)" if OLLAMA_URL or ANTHROPIC_API_KEY else "Reglas + catálogo"
        # Responde hasta dos intenciones del mismo mensaje; primero la información del producto.
        cubiertas = {"saludo"} | ({"pago", "precio", "stock"} if intencion == "compra" and producto else set())
        a_responder = [i for i in intenciones if i not in cubiertas or i == intencion][:2] or [intencion]
        a_responder.sort(key=lambda i: 0 if i in ("precio", "stock") else 1)
        texto = " ".join(respuesta_reglas(db, i, producto, (lead.nombre or "") if n == 0 else "")
                         .removeprefix("¡Hola! " if n else "") for n, i in enumerate(a_responder))
        if reserva:
            texto = f"¡Listo! Separé tu pedido.\n\n{bloque_reserva(db, reserva)}"
        elif intencion == "pago" and a_reservar:
            texto = f"{texto}\n\n{resumen_cierre()}"
        elif quiere_reservar and contexto:
            texto = ("¿Qué producto deseas reservar?" if not a_reservar else
                     f"Claro, puedo separar {a_reservar[0]} con un adelanto de {soles(RESERVA_ADELANTO)}. "
                     + (f"Ese día no es posible porque {falla_fecha}. " if falla_fecha else "")
                     + f"¿Qué día lo recogerás en tienda? (lunes a sábado, dentro de los próximos {RESERVA_DIAS_MAX} días)")

    respuesta_en = datetime.now()
    db.add(Interaccion(lead_id=lead.id, fecha=respuesta_en, emisor="agente", mensaje=texto, intencion=intencion))
    primera_respuesta = lead.fecha_primera_respuesta is None
    if primera_respuesta:
        lead.fecha_primera_respuesta = respuesta_en
        lead.tiempo_respuesta_min = round((respuesta_en - lead.fecha_consulta).total_seconds() / 60, 2)
        lead.estado = "contactado"

    # Lead scoring: suma por intención de compra y resta si el cliente desiste ("lo voy a pensar", "está caro")
    desiste = "desinteres" in intenciones
    puntos = sum(PUNTOS.get(i, 0) for i in intenciones) + (PUNTOS["producto"] if productos and not desiste else 0)
    lead.score = max(0, min(100, (lead.score or 10) + puntos))
    lead.clasificacion = clasificar(lead.score)
    if producto:
        lead.producto_interes_id = producto.id
    if lead.score >= 40 and lead.estado in ("nuevo", "contactado"):
        lead.estado = "calificado"

    # Gestión de oportunidad: puede incluir varios productos (p. ej. teclado + mouse)
    oportunidad = next((o for o in lead.oportunidades if o.etapa not in ("Ganada", "Perdida")), None)
    productos_agregados = []
    if producto and intencion in ("precio", "stock", "compra", "pago", "reserva"):
        etapa = "Negociación" if intencion in ("compra", "pago", "reserva") else "Cotización"
        if oportunidad is None:
            nuevos = productos or [producto]
            oportunidad = Oportunidad(lead_id=lead.id, producto_id=nuevos[0].id,
                                      titulo=" + ".join(p.nombre for p in nuevos),
                                      monto=sum(p.precio for p in nuevos), etapa=etapa, fecha_creacion=ahora)
            db.add(oportunidad)
            productos_agregados = nuevos
        else:
            if oportunidad.etapa in ("Prospecto", "Calificado", "Cotización") and etapa == "Negociación":
                oportunidad.etapa = etapa
            # Productos nuevos: se agregan mientras se cotiza, o cuando el cliente confirma la compra
            if oportunidad.etapa != "Negociación" or intencion in ("compra", "pago", "reserva"):
                for p in productos:
                    if p.nombre not in oportunidad.titulo:
                        oportunidad.titulo = f"{oportunidad.titulo} + {p.nombre}"[:160]
                        oportunidad.monto += p.precio
                        productos_agregados.append(p)
        oportunidad.gestionada = True
        oportunidad.fecha_ultima_gestion = respuesta_en
    if reserva:
        oportunidad = oportunidad or abierta
        if oportunidad is not None:
            db.flush()  # la oportunidad pudo crearse en este mismo mensaje y aún no tener id
            reserva.oportunidad_id = oportunidad.id
            if oportunidad.etapa in ("Prospecto", "Calificado", "Cotización"):
                oportunidad.etapa = "Negociación"
            oportunidad.gestionada = True
            oportunidad.fecha_ultima_gestion = respuesta_en

    # Derivación a un asesor: queda como seguimiento manual pendiente para el vendedor
    derivado = False
    if "humano" in intenciones and not any(s.estado == "pendiente" and s.tipo == "Manual" for s in lead.seguimientos):
        db.add(Seguimiento(lead_id=lead.id, fecha_programada=respuesta_en, tipo="Manual", origen="agente",
                           canal=lead.canal, estado="pendiente",
                           mensaje="Derivación: el cliente pidió hablar con un asesor de ventas"))
        derivado = True

    # Programar seguimiento automático
    seguimiento_nuevo = None
    if lead.estado not in ("convertido", "perdido") and not any(
            s.estado == "pendiente" and s.tipo == "Automático" for s in lead.seguimientos):
        seguimiento_nuevo = respuesta_en + timedelta(minutes=SEGUIMIENTO_MINUTOS)
        db.add(Seguimiento(lead_id=lead.id, fecha_programada=seguimiento_nuevo,
                           tipo="Automático", origen="n8n", canal=lead.canal, estado="pendiente"))

    db.commit()
    db.refresh(lead)

    # Traza paso a paso (se muestra en el chat bajo cada respuesta)
    guardado = ["Mensaje del cliente y respuesta del agente en «interacciones»",
                f"Score {score_antes} → {lead.score} ({lead.clasificacion})"]
    if lead_nuevo:
        guardado.insert(0, f"Lead nuevo {lead.codigo} (periodo {lead.periodo})")
    if primera_respuesta:
        guardado.append(f"Tiempo de primera respuesta: {lead.tiempo_respuesta_min} min (indicador OE1)")
    if desiste:
        guardado.append(f"El cliente desiste o lo pospone: score {PUNTOS['desinteres']} puntos")
    if oportunidad is not None:
        cambio = f"{etapa_antes} → {oportunidad.etapa}" if etapa_antes and etapa_antes != oportunidad.etapa else oportunidad.etapa
        guardado.append(f"Oportunidad #{oportunidad.id}: {cambio}, {soles(oportunidad.monto)}, gestionada (indicador OE3)")
        if productos_agregados:
            guardado.append(f"Productos en la oportunidad: {oportunidad.titulo}")
    if reserva:
        guardado.append(f"Reserva N.° {reserva.id}: recojo el {reserva.fecha_recojo:%d/%m}, adelanto "
                        f"{soles(reserva.adelanto)} pendiente de pago (tabla «reservas»)")
    if derivado:
        guardado.append("Derivado a un asesor: seguimiento manual pendiente para el vendedor")
    if seguimiento_nuevo:
        guardado.append(f"Seguimiento automático programado para {seguimiento_nuevo:%d/%m %H:%M} (indicador OE2)")
    traza = [
        {"paso": "Reglas de negocio", "ms": ms_reglas,
         "detalle": [f"Intenciones detectadas: {', '.join(intenciones)}",
                     "Productos detectados: " + (", ".join(p.nombre for p in productos) if productos
                                                 else (f"{producto.nombre} (de la conversación)" if producto else "ninguno"))]},
        {"paso": "Prompt al modelo", "ms": None,
         "detalle": [f"Catálogo de {db.query(Producto).count()} productos, políticas y nombre del cliente",
                     "Último mensaje de la conversación" if info_ia["mensajes_historial"] == 1
                     else f"Últimos {info_ia['mensajes_historial']} mensajes de la conversación"],
         "prompt": info_ia["prompt_sistema"]},
        *[{"paso": f"Modelo: {i['motor']}", "ms": i["ms"],
           "detalle": ["Respondió correctamente" if i["ok"] else "Sin respuesta; se pasa al siguiente motor"]}
          for i in info_ia["intentos"]],
        *([{"paso": "Respaldo: reglas + catálogo", "ms": None, "detalle": ["Respuesta armada con plantillas del catálogo"]}]
          if motor and motor.startswith("Reglas") else []),
        *([{"paso": "Reserva", "ms": None,
            "detalle": [f"Día de recojo leído del mensaje: {fecha_texto(fecha_recojo)}" if fecha_recojo
                        else "El cliente quiere reservar; falta el día de recojo",
                        *([f"No se registra: {falla_fecha}"] if falla_fecha else []),
                        *([f"Registrada con adelanto de {soles(reserva.adelanto)}"] if reserva else [])]}]
          if quiere_reservar else []),
        *([{"paso": "Datos de pago", "ms": None,
            "detalle": ["Agregados por el sistema desde la configuración (el modelo no escribe números de cuenta)"]}]
          if datos_pago else []),
        {"paso": "Guardado en MySQL", "ms": None, "detalle": guardado},
    ]
    return {
        "lead_id": lead.id,
        "codigo": lead.codigo,
        "respuesta": texto,
        "motor": motor,
        "intencion": intencion,
        "intenciones": intenciones,
        "producto": producto.nombre if producto else None,
        "score": lead.score,
        "clasificacion": lead.clasificacion,
        "estado": lead.estado,
        "tiempo_respuesta_seg": round((respuesta_en - ahora).total_seconds(), 2),
        "oportunidad": {"id": oportunidad.id, "etapa": oportunidad.etapa, "monto": oportunidad.monto} if oportunidad else None,
        "reserva": {"id": reserva.id, "fecha_recojo": reserva.fecha_recojo.isoformat(), "adelanto": reserva.adelanto}
        if reserva else None,
        "traza": traza,
    }


def mensaje_seguimiento(lead: Lead, numero: int) -> str:
    nombre = (lead.nombre or "").split()[0] if lead.nombre else ""
    producto = lead.producto_interes.nombre if lead.producto_interes else "el producto que consultaste"
    plantillas = [
        f"Hola {nombre}, te escribe {EMPRESA}. ¿Pudiste revisar la información de {producto}? Sigue disponible y puedo separarlo para ti.",
        f"{nombre}, esta semana {producto} tiene delivery gratis en Lima. ¿Te ayudo a completar tu pedido?",
        f"Hola {nombre}, último recordatorio: mantenemos el precio de {producto} hasta el fin de semana. ¿Deseas que un asesor te llame?",
    ]
    return plantillas[min(numero, len(plantillas) - 1)]


def ejecutar_seguimientos(db: Session, origen: str, forzar: bool = False) -> dict:
    from .models import EjecucionAutomatizacion

    ahora = datetime.now()
    q = db.query(Seguimiento).filter(Seguimiento.estado == "pendiente", Seguimiento.tipo == "Automático")
    if not forzar:
        q = q.filter(Seguimiento.fecha_programada <= ahora)
    procesados = []
    for s in q.all():
        lead = s.lead
        if lead.estado in ("convertido", "perdido"):
            s.estado = "cancelado"
            continue
        realizados = sum(1 for x in lead.seguimientos if x.estado == "realizado")
        s.mensaje = mensaje_seguimiento(lead, realizados)
        s.estado = "realizado"
        s.fecha_realizada = ahora
        s.origen = origen
        db.add(Interaccion(lead_id=lead.id, fecha=ahora, emisor="agente", mensaje=s.mensaje, intencion="seguimiento"))
        for o in lead.oportunidades:
            if o.etapa not in ("Ganada", "Perdida"):
                o.gestionada = True
                o.fecha_ultima_gestion = ahora
        if realizados + 1 < 3:
            db.add(Seguimiento(lead_id=lead.id, fecha_programada=ahora + timedelta(hours=48), tipo="Automático",
                               origen="n8n", canal=lead.canal, estado="pendiente"))
        procesados.append({"lead": lead.codigo, "nombre": lead.nombre, "canal": lead.canal, "mensaje": s.mensaje})
    db.add(EjecucionAutomatizacion(fecha=ahora, origen=origen, procesados=len(procesados),
                                   detalle=", ".join(p["lead"] for p in procesados)[:255]))
    db.commit()
    return {"ejecutado_en": ahora.isoformat(timespec="seconds"), "origen": origen,
            "procesados": len(procesados), "detalle": procesados}
