import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bot, RotateCcw, Send } from 'lucide-react'
import { api, chatAgente, fmt } from '../api'
import { Card, ClasifBadge, EtapaBadge, PageHeader, TextoMensaje } from '../components'
import Traza from '../Traza'

const SUGERENCIAS = [
  'Hola, ¿cuánto cuesta la laptop Lenovo?',
  '¿Tienen stock del monitor Samsung curvo?',
  '¿Hacen delivery a Los Olivos?',
  '¿Puedo pagar por transferencia?',
  'Quiero comprarla, ¿me la separan?',
]

export default function Agente({ config }) {
  const [nombre, setNombre] = useState('')
  const [canal, setCanal] = useState('WhatsApp')
  const [mensajes, setMensajes] = useState([])
  const [texto, setTexto] = useState('')
  const [estado, setEstado] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const fin = useRef(null)
  const [params, setParams] = useSearchParams()
  const leadParam = params.get('lead')

  useEffect(() => { fin.current?.scrollIntoView({ behavior: 'smooth' }) }, [mensajes])

  // Reabre una conversación guardada (/agente?lead=ID) para revisarla o continuarla
  useEffect(() => {
    if (!leadParam) return
    api.get(`/leads/${leadParam}`).then((d) => {
      const op = [...d.oportunidades].reverse().find((o) => !['Ganada', 'Perdida'].includes(o.etapa)) ?? d.oportunidades.at(-1)
      setNombre(d.nombre ?? '')
      setCanal(d.canal)
      setMensajes(d.interacciones.map((i) => ({ de: i.emisor === 'cliente' ? 'cliente' : 'agente', texto: i.mensaje, hora: new Date(i.fecha) })))
      setEstado({
        lead_id: d.id, codigo: d.codigo, estado: d.estado, producto: d.producto_interes, score: d.score ?? 0,
        clasificacion: d.clasificacion, intenciones: [], motor: '—', via: 'historial',
        oportunidad: op ? { id: op.id, etapa: op.etapa, monto: op.monto } : null,
      })
    }).catch(() => setParams({}))
  }, [leadParam])

  async function enviar(msg) {
    const m = (msg ?? texto).trim()
    if (!m || enviando) return
    setTexto('')
    setMensajes((x) => [...x, { de: 'cliente', texto: m, hora: new Date() }])
    setEnviando(true)
    try {
      const t0 = performance.now()
      const r = await chatAgente({ mensaje: m, lead_id: estado?.lead_id, nombre, canal })
      const msTotal = Math.round(performance.now() - t0)
      setEstado(r)
      setMensajes((x) => [...x, { de: 'agente', texto: r.respuesta, hora: new Date(), meta: r, msTotal }])
    } catch (e) {
      setMensajes((x) => [...x, { de: 'agente', texto: `Error: ${e.message}`, hora: new Date() }])
    } finally {
      setEnviando(false)
    }
  }

  function nuevaConversacion() {
    setMensajes([]); setEstado(null); setNombre('')
    if (leadParam) setParams({})
  }

  return (
    <>
      <PageHeader title="Agente inteligente de ventas" subtitle="Simulador del canal de atención: cada mensaje se registra como lead, se clasifica y se mide el tiempo de respuesta">
        <button className="btn ghost" onClick={nuevaConversacion}><RotateCcw size={14} aria-hidden="true" />Nueva conversación</button>
      </PageHeader>
      <div className="chat-layout">
        <div className="chat">
          <div className="chat-head">
            <div className="avatar"><Bot size={20} aria-hidden="true" /></div>
            <div>
              <b>{config?.empresa ?? 'Tienda'} · Asistente virtual</b>
              <div className="muted small">{config?.ia_activa ? `${config.modelo_ia} · LLM local` : 'Motor de reglas + catálogo'} · en línea 24/7</div>
            </div>
            <select aria-label="Canal de atención" value={canal} onChange={(e) => setCanal(e.target.value)} disabled={!!estado}>
              {['WhatsApp', 'Instagram', 'Facebook', 'Web'].map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <div className="chat-body">
            {!estado && (
              <div className="chat-intro">
                <label htmlFor="nombre-cliente">Nombre del cliente potencial (opcional)</label>
                <input id="nombre-cliente" value={nombre} maxLength={120} onChange={(e) => setNombre(e.target.value)} placeholder="Ej. Ana Torres" />
              </div>
            )}
            {mensajes.map((m, i) => (
              <div key={i} className={`bubble ${m.de}`} dir="auto">
                <TextoMensaje texto={m.texto} />
                <div className="bubble-meta">
                  {m.hora.toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit' })}
                  {m.meta && ` · ${m.meta.motor} · intención: ${m.meta.intencion} · ${m.meta.tiempo_respuesta_seg} s`}
                </div>
                {m.meta && <Traza meta={m.meta} msTotal={m.msTotal} />}
              </div>
            ))}
            {enviando && <div className="bubble agente typing">escribiendo…</div>}
            <div ref={fin} />
          </div>
          <div className="chips">
            {SUGERENCIAS.map((s) => <button key={s} className="chip" disabled={enviando} onClick={() => enviar(s)}>{s}</button>)}
          </div>
          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); enviar() }}>
            <input aria-label="Mensaje del cliente" value={texto} maxLength={1000} onChange={(e) => setTexto(e.target.value)} placeholder="Escribe un mensaje como cliente…" />
            <button className="btn" disabled={enviando || !texto.trim()}><Send size={14} aria-hidden="true" />Enviar</button>
          </form>
        </div>

        <div className="side-panel">
          <Card title="Lead detectado">
            {estado ? (
              <dl className="dl">
                <dt>Código</dt><dd>{estado.codigo}</dd>
                <dt>Estado</dt><dd>{estado.estado}</dd>
                <dt>Producto de interés</dt><dd>{estado.producto ?? '—'}</dd>
                <dt>Lead score</dt><dd className="tabular"><span className={`score ${{ Caliente: 'hot', Tibio: 'warm', 'Frío': 'cold' }[estado.clasificacion] ?? ''}`} role="img" aria-label={`Score ${estado.score} de 100`}><i style={{ width: `${estado.score}%` }} /></span>{estado.score}/100</dd>
                <dt>Clasificación</dt><dd><ClasifBadge c={estado.clasificacion} /></dd>
                {estado.via === 'historial' ? (
                  <><dt>Conversación</dt><dd>Reabierta desde el historial; puedes continuarla</dd></>
                ) : (
                  <>
                    <dt>Intenciones</dt><dd>{estado.intenciones.join(', ')}</dd>
                    <dt>Motor de respuesta</dt><dd>{estado.motor}</dd>
                    <dt>Entrada</dt><dd>{estado.via === 'n8n' ? `Webhook n8n (ejecución #${estado.n8n_ejecucion})` : 'API directa (respaldo)'}</dd>
                  </>
                )}
              </dl>
            ) : <p className="muted">Envía un mensaje para registrar al cliente potencial.</p>}
          </Card>
          <Card title="Oportunidad comercial">
            {estado?.oportunidad ? (
              <dl className="dl">
                <dt>ID</dt><dd>#{estado.oportunidad.id}</dd>
                <dt>Etapa</dt><dd><EtapaBadge e={estado.oportunidad.etapa} /></dd>
                <dt>Monto</dt><dd>{fmt.soles(estado.oportunidad.monto)}</dd>
              </dl>
            ) : <p className="muted">Se crea automáticamente cuando el cliente consulta precio, stock o quiere comprar un producto.</p>}
          </Card>
          <Card title="Seguimiento automático">
            <p className="muted small">Al responder, el agente programa un seguimiento que n8n ejecuta {config ? `a los ${config.seguimiento_minutos} min` : ''} si el cliente no compra.</p>
          </Card>
        </div>
      </div>
    </>
  )
}
