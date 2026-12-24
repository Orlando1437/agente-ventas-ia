from datetime import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base

ETAPAS = ["Prospecto", "Calificado", "Cotización", "Negociación", "Ganada", "Perdida"]


class Producto(Base):
    __tablename__ = "productos"
    id = Column(Integer, primary_key=True)
    sku = Column(String(20), unique=True)
    nombre = Column(String(120), nullable=False)
    categoria = Column(String(60))
    precio = Column(Float, nullable=False)
    stock = Column(Integer, default=0)
    descripcion = Column(String(255))
    palabras_clave = Column(String(255))


class Lead(Base):
    __tablename__ = "leads"
    id = Column(Integer, primary_key=True)
    codigo = Column(String(12), unique=True, index=True)
    nombre = Column(String(120))
    telefono = Column(String(20))
    canal = Column(String(20), index=True)
    periodo = Column(String(4), index=True)  # PRE | POST
    estado = Column(String(20), default="nuevo")
    score = Column(Integer, nullable=True)
    clasificacion = Column(String(10), nullable=True)  # Caliente | Tibio | Frío
    producto_interes_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    fecha_consulta = Column(DateTime, nullable=False, index=True)
    fecha_primera_respuesta = Column(DateTime, nullable=True)
    tiempo_respuesta_min = Column(Float, nullable=True)
    atendido_por = Column(String(30))
    es_demo = Column(Boolean, default=False)

    producto_interes = relationship("Producto")
    interacciones = relationship("Interaccion", back_populates="lead", order_by="Interaccion.fecha")
    seguimientos = relationship("Seguimiento", back_populates="lead", order_by="Seguimiento.fecha_programada")
    oportunidades = relationship("Oportunidad", back_populates="lead")
    reservas = relationship("Reserva", back_populates="lead", order_by="Reserva.fecha_creacion")


class Interaccion(Base):
    __tablename__ = "interacciones"
    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True)
    fecha = Column(DateTime, default=datetime.now)
    emisor = Column(String(15))  # cliente | agente | vendedor
    mensaje = Column(Text)
    intencion = Column(String(30), nullable=True)

    lead = relationship("Lead", back_populates="interacciones")


class Seguimiento(Base):
    __tablename__ = "seguimientos"
    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True)
    fecha_programada = Column(DateTime, nullable=False)
    fecha_realizada = Column(DateTime, nullable=True)
    tipo = Column(String(12))  # Automático | Manual
    origen = Column(String(12))  # n8n | agente | vendedor
    canal = Column(String(20))
    mensaje = Column(Text)
    estado = Column(String(12), default="pendiente", index=True)  # pendiente | realizado

    lead = relationship("Lead", back_populates="seguimientos")


class Oportunidad(Base):
    __tablename__ = "oportunidades"
    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    titulo = Column(String(160))
    monto = Column(Float, default=0)
    etapa = Column(String(15), default="Prospecto", index=True)
    gestionada = Column(Boolean, default=False)
    fecha_creacion = Column(DateTime, default=datetime.now)
    fecha_ultima_gestion = Column(DateTime, nullable=True)
    fecha_cierre = Column(DateTime, nullable=True)

    lead = relationship("Lead", back_populates="oportunidades")
    producto = relationship("Producto")


ESTADOS_RESERVA = ["Pendiente de pago", "Pagada", "Recogida", "Cancelada"]


class Reserva(Base):
    """Separación de productos con un adelanto; el cliente indica el día en que recoge en tienda."""
    __tablename__ = "reservas"
    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), index=True)
    oportunidad_id = Column(Integer, ForeignKey("oportunidades.id"), nullable=True)
    titulo = Column(String(160))
    monto_total = Column(Float, default=0)
    adelanto = Column(Float, default=0)
    fecha_recojo = Column(Date, nullable=False, index=True)
    estado = Column(String(20), default="Pendiente de pago", index=True)
    fecha_creacion = Column(DateTime, default=datetime.now)

    lead = relationship("Lead", back_populates="reservas")


class EjecucionAutomatizacion(Base):
    __tablename__ = "ejecuciones_automatizacion"
    id = Column(Integer, primary_key=True)
    fecha = Column(DateTime, default=datetime.now)
    origen = Column(String(20))
    procesados = Column(Integer, default=0)
    detalle = Column(String(255))
