# Cómo funciona agente-ventas-ia

Guía para explicar el proyecto (por ejemplo, en una entrevista): qué pasa con un mensaje de un cliente,
dónde está cada cosa en el código y por qué se tomó cada decisión.

## 1. El recorrido de un mensaje

Todo ocurre en `atender_mensaje()` (`backend/app/agent.py`), que llama `POST /api/agente/chat`:

1. **Entrada.** El mensaje llega desde el chat del sistema web o desde n8n (flujo `canal_whatsapp_entrante.json`,
   webhook `mensaje-entrante`), que lo reenvía a la API y devuelve la respuesta al canal.
2. **Lead.** Si el cliente es nuevo se crea un lead (`L-0001`, `L-0002`…) con score 10, en el periodo actual
   (`PRE` = antes del agente, `POST` = con el agente).
3. **Reglas de negocio** (milisegundos, siempre se ejecutan):
   - `detectar_intenciones()`: busca palabras clave en el texto normalizado (sin tildes ni mayúsculas).
     El orden importa: "lo voy a pensar, gracias" es **desinterés**, no una despedida.
   - `buscar_productos()`: compara las palabras clave de cada producto como palabras completas; descarta
     coincidencias solo genéricas ("gamer") si hay una mejor ("audífonos gamer" no suma la laptop gamer).
   - Fechas de recojo: `extraer_fecha()` entiende "el viernes", "mañana", "el 12 de diciembre".
4. **Respuesta.** `respuesta_ia()` arma un *prompt* con el catálogo, las políticas (envíos, pagos, reservas),
   el nombre del cliente y los últimos mensajes, y prueba los motores en orden:
   **Qwen3 14B en Ollama** (local) → **Claude** (opcional, si hay `ANTHROPIC_API_KEY`) → **reglas + plantillas**.
5. **Lo que el modelo no escribe.** Precios, resumen del pedido y cuentas bancarias los agrega el sistema desde la
   base y el `.env` (`bloque_datos_pago`, `resumen_pedido`). `limpiar_cierre()` quita del texto del modelo cualquier
   monto o número de cuenta que haya inventado. Un LLM chico puede alucinar un número; el sistema no.
6. **Lead scoring.** Se suman puntos por intención (`PUNTOS`: compra +30, pago +25, reserva +25, precio +15,
   producto mencionado +10, desinterés −30), con tope 0–100. `clasificar()`: ≥70 Caliente, ≥40 Tibio, si no Frío.
7. **Oportunidad.** Si pregunta precio o stock de un producto → etapa *Cotización*; si quiere comprar, pagar o
   reservar → *Negociación*. Una oportunidad puede juntar varios productos (teclado + mouse).
8. **Seguimiento.** Se programa uno automático (por defecto a las 24 h). Si pide un asesor, queda además un
   seguimiento manual para el vendedor.
9. **Traza.** La respuesta trae la lista de pasos (reglas, prompt, cada motor con su tiempo, guardado en MySQL)
   que el chat muestra bajo cada mensaje en "Cómo respondió el agente".

## 2. Seguimientos automáticos (n8n)

El flujo `seguimientos_automaticos.json` corre **cada 15 minutos** y llama
`POST /api/automatizacion/seguimientos/ejecutar`. `ejecutar_seguimientos()` envía los seguimientos vencidos,
programa el siguiente a las 48 h (máximo 3 por cliente) y cancela los de clientes que ya compraron o se perdieron.
Cada ejecución queda registrada en `ejecuciones_automatizacion`.

## 3. Los indicadores de la tesis (`backend/app/reports.py`)

| Objetivo | Indicador | Cómo se calcula |
|---|---|---|
| OE1 | Tiempo promedio de respuesta (min) | `fecha_primera_respuesta − fecha_consulta` de cada lead |
| OE2 | Seguimientos por cliente potencial | seguimientos realizados ÷ leads |
| OE3 | Oportunidades comerciales gestionadas | oportunidades con `gestionada = true` |

Cada reporte compara **preprueba** (sin agente) contra **posprueba** (con agente) y calcula la variación.
La ficha de registro (anexo de la tesis) se exporta a CSV.

## 4. Modelo de datos (`backend/app/models.py`)
`productos`, `leads`, `interacciones` (cada mensaje), `seguimientos`, `oportunidades`, `reservas` y
`ejecuciones_automatizacion`. Las tablas se crean al iniciar (`Base.metadata.create_all`) y, con `SEED_DEMO=true`,
se cargan datos de una MYPE demostrativa marcados con `es_demo`.

## 5. Decisiones de diseño
- **LLM local (Ollama):** una MYPE no tiene presupuesto para una API por mensaje y los datos de sus clientes
  no salen de su equipo. Qwen3 14B responde en ~2 s con GPU.
- **Reglas siempre activas:** clasifican y puntúan aunque el modelo falle, y lo hacen en milisegundos y de forma
  explicable (importante para medir indicadores en una tesis).
- **n8n para los canales y la automatización:** conectar WhatsApp o programar tareas se configura en n8n sin
  tocar la API.
- **Todo en Docker Compose:** se levanta igual en cualquier PC; hay un compose alternativo para equipos sin GPU.

## 6. Pruebas
- **Caja blanca** (`test_caja_blanca.py`): funciones del agente importadas directamente, sin LLM
  (`OLLAMA_URL` vacío): intenciones, productos, scoring, fechas, envíos, reservas y respuestas.
- **Caja negra** (`test_caja_negra.py`): la API levantada, por HTTP (`localhost:8010`). Los leads de prueba
  se borran al terminar (`conftest.py`).

## 7. Limitaciones y qué mejoraría
- **Validación real pendiente:** los resultados actuales son de datos de prueba; falta la preprueba y posprueba
  con una MYPE real.
- **Sin autenticación:** la API y el sistema web no tienen login (pensado para correr en el equipo de la tienda).
  Antes de exponerlo a internet: login con JWT y CORS restringido.
- **Migraciones:** usa `create_all`; para cambios de esquema en producción conviene Alembic.
- **Intenciones por palabras clave:** son rápidas y explicables, pero no entienden sinónimos nuevos; se podría
  sumar un clasificador con embeddings.
