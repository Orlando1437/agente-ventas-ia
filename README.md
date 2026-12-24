# 🤖 agente-ventas-ia

![CI](https://github.com/Orlando1437/agente-ventas-ia/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Ollama](https://img.shields.io/badge/Ollama-Qwen3-000000)
![n8n](https://img.shields.io/badge/n8n-EA4B71?logo=n8n&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)

**Agente inteligente de ventas para una MYPE**: atiende a los clientes por chat (WhatsApp y redes, vía n8n),
detecta qué quieren, los clasifica (lead scoring), responde con un modelo de lenguaje **local** (Qwen3 en Ollama),
programa seguimientos automáticos y mide los indicadores comerciales antes y después de usarlo.

> 🎓 **Proyecto de tesis** (UPN, 2026): *Implementación de un agente inteligente de ventas comerciales para mejorar la
> gestión de ventas en una MYPE de Lima Metropolitana*. El sistema está terminado y probado con datos de una MYPE
> demostrativa ("TecnoMarket Lima"); la validación con una empresa real está pendiente.

*AI sales agent for a small business: local LLM (Qwen3 on Ollama) with rule-based fallback, lead scoring,
automated follow-ups with n8n, and before/after KPIs. FastAPI + React + MySQL, all in Docker.*

![Dashboard comercial](docs/capturas/01_dashboard.png)

## Qué hace
- **Chat con el cliente:** cada mensaje se registra como lead, se detectan intenciones (precio, stock, compra, pago,
  envío, reserva, desinterés…) y se reconocen los productos del catálogo que menciona.
- **Respuesta con IA local:** Qwen3 14B en Ollama redacta la respuesta con el catálogo, las políticas y el historial.
  Si no responde, usa Claude (opcional) y, como último respaldo, **reglas de negocio**: el cliente nunca se queda sin respuesta.
- **Datos sensibles fuera del modelo:** precios, resúmenes de pedido y cuentas bancarias los pone el sistema, no el LLM.
- **Lead scoring:** puntos por intención (compra +30, pago +25, desinterés −30…) → Caliente / Tibio / Frío.
- **Embudo de oportunidades:** Prospecto → Calificado → Cotización → Negociación → Ganada / Perdida.
- **Reservas** con adelanto y fecha de recojo leída del mensaje ("el viernes", "el 12 de diciembre").
- **Seguimientos automáticos con n8n:** cada 15 minutos, hasta 3 mensajes por cliente que no compró.
- **Indicadores de la tesis:** tiempo de respuesta (OE1), seguimientos por cliente (OE2) y oportunidades
  gestionadas (OE3), comparando preprueba y posprueba, con ficha de registro exportable a CSV.
- **Traza de cada respuesta:** qué reglas se aplicaron, qué se envió al modelo y cuánto tardó cada paso.

| Agente (chat) | Cómo respondió (traza) |
|---|---|
| ![Chat](docs/capturas/02_agente_chat.png) | ![Traza](docs/capturas/15_traza_respuesta.png) |

| Leads y scoring | Embudo de ventas |
|---|---|
| ![Leads](docs/capturas/03_leads_scoring.png) | ![Embudo](docs/capturas/06_embudo_ventas.png) |

![Flujo de n8n](docs/capturas/10_n8n_flujo.png)

## Arquitectura

```
Cliente (WhatsApp / redes) ──► n8n (webhook) ──► API FastAPI ──► Ollama (Qwen3, local)
                                                   │   └──► reglas de negocio (respaldo)
Sistema web React ◄────────────────────────────────┤
                                                   └──► MySQL
n8n (cada 15 min) ──► POST /api/automatizacion/seguimientos/ejecutar
```

| Servicio | Contenedor | URL local |
|---|---|---|
| Sistema web (React + Vite + Recharts) | `av_frontend` | http://localhost:5180 |
| API (FastAPI) y documentación | `av_backend` | http://localhost:8010/docs |
| n8n | `av_n8n` | http://localhost:5678 |
| Ollama | `av_ollama` | http://localhost:11434 |
| MySQL 8.4 | `av_mysql` | localhost:3307 |

## Levantar

```bash
cp .env.example .env          # y elegir MYSQL_PASSWORD / MYSQL_ROOT_PASSWORD
docker compose up -d --build
docker exec av_ollama ollama pull qwen3:14b
docker exec av_n8n n8n import:workflow --input=/workflows/seguimientos_automaticos.json
docker exec av_n8n n8n import:workflow --input=/workflows/canal_whatsapp_entrante.json
docker exec av_n8n n8n publish:workflow --id=AVSeguimientos01
docker exec av_n8n n8n publish:workflow --id=AVWhatsApp000001
docker restart av_n8n
```

**Sin tarjeta NVIDIA:** `docker compose -f docker-compose.yml -f docker-compose.sin-gpu.yml up -d` y un modelo más
chico en `.env` (`OLLAMA_MODEL=qwen3:4b`). Sin ningún modelo, el agente responde con las reglas.

## Pruebas

84 casos con pytest:
- **Caja blanca** (`backend/tests/test_caja_blanca.py`): intenciones, búsqueda de productos, scoring, fechas,
  envíos, reservas y armado de respuestas, importando el código del agente.
- **Caja negra** (`backend/tests/test_caja_negra.py`): la API en ejecución por HTTP (chat, leads, seguimientos,
  oportunidades, reportes). Los clientes que crean se borran al terminar.

```bash
cd backend
pip install -r requirements.txt pytest
pytest            # las de caja negra necesitan el sistema levantado (docker compose up -d)
```

## Datos de prueba vs. datos reales

Con `SEED_DEMO=true` se cargan datos de una MYPE demostrativa (marcados con `es_demo`; la interfaz muestra un aviso).
**No son resultados de la investigación.** Para la empresa real: `SEED_DEMO=false`, borrar el volumen
(`docker compose down -v`), registrar la preprueba con `PERIODO_ACTUAL=PRE` y cambiar a `POST` al poner en marcha el agente.

## Documentación
- [COMO-FUNCIONA.md](COMO-FUNCIONA.md): recorrido por el código y decisiones de diseño.

---
Hecho por [Jean Orlando Solis Castillo](https://github.com/Orlando1437).
