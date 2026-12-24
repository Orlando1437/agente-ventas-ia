# agente-ventas-ia

Sistema de la tesis UPN 2026 de Orlando (agente inteligente de ventas para una MYPE). Repo público de portafolio.
Datos de una MYPE demostrativa ("TecnoMarket Lima"); nada de Deltron.

## Estructura
- `backend/app/`: FastAPI. `agent.py` (intenciones, productos, scoring, respuesta Ollama → Claude → reglas,
  seguimientos), `main.py` (endpoints `/api/...`), `reports.py` (OE1, OE2, OE3), `models.py`, `seed.py` (datos demo).
- `frontend/`: React 18 + Vite + Recharts + lucide (nginx en Docker).
- `n8n/`: flujos de seguimientos automáticos (cada 15 min) y mensaje entrante (webhook).
- `docs/capturas/`: capturas del README.
- `evidencias/` y `.claude/`: **ignorados por Git** (documentos de la tesis antes de la sustentación; skills de terceros).

## Reglas
- Estructura plana a propósito: coincide con lo que describe la tesis. No reorganizar sin preguntar.
- El LLM nunca escribe montos ni cuentas: los agrega el sistema (`bloque_datos_pago`, `resumen_pedido`, `limpiar_cierre`).
- Contraseñas de MySQL solo en `.env` (`MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`); el compose falla si faltan.
- Textos de la interfaz en español con tildes.

## Puertos (revisados con puertos-docker)
5180 web · 8010 API · 5678 n8n · 11434 Ollama · 3307 MySQL.

## Comandos
- `docker compose up -d --build` (sin GPU: añadir `-f docker-compose.sin-gpu.yml`).
- Pruebas: `cd backend && ../.venv/Scripts/python -m pytest` → 84 casos (caja negra necesita el sistema levantado;
  lee `MYSQL_PASSWORD` del `.env` de la raíz).
