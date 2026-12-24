"""Datos de PRUEBA de una MYPE demostrativa. Todos los leads quedan marcados con es_demo=True.

No representan mediciones reales: sirven para validar que el sistema registra y reporta los
indicadores. Los resultados de la tesis deben salir de los registros de la empresa participante.
"""
import random
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from .agent import clasificar, mensaje_seguimiento
from .models import (EjecucionAutomatizacion, Interaccion, Lead, Oportunidad, Producto, Seguimiento)

PRODUCTOS = [
    ("LAP-001", "Laptop Lenovo IdeaPad Slim 3 Ryzen 5", "Laptops", 2199, 8, "Pantalla 15.6\" FHD, 16 GB RAM, SSD 512 GB", "lenovo,ideapad,ryzen,laptop lenovo"),
    ("LAP-002", "Laptop HP 15 Core i5 13va Gen", "Laptops", 2599, 6, "Pantalla 15.6\" FHD, 16 GB RAM, SSD 512 GB", "hp 15,laptop hp,core i5,i5"),
    ("LAP-003", "Laptop ASUS TUF Gaming F15 RTX 4050", "Laptops", 3899, 3, "Intel Core i7, 16 GB RAM, RTX 4050 6 GB", "asus,tuf,gamer,gaming,rtx"),
    ("MON-001", "Monitor LG 24\" IPS Full HD", "Monitores", 499, 15, "Panel IPS 75 Hz con FreeSync", "monitor lg,lg 24,monitor 24"),
    ("MON-002", "Monitor Samsung 27\" Curvo", "Monitores", 799, 9, "Panel VA curvo 1800R, 75 Hz", "samsung,curvo,monitor 27,27"),
    ("PER-001", "Mouse Logitech G203 Lightsync", "Periféricos", 89, 40, "8000 DPI con iluminación RGB", "mouse,g203,logitech g203"),
    ("PER-002", "Teclado mecánico Redragon Kumara K552", "Periféricos", 159, 25, "Switches Outemu Red, retroiluminado", "teclado,redragon,kumara,mecanico"),
    ("PER-003", "Audífonos HyperX Cloud Stinger 2", "Periféricos", 199, 18, "Sonido envolvente con micrófono abatible", "audifonos,hyperx,stinger,auriculares"),
    ("IMP-001", "Impresora Epson EcoTank L3250", "Impresoras", 749, 7, "Multifuncional con tanque de tinta y WiFi", "impresora,epson,ecotank,l3250"),
    ("ALM-001", "Disco SSD Kingston NV2 1 TB", "Almacenamiento", 279, 20, "NVMe PCIe 4.0 hasta 3500 MB/s", "ssd,kingston,disco,1tb,nvme"),
    ("ALM-002", "Memoria RAM Kingston Fury 16 GB DDR4", "Almacenamiento", 199, 22, "3200 MHz para laptop o PC", "ram,memoria,ddr4,fury"),
    ("RED-001", "Router TP-Link Archer AX23 WiFi 6", "Redes", 289, 12, "Doble banda AX1800", "router,tp-link,tplink,wifi"),
    ("CAM-001", "Webcam Logitech C920 Full HD", "Periféricos", 289, 10, "1080p con micrófono estéreo", "webcam,camara,c920"),
]

NOMBRES = ["Carlos", "María", "José", "Lucía", "Jorge", "Rosa", "Luis", "Ana", "Miguel", "Carmen", "Diego",
           "Valeria", "Renzo", "Camila", "Andrés", "Fiorella", "Kevin", "Milagros", "Bruno", "Daniela",
           "Piero", "Andrea", "Jhon", "Katherine", "Raúl", "Patricia", "Sebastián", "Gabriela"]
APELLIDOS = ["Quispe", "Flores", "Rojas", "Sánchez", "Huamán", "García", "Mendoza", "Chávez", "Ramírez",
             "Vargas", "Torres", "Castillo", "Mamani", "Paredes", "Gutiérrez", "Ríos", "Salazar", "Cárdenas"]
CONSULTAS = ["Hola, ¿cuánto cuesta la {p}?", "Buenas, ¿tienen stock de {p}?", "Precio de {p} por favor",
             "Hola, me interesa la {p}, ¿hacen delivery?", "¿La {p} tiene garantía? ¿Aceptan Yape?"]


def _hora(rnd: random.Random) -> time:
    h = rnd.choices(range(8, 24), weights=[3, 6, 8, 8, 7, 6, 7, 8, 8, 7, 8, 9, 8, 6, 4, 2])[0]
    return time(h, rnd.randint(0, 59))


def _tiempo_pre(rnd: random.Random, consulta: datetime) -> float | None:
    """Atención manual: depende del horario del vendedor (9:00 a 19:00)."""
    if rnd.random() < 0.08:
        return None
    if consulta.hour >= 19 or consulta.hour < 9:
        dia = consulta.date() + timedelta(days=1 if consulta.hour >= 19 else 0)
        abre = datetime.combine(dia, time(9, 0)) + timedelta(minutes=rnd.uniform(5, 150))
        return (abre - consulta).total_seconds() / 60
    return min(480.0, max(3.0, rnd.lognormvariate(3.7, 0.85)))


def _tiempo_post(rnd: random.Random) -> tuple[float, str]:
    if rnd.random() < 0.92:
        return rnd.uniform(0.05, 1.2), "Agente IA"
    return rnd.uniform(3, 25), "Agente IA + asesor"


