"""Reportes por objetivo específico (OE1, OE2, OE3) con comparación preprueba / posprueba."""
from collections import defaultdict
from statistics import mean, median

from sqlalchemy.orm import Session, selectinload

from .models import ETAPAS, Lead

PERIODOS = ["PRE", "POST"]
NOMBRE_PERIODO = {"PRE": "Preprueba (sin agente)", "POST": "Posprueba (con agente)"}
CANALES = ["WhatsApp", "Instagram", "Facebook", "Web"]


def _leads(db: Session) -> list[Lead]:
    return (db.query(Lead)
            .options(selectinload(Lead.seguimientos), selectinload(Lead.oportunidades))
            .order_by(Lead.fecha_consulta).all())


def _r(x, d=2):
    return round(x, d) if x is not None else None


def _variacion(pre, post):
    if not pre:
        return None
    return round((post - pre) / pre * 100, 1)


def _rango(leads: list[Lead]) -> str:
    if not leads:
        return "-"
    return f"{leads[0].fecha_consulta:%d/%m/%Y} – {leads[-1].fecha_consulta:%d/%m/%Y}"


def _mes(lead: Lead) -> str:
    return lead.fecha_consulta.strftime("%Y-%m")


def reporte_oe1(db: Session) -> dict:
    leads = _leads(db)
    periodos, mensual = {}, []
    for p in PERIODOS:
        lp = [l for l in leads if l.periodo == p]
        tiempos = [l.tiempo_respuesta_min for l in lp if l.tiempo_respuesta_min is not None]
        buckets = {"≤ 1 min": 0, "1–10 min": 0, "10–60 min": 0, "1–4 h": 0, "> 4 h": 0, "Sin respuesta": 0}
        for l in lp:
            t = l.tiempo_respuesta_min
            key = ("Sin respuesta" if t is None else "≤ 1 min" if t <= 1 else "1–10 min" if t <= 10
                   else "10–60 min" if t <= 60 else "1–4 h" if t <= 240 else "> 4 h")
            buckets[key] += 1
        por_canal = {}
        for c in CANALES:
            tc = [l.tiempo_respuesta_min for l in lp if l.canal == c and l.tiempo_respuesta_min is not None]
            por_canal[c] = _r(mean(tc)) if tc else None
        periodos[p] = {
            "nombre": NOMBRE_PERIODO[p],
            "rango": _rango(lp),
            "leads": len(lp),
            "respondidos": len(tiempos),
            "sin_respuesta": len(lp) - len(tiempos),
            "promedio_min": _r(mean(tiempos)) if tiempos else None,
            "mediana_min": _r(median(tiempos)) if tiempos else None,
            "minimo_min": _r(min(tiempos)) if tiempos else None,
            "maximo_min": _r(max(tiempos)) if tiempos else None,
            "pct_menos_10min": _r(sum(1 for t in tiempos if t <= 10) / len(lp) * 100, 1) if lp else None,
            "por_canal": por_canal,
            "distribucion": [{"rango": k, "cantidad": v} for k, v in buckets.items()],
        }
        meses = defaultdict(list)
        for l in lp:
            if l.tiempo_respuesta_min is not None:
                meses[_mes(l)].append(l.tiempo_respuesta_min)
        mensual += [{"mes": m, "periodo": p, "valor": _r(mean(v))} for m, v in sorted(meses.items())]
    pre, post = periodos["PRE"]["promedio_min"], periodos["POST"]["promedio_min"]
    var = _variacion(pre, post) if pre and post is not None else None
    interp = None
    if var is not None:
        interp = (f"El tiempo promedio de respuesta pasó de {pre:.2f} min en la preprueba a {post:.2f} min en la "
                  f"posprueba, una variación de {var:+.1f} %. El porcentaje de clientes potenciales atendidos en "
                  f"10 minutos o menos pasó de {periodos['PRE']['pct_menos_10min']} % a "
                  f"{periodos['POST']['pct_menos_10min']} %.")
    return {"objetivo": "OE1", "indicador": "Tiempo promedio de respuesta (minutos)",
            "dimension": "Atención de clientes potenciales", "periodos": periodos,
            "variacion_pct": var, "mensual": mensual, "interpretacion": interp}


