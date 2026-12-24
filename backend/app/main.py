import csv
import io
import os
import threading
import time
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, selectinload

from . import agent, reports, seed
from .database import Base, SessionLocal, engine, get_db
from .models import ESTADOS_RESERVA, ETAPAS, EjecucionAutomatizacion, Lead, Oportunidad, Producto, Reserva, Seguimiento

app = FastAPI(title="Agente Inteligente de Ventas - API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def iniciar():
    for _ in range(30):
        try:
            Base.metadata.create_all(engine)
            break
        except OperationalError:
            time.sleep(2)
    if os.getenv("SEED_DEMO", "true").lower() == "true":
        with SessionLocal() as db:
            if db.query(Producto).count() == 0:
                seed.generar(db)
    threading.Thread(target=agent.calentar_modelo, daemon=True).start()


# ---------- Esquemas ----------
# Límites alineados con las columnas de models.py (leads.nombre 120, leads.telefono 20, leads.canal 20)
class MensajeEntrada(BaseModel):
    mensaje: str = Field(max_length=1000)
    lead_id: int | None = None
    nombre: str = Field("", max_length=120)
    telefono: str = Field("", max_length=20)
    canal: str = Field("WhatsApp", max_length=20)


class LeadEntrada(BaseModel):
    nombre: str = Field(max_length=120)
    telefono: str = Field("", max_length=20)
    canal: str = Field("WhatsApp", max_length=20)


class SeguimientoEntrada(BaseModel):
    lead_id: int
    mensaje: str
    tipo: str = "Manual"


class CambioEtapa(BaseModel):
    etapa: str


class CambioReserva(BaseModel):
    estado: str


# ---------- Utilidades ----------
def lead_resumen(l: Lead) -> dict:
    op = max(l.oportunidades, key=lambda o: o.id) if l.oportunidades else None
    return {
        "id": l.id, "codigo": l.codigo, "nombre": l.nombre, "telefono": l.telefono, "canal": l.canal,
        "periodo": l.periodo, "estado": l.estado, "score": l.score, "clasificacion": l.clasificacion,
        "producto_interes": l.producto_interes.nombre if l.producto_interes else None,
        "fecha_consulta": l.fecha_consulta.isoformat(timespec="minutes"),
        "tiempo_respuesta_min": l.tiempo_respuesta_min, "atendido_por": l.atendido_por,
        "seguimientos": sum(1 for s in l.seguimientos if s.estado == "realizado"),
        "seguimiento_pendiente": any(s.estado == "pendiente" for s in l.seguimientos),
        "oportunidad_etapa": op.etapa if op else None, "es_demo": l.es_demo,
    }


# ---------- Generales ----------
@app.get("/api/health")
def health():
    return {"status": "ok", "hora": datetime.now().isoformat(timespec="seconds")}


@app.get("/api/config")
def config(db: Session = Depends(get_db)):
    ollama = agent.estado_ollama()
    if ollama["modelo_listo"]:
        motor = agent.OLLAMA_NOMBRE
    elif agent.ANTHROPIC_API_KEY:
        motor = f"Claude ({agent.ANTHROPIC_MODEL})"
    else:
        motor = None
    return {
        "empresa": agent.EMPRESA,
        "periodo_actual": agent.PERIODO_ACTUAL,
        "ia_activa": motor is not None,
        "modelo_ia": motor,
        "ollama": ollama,
        "datos_demo": db.query(Lead).filter(Lead.es_demo.is_(True)).count() > 0,
        "seguimiento_minutos": agent.SEGUIMIENTO_MINUTOS,
    }


@app.get("/api/productos")
def productos(db: Session = Depends(get_db)):
    return [{"id": p.id, "sku": p.sku, "nombre": p.nombre, "categoria": p.categoria, "precio": p.precio,
             "stock": p.stock, "descripcion": p.descripcion} for p in db.query(Producto).order_by(Producto.categoria)]


# ---------- Agente ----------
@app.post("/api/agente/chat")
def chat(entrada: MensajeEntrada, db: Session = Depends(get_db)):
    if not entrada.mensaje.strip():
        raise HTTPException(400, "Mensaje vacío")
    return agent.atender_mensaje(db, entrada.mensaje.strip(), entrada.lead_id, entrada.nombre.strip(),
                                 entrada.telefono.strip(), entrada.canal)


# ---------- Leads ----------
@app.get("/api/leads")
def listar_leads(periodo: str | None = None, clasificacion: str | None = None, q: str | None = None,
                 db: Session = Depends(get_db)):
    query = db.query(Lead).options(selectinload(Lead.seguimientos), selectinload(Lead.oportunidades),
                                   selectinload(Lead.producto_interes))
    if periodo:
        query = query.filter(Lead.periodo == periodo)
    if clasificacion:
        query = query.filter(Lead.clasificacion == clasificacion)
    if q:
        query = query.filter((Lead.nombre.like(f"%{q}%")) | (Lead.codigo.like(f"%{q}%")))
    return [lead_resumen(l) for l in query.order_by(Lead.fecha_consulta.desc()).all()]


@app.post("/api/leads")
def crear_lead(entrada: LeadEntrada, db: Session = Depends(get_db)):
    lead = Lead(codigo=agent.siguiente_codigo(db), nombre=entrada.nombre, telefono=entrada.telefono,
                canal=entrada.canal, periodo=agent.PERIODO_ACTUAL, estado="nuevo", score=10,
                clasificacion="Frío", fecha_consulta=datetime.now(), atendido_por="Manual (vendedor)")
    db.add(lead)
    db.commit()
    return {"id": lead.id, "codigo": lead.codigo}


@app.get("/api/leads/{lead_id}")
def detalle_lead(lead_id: int, db: Session = Depends(get_db)):
    l = db.get(Lead, lead_id)
    if not l:
        raise HTTPException(404, "Lead no encontrado")
    return {
        **lead_resumen(l),
        "interacciones": [{"fecha": i.fecha.isoformat(timespec="minutes"), "emisor": i.emisor,
                           "mensaje": i.mensaje, "intencion": i.intencion} for i in l.interacciones],
        "seguimientos_detalle": [{"id": s.id, "fecha_programada": s.fecha_programada.isoformat(timespec="minutes"),
                                  "fecha_realizada": s.fecha_realizada.isoformat(timespec="minutes") if s.fecha_realizada else None,
                                  "tipo": s.tipo, "origen": s.origen, "estado": s.estado, "mensaje": s.mensaje}
                                 for s in l.seguimientos],
        "oportunidades": [{"id": o.id, "titulo": o.titulo, "monto": o.monto, "etapa": o.etapa,
                           "gestionada": o.gestionada} for o in l.oportunidades],
        "reservas": [reserva_dict(r) for r in l.reservas],
    }


# ---------- Seguimientos y automatización (n8n) ----------
@app.get("/api/seguimientos")
def listar_seguimientos(estado: str | None = None, limite: int = 200, db: Session = Depends(get_db)):
    q = db.query(Seguimiento).options(selectinload(Seguimiento.lead))
    if estado:
        q = q.filter(Seguimiento.estado == estado)
    orden = Seguimiento.fecha_programada.asc() if estado == "pendiente" else Seguimiento.fecha_programada.desc()
    return [{"id": s.id, "lead_id": s.lead_id, "lead": s.lead.codigo, "nombre": s.lead.nombre,
             "periodo": s.lead.periodo, "canal": s.canal, "tipo": s.tipo, "origen": s.origen, "estado": s.estado,
             "fecha_programada": s.fecha_programada.isoformat(timespec="minutes"),
             "fecha_realizada": s.fecha_realizada.isoformat(timespec="minutes") if s.fecha_realizada else None,
             "mensaje": s.mensaje} for s in q.order_by(orden).limit(limite)]


@app.post("/api/seguimientos")
def registrar_seguimiento(entrada: SeguimientoEntrada, db: Session = Depends(get_db)):
    lead = db.get(Lead, entrada.lead_id)
    if not lead:
        raise HTTPException(404, "Lead no encontrado")
    ahora = datetime.now()
    db.add(Seguimiento(lead_id=lead.id, fecha_programada=ahora, fecha_realizada=ahora, tipo=entrada.tipo,
                       origen="vendedor", canal=lead.canal, mensaje=entrada.mensaje, estado="realizado"))
    db.commit()
    return {"ok": True}


@app.post("/api/automatizacion/seguimientos/ejecutar")
def ejecutar_automatizacion(forzar: bool = False, x_origen: str | None = Header(default=None),
                            db: Session = Depends(get_db)):
    return agent.ejecutar_seguimientos(db, origen=x_origen or "manual", forzar=forzar)


@app.get("/api/automatizacion/ejecuciones")
def ejecuciones(db: Session = Depends(get_db)):
    filas = db.query(EjecucionAutomatizacion).order_by(EjecucionAutomatizacion.fecha.desc()).limit(30)
    return [{"id": e.id, "fecha": e.fecha.isoformat(timespec="minutes"), "origen": e.origen,
             "procesados": e.procesados, "detalle": e.detalle} for e in filas]


# ---------- Oportunidades / embudo ----------
@app.get("/api/oportunidades")
def listar_oportunidades(periodo: str | None = "POST", db: Session = Depends(get_db)):
    q = db.query(Oportunidad).join(Lead).options(selectinload(Oportunidad.lead))
    if periodo:
        q = q.filter(Lead.periodo == periodo)
    return [{"id": o.id, "lead_id": o.lead_id, "lead": o.lead.codigo, "nombre": o.lead.nombre,
             "clasificacion": o.lead.clasificacion, "score": o.lead.score, "titulo": o.titulo, "monto": o.monto,
             "etapa": o.etapa, "gestionada": o.gestionada,
             "fecha_creacion": o.fecha_creacion.isoformat(timespec="minutes") if o.fecha_creacion else None}
            for o in q.order_by(Oportunidad.fecha_creacion.desc())]


@app.patch("/api/oportunidades/{op_id}")
def mover_oportunidad(op_id: int, cambio: CambioEtapa, db: Session = Depends(get_db)):
    if cambio.etapa not in ETAPAS:
        raise HTTPException(400, f"Etapa inválida. Use: {', '.join(ETAPAS)}")
    o = db.get(Oportunidad, op_id)
    if not o:
        raise HTTPException(404, "Oportunidad no encontrada")
    ahora = datetime.now()
    o.etapa, o.gestionada, o.fecha_ultima_gestion = cambio.etapa, True, ahora
    if cambio.etapa in ("Ganada", "Perdida"):
        o.fecha_cierre = ahora
        o.lead.estado = "convertido" if cambio.etapa == "Ganada" else "perdido"
    db.commit()
    return {"ok": True}


# ---------- Reservas (adelanto y día de recojo en tienda) ----------
def reserva_dict(r: Reserva) -> dict:
    return {"id": r.id, "lead_id": r.lead_id, "lead": r.lead.codigo, "nombre": r.lead.nombre, "canal": r.lead.canal,
            "titulo": r.titulo, "monto_total": r.monto_total, "adelanto": r.adelanto,
            "saldo": max(r.monto_total - r.adelanto, 0), "fecha_recojo": r.fecha_recojo.isoformat(),
            "estado": r.estado, "fecha_creacion": r.fecha_creacion.isoformat(timespec="minutes")}


@app.get("/api/reservas")
def listar_reservas(db: Session = Depends(get_db)):
    q = db.query(Reserva).options(selectinload(Reserva.lead))
    return [reserva_dict(r) for r in q.order_by(Reserva.fecha_recojo.asc(), Reserva.id.asc())]


@app.patch("/api/reservas/{reserva_id}")
def cambiar_reserva(reserva_id: int, cambio: CambioReserva, db: Session = Depends(get_db)):
    if cambio.estado not in ESTADOS_RESERVA:
        raise HTTPException(400, f"Estado inválido. Use: {', '.join(ESTADOS_RESERVA)}")
    r = db.get(Reserva, reserva_id)
    if not r:
        raise HTTPException(404, "Reserva no encontrada")
    r.estado = cambio.estado
    # Al recoger, la venta se cierra como ganada en el embudo
    o = db.get(Oportunidad, r.oportunidad_id) if r.oportunidad_id else None
    if o and cambio.estado == "Recogida" and o.etapa != "Ganada":
        ahora = datetime.now()
        o.etapa, o.gestionada, o.fecha_ultima_gestion, o.fecha_cierre = "Ganada", True, ahora, ahora
        o.lead.estado = "convertido"
    db.commit()
    return reserva_dict(r)


# ---------- Reportes ----------
@app.get("/api/reportes/general")
def rep_general(db: Session = Depends(get_db)):
    return reports.reporte_general(db)


@app.get("/api/reportes/oe1")
def rep_oe1(db: Session = Depends(get_db)):
    return reports.reporte_oe1(db)


@app.get("/api/reportes/oe2")
def rep_oe2(db: Session = Depends(get_db)):
    return reports.reporte_oe2(db)


@app.get("/api/reportes/oe3")
def rep_oe3(db: Session = Depends(get_db)):
    return reports.reporte_oe3(db)


@app.get("/api/reportes/ficha")
def rep_ficha(periodo: str | None = None, db: Session = Depends(get_db)):
    return reports.ficha_registro(db, periodo)


@app.get("/api/reportes/ficha.csv")
def rep_ficha_csv(periodo: str | None = None, db: Session = Depends(get_db)):
    filas = reports.ficha_registro(db, periodo)
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf, delimiter=";")
    w.writerow(["N.°", "Periodo", "ID Lead", "Fecha", "Canal", "Hora consulta", "Hora respuesta",
                "Tiempo respuesta (min)", "N.° seguimientos", "Oportunidad gestionada"])
    for f in filas:
        w.writerow([f["n"], f["periodo"], f["id_lead"], f["fecha"], f["canal"], f["hora_consulta"],
                    f["hora_respuesta"], f["tiempo_respuesta_min"] if f["tiempo_respuesta_min"] is not None else "",
                    f["n_seguimientos"], f["oportunidad_gestionada"]])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=ficha_registro_indicadores.csv"})


# ---------- Demo ----------
@app.post("/api/demo/reiniciar")
def reiniciar_demo():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        return seed.generar(db)