def generar(db: Session) -> dict:
    rnd = random.Random(2026)
    productos = [Producto(sku=s, nombre=n, categoria=c, precio=pr, stock=st, descripcion=d, palabras_clave=k)
                 for s, n, c, pr, st, d, k in PRODUCTOS]
    db.add_all(productos)
    db.flush()

    hoy = datetime.now()
    periodos = [("PRE", date(2026, 5, 4), date(2026, 7, 31), 118),
                ("POST", date(2026, 8, 3), min(date(2026, 10, 23), hoy.date() - timedelta(days=1)), 136)]
    consecutivo = 0
    for periodo, ini, fin, n in periodos:
        for _ in range(n):
            consecutivo += 1
            dia = ini + timedelta(days=rnd.randint(0, (fin - ini).days))
            consulta = datetime.combine(dia, _hora(rnd))
            canal = rnd.choices(["WhatsApp", "Instagram", "Facebook", "Web"], weights=[55, 25, 14, 6])[0]
            prod = rnd.choices(productos, weights=[9, 9, 6, 7, 5, 6, 6, 5, 6, 5, 5, 4, 3])[0]
            if periodo == "PRE":
                tiempo, atendido = _tiempo_pre(rnd, consulta), "Manual (vendedor)"
            else:
                tiempo, atendido = _tiempo_post(rnd)
            respuesta = consulta + timedelta(minutes=tiempo) if tiempo is not None else None
            lead = Lead(codigo=f"L-{consecutivo:04d}", nombre=f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)}",
                        telefono=f"9{rnd.randint(10000000, 99999999)}", canal=canal, periodo=periodo,
                        fecha_consulta=consulta, fecha_primera_respuesta=respuesta,
                        tiempo_respuesta_min=round(tiempo, 2) if tiempo is not None else None,
                        atendido_por=atendido, producto_interes_id=prod.id, es_demo=True,
                        estado="contactado" if respuesta else "nuevo")
            db.add(lead)
            db.flush()
            lead.producto_interes = prod

            pregunta = rnd.choice(CONSULTAS).format(p=prod.nombre)
            db.add(Interaccion(lead_id=lead.id, fecha=consulta, emisor="cliente", mensaje=pregunta, intencion="precio"))
            if respuesta:
                emisor = "vendedor" if periodo == "PRE" else "agente"
                db.add(Interaccion(lead_id=lead.id, fecha=respuesta, emisor=emisor, intencion="precio",
                                   mensaje=f"Hola, la {prod.nombre} está a S/ {prod.precio:,.2f}. ¿Deseas que te la separe?"))

            # Seguimientos
            if periodo == "PRE":
                n_seg = rnd.choices([0, 1, 2, 3], weights=[47, 33, 15, 5])[0] if respuesta else 0
            else:
                n_seg = rnd.choices([0, 1, 2, 3, 4], weights=[4, 18, 36, 30, 12])[0]
            momento = respuesta or consulta
            for i in range(n_seg):
                momento += timedelta(hours=rnd.uniform(20, 96))
                automatico = periodo == "POST" and rnd.random() < 0.86
                if momento >= hoy:
                    db.add(Seguimiento(lead_id=lead.id, fecha_programada=momento, tipo="Automático", origen="n8n",
                                       canal=canal, estado="pendiente"))
                    break
                msg = mensaje_seguimiento(lead, i) if automatico else f"Seguimiento manual del vendedor por {canal}."
                db.add(Seguimiento(lead_id=lead.id, fecha_programada=momento, fecha_realizada=momento,
                                   tipo="Automático" if automatico else "Manual",
                                   origen="n8n" if automatico else "vendedor", canal=canal, mensaje=msg,
                                   estado="realizado"))
                db.add(Interaccion(lead_id=lead.id, fecha=momento, emisor="agente" if automatico else "vendedor",
                                   mensaje=msg, intencion="seguimiento"))

            # Oportunidad
            tiene_op = rnd.random() < (0.38 if periodo == "PRE" else 0.53)
            etapa = None
            if tiene_op and respuesta:
                gestionada = rnd.random() < (0.55 if periodo == "PRE" else 0.9)
                if gestionada:
                    r = rnd.random()
                    p_gana = 0.33 if periodo == "PRE" else 0.42
                    if r < p_gana:
                        etapa = "Ganada"
                    elif r < p_gana + 0.28:
                        etapa = "Perdida"
                    else:
                        etapa = rnd.choice(["Calificado", "Cotización", "Negociación"])
                else:
                    etapa = "Prospecto"
                cierre = (respuesta + timedelta(days=rnd.uniform(1, 12))) if etapa in ("Ganada", "Perdida") else None
                if cierre and cierre > hoy:
                    cierre = hoy - timedelta(hours=1)
                db.add(Oportunidad(lead_id=lead.id, producto_id=prod.id, titulo=prod.nombre,
                                   monto=prod.precio * rnd.choice([1, 1, 1, 2]), etapa=etapa,
                                   gestionada=gestionada, fecha_creacion=respuesta,
                                   fecha_ultima_gestion=respuesta if gestionada else None, fecha_cierre=cierre))

            lead.estado = {"Ganada": "convertido", "Perdida": "perdido"}.get(etapa, "calificado" if etapa else lead.estado)
            if periodo == "POST":
                base = {"Ganada": (85, 100), "Negociación": (70, 90), "Cotización": (55, 80),
                        "Calificado": (40, 65), "Perdida": (20, 45), "Prospecto": (30, 50)}.get(etapa, (10, 45))
                lead.score = rnd.randint(*base)
                lead.clasificacion = clasificar(lead.score)

    for d in range(14, 0, -1):
        dia = datetime.combine(hoy.date() - timedelta(days=d), time(9, rnd.randint(0, 59)))
        db.add(EjecucionAutomatizacion(fecha=dia, origen="n8n",
                                       procesados=rnd.randint(2, 7), detalle="Ejecución programada (datos de prueba)"))
    db.commit()
    return {"productos": len(productos), "leads": consecutivo}