def reporte_oe2(db: Session) -> dict:
    leads = _leads(db)
    periodos, mensual = {}, []
    for p in PERIODOS:
        lp = [l for l in leads if l.periodo == p]
        conteos = [sum(1 for s in l.seguimientos if s.estado == "realizado") for l in lp]
        segs = [s for l in lp for s in l.seguimientos if s.estado == "realizado"]
        dist = {"0": 0, "1": 0, "2": 0, "3": 0, "4 o más": 0}
        for c in conteos:
            dist["4 o más" if c >= 4 else str(c)] += 1
        periodos[p] = {
            "nombre": NOMBRE_PERIODO[p],
            "rango": _rango(lp),
            "leads": len(lp),
            "total_seguimientos": len(segs),
            "promedio_por_lead": _r(mean(conteos)) if conteos else None,
            "leads_con_seguimiento": sum(1 for c in conteos if c > 0),
            "leads_sin_seguimiento": sum(1 for c in conteos if c == 0),
            "pct_con_seguimiento": _r(sum(1 for c in conteos if c > 0) / len(lp) * 100, 1) if lp else None,
            "automaticos": sum(1 for s in segs if s.tipo == "Automático"),
            "manuales": sum(1 for s in segs if s.tipo == "Manual"),
            "pendientes": sum(1 for l in lp for s in l.seguimientos if s.estado == "pendiente"),
            "distribucion": [{"seguimientos": k, "leads": v} for k, v in dist.items()],
        }
        meses = defaultdict(list)
        for l, c in zip(lp, conteos):
            meses[_mes(l)].append(c)
        mensual += [{"mes": m, "periodo": p, "valor": _r(mean(v))} for m, v in sorted(meses.items())]
    pre, post = periodos["PRE"]["promedio_por_lead"], periodos["POST"]["promedio_por_lead"]
    var = _variacion(pre, post) if pre and post is not None else None
    interp = None
    if var is not None:
        interp = (f"El número promedio de seguimientos por cliente potencial pasó de {pre:.2f} en la preprueba a "
                  f"{post:.2f} en la posprueba ({var:+.1f} %). Los clientes potenciales sin ningún seguimiento "
                  f"pasaron de {periodos['PRE']['leads_sin_seguimiento']} a {periodos['POST']['leads_sin_seguimiento']}; "
                  f"en la posprueba, {periodos['POST']['automaticos']} seguimientos fueron automáticos (n8n).")
    return {"objetivo": "OE2", "indicador": "Número de seguimientos realizados por cliente potencial",
            "dimension": "Seguimiento de clientes potenciales", "periodos": periodos,
            "variacion_pct": var, "mensual": mensual, "interpretacion": interp}


def reporte_oe3(db: Session) -> dict:
    leads = _leads(db)
    periodos, mensual = {}, []
    for p in PERIODOS:
        lp = [l for l in leads if l.periodo == p]
        ops = [o for l in lp for o in l.oportunidades]
        gest = [o for o in ops if o.gestionada]
        ganadas = [o for o in ops if o.etapa == "Ganada"]
        periodos[p] = {
            "nombre": NOMBRE_PERIODO[p],
            "rango": _rango(lp),
            "leads": len(lp),
            "registradas": len(ops),
            "gestionadas": len(gest),
            "pct_gestionadas": _r(len(gest) / len(ops) * 100, 1) if ops else None,
            "no_gestionadas": len(ops) - len(gest),
            "ganadas": len(ganadas),
            "perdidas": sum(1 for o in ops if o.etapa == "Perdida"),
            "en_proceso": sum(1 for o in ops if o.etapa not in ("Ganada", "Perdida")),
            "tasa_conversion": _r(len(ganadas) / len(ops) * 100, 1) if ops else None,
            "monto_ganado": _r(sum(o.monto for o in ganadas)),
            "monto_pipeline": _r(sum(o.monto for o in ops if o.etapa not in ("Ganada", "Perdida"))),
            "embudo": [{"etapa": e, "cantidad": sum(1 for o in ops if o.etapa == e)} for e in ETAPAS],
        }
        meses = defaultdict(int)
        for l in lp:
            meses[_mes(l)] += sum(1 for o in l.oportunidades if o.gestionada)
        mensual += [{"mes": m, "periodo": p, "valor": v} for m, v in sorted(meses.items())]
    pre, post = periodos["PRE"]["gestionadas"], periodos["POST"]["gestionadas"]
    var = _variacion(pre, post) if pre else None
    interp = None
    if var is not None:
        interp = (f"Las oportunidades comerciales gestionadas pasaron de {pre} en la preprueba a {post} en la "
                  f"posprueba ({var:+.1f} %). El porcentaje de oportunidades gestionadas pasó de "
                  f"{periodos['PRE']['pct_gestionadas']} % a {periodos['POST']['pct_gestionadas']} % y la tasa de "
                  f"conversión de {periodos['PRE']['tasa_conversion']} % a {periodos['POST']['tasa_conversion']} %.")
    return {"objetivo": "OE3", "indicador": "Número de oportunidades comerciales gestionadas",
            "dimension": "Gestión de oportunidades comerciales", "periodos": periodos,
            "variacion_pct": var, "mensual": mensual, "interpretacion": interp}


def reporte_general(db: Session) -> dict:
    oe1, oe2, oe3 = reporte_oe1(db), reporte_oe2(db), reporte_oe3(db)
    leads = _leads(db)
    post = [l for l in leads if l.periodo == "POST"]
    clasif = {c: sum(1 for l in post if l.clasificacion == c) for c in ("Caliente", "Tibio", "Frío")}
    canales = [{"canal": c, **{p: sum(1 for l in leads if l.periodo == p and l.canal == c) for p in PERIODOS}}
               for c in CANALES]
    return {
        "indicadores": [
            {"objetivo": "OE1", "indicador": oe1["indicador"], "unidad": "min", "mejor": "menor",
             "pre": oe1["periodos"]["PRE"]["promedio_min"], "post": oe1["periodos"]["POST"]["promedio_min"],
             "variacion_pct": oe1["variacion_pct"]},
            {"objetivo": "OE2", "indicador": oe2["indicador"], "unidad": "seg./lead", "mejor": "mayor",
             "pre": oe2["periodos"]["PRE"]["promedio_por_lead"], "post": oe2["periodos"]["POST"]["promedio_por_lead"],
             "variacion_pct": oe2["variacion_pct"]},
            {"objetivo": "OE3", "indicador": oe3["indicador"], "unidad": "oport.", "mejor": "mayor",
             "pre": oe3["periodos"]["PRE"]["gestionadas"], "post": oe3["periodos"]["POST"]["gestionadas"],
             "variacion_pct": oe3["variacion_pct"]},
        ],
        "totales": {p: {"leads": oe1["periodos"][p]["leads"], "rango": oe1["periodos"][p]["rango"],
                        "oportunidades": oe3["periodos"][p]["registradas"],
                        "ganadas": oe3["periodos"][p]["ganadas"],
                        "monto_ganado": oe3["periodos"][p]["monto_ganado"]} for p in PERIODOS},
        "clasificacion_post": [{"clasificacion": k, "cantidad": v} for k, v in clasif.items()],
        "canales": canales,
        "mensual_oe1": oe1["mensual"],
        "embudo_post": oe3["periodos"]["POST"]["embudo"],
    }


def ficha_registro(db: Session, periodo: str | None = None) -> list[dict]:
    filas = []
    for l in _leads(db):
        if periodo and l.periodo != periodo:
            continue
        filas.append({
            "n": len(filas) + 1,
            "periodo": "Preprueba" if l.periodo == "PRE" else "Posprueba",
            "id_lead": l.codigo,
            "fecha": l.fecha_consulta.strftime("%d/%m/%Y"),
            "canal": l.canal,
            "hora_consulta": l.fecha_consulta.strftime("%H:%M"),
            "hora_respuesta": l.fecha_primera_respuesta.strftime("%d/%m %H:%M") if l.fecha_primera_respuesta else "—",
            "tiempo_respuesta_min": l.tiempo_respuesta_min,
            "n_seguimientos": sum(1 for s in l.seguimientos if s.estado == "realizado"),
            "oportunidad_gestionada": "Sí" if any(o.gestionada for o in l.oportunidades)
                                      else ("No" if l.oportunidades else "Sin oportunidad"),
        })
    return filas
