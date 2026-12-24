import { useState } from 'react'
import { ExternalLink, Play } from 'lucide-react'
import { api, fmt, useApi } from '../api'
import { Card, EmptyState, ErrorState, Kpi, PageHeader } from '../components'

export default function Seguimientos() {
  const pendientes = useApi('/seguimientos?estado=pendiente')
  const realizados = useApi('/seguimientos?estado=realizado&limite=40')
  const ejecuciones = useApi('/automatizacion/ejecuciones')
  const [resultado, setResultado] = useState(null)
  const [ejecutando, setEjecutando] = useState(false)
  const [fallo, setFallo] = useState(null)

  async function ejecutar() {
    setEjecutando(true)
    setFallo(null)
    try {
      setResultado(await api.post('/automatizacion/seguimientos/ejecutar?forzar=true'))
      pendientes.reload(); realizados.reload(); ejecuciones.reload()
    } catch (e) {
      setFallo(e)
    } finally {
      setEjecutando(false)
    }
  }

  const error = pendientes.error || realizados.error || ejecuciones.error
  const ultima = ejecuciones.data?.[0]
  const pend = pendientes.data ?? []
  const ejec = ejecuciones.data ?? []
  const real = realizados.data ?? []

  return (
    <>
      <PageHeader title="Automatización de seguimientos" subtitle="n8n consulta cada 15 minutos los seguimientos vencidos y el sistema envía el mensaje al cliente potencial">
        <a className="btn ghost" href="http://localhost:5678" target="_blank" rel="noreferrer">Abrir n8n<ExternalLink size={14} aria-hidden="true" /></a>
        <button className="btn" onClick={ejecutar} disabled={ejecutando}><Play size={14} aria-hidden="true" />{ejecutando ? 'Ejecutando…' : 'Ejecutar ahora'}</button>
      </PageHeader>
      {(error || fallo) && <ErrorState error={error || fallo} onRetry={() => { pendientes.reload(); realizados.reload(); ejecuciones.reload() }} />}
      <div className="kpi-grid">
        <Kpi label="Seguimientos pendientes" value={fmt.entero(pend.length)} />
        <Kpi label="Ejecuciones registradas" value={fmt.entero(ejec.length)} hint={ultima ? `Última: ${fmt.fecha(ultima.fecha)}` : 'n8n aún no se ha ejecutado'} />
        <Kpi accent label="Enviados en la última ejecución" value={fmt.entero(ultima?.procesados ?? 0)} hint={ultima?.origen} />
      </div>
      {resultado && (
        <Card title={`Resultado: ${fmt.plural(resultado.procesados, 'seguimiento enviado', 'seguimientos enviados')}`}>
          {resultado.detalle.length === 0 && <p className="muted">No había seguimientos pendientes.</p>}
          {resultado.detalle.map((d, i) => <p key={i} dir="auto"><b>{d.lead}</b> {fmt.nombre(d.nombre)} ({d.canal}): {d.mensaje}</p>)}
        </Card>
      )}
      <div className="grid-2">
        <Card title="Pendientes (automáticos y derivaciones a asesor)">
          {pend.length === 0 ? <EmptyState titulo="No hay seguimientos pendientes">El agente programa uno cada vez que responde a un cliente que aún no compra.</EmptyState> : (
            <div className="table-wrap" style={{ maxHeight: 340 }}>
              <table className="table small stack">
                <thead><tr><th>Lead</th><th>Cliente</th><th>Canal</th><th>Tipo</th><th>Programado</th></tr></thead>
                <tbody>{pend.map((s) => (
                  <tr key={s.id}>
                    <td className="nowrap stack-titulo">{s.lead}</td><td className="wrap-text stack-ancho" dir="auto">{fmt.nombre(s.nombre)}</td><td data-label="Canal">{s.canal}</td>
                    <td className="stack-fin">{s.tipo === 'Manual' ? <span className="badge warm" title={s.mensaje ?? ''}>Asesor</span> : 'Automático'}</td>
                    <td className="nowrap tabular" data-label="Programado">{fmt.fecha(s.fecha_programada)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </Card>
        <Card title="Bitácora de ejecuciones de n8n">
          {ejec.length === 0 ? <EmptyState titulo="Sin ejecuciones todavía">Activa el flujo «Seguimientos automáticos» en n8n.</EmptyState> : (
            <div className="table-wrap" style={{ maxHeight: 340 }}>
              <table className="table small stack">
                <thead><tr><th>Fecha</th><th>Origen</th><th className="num">Enviados</th><th>Detalle</th></tr></thead>
                <tbody>{ejec.map((e) => <tr key={e.id}><td className="nowrap tabular stack-titulo">{fmt.fecha(e.fecha)}</td><td className="stack-fin">{e.origen}</td><td className="num" data-label="Enviados">{e.procesados}</td><td className="muted wrap-text" data-label="Detalle">{e.detalle || '—'}</td></tr>)}</tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
      <Card title="Últimos seguimientos realizados">
        {real.length === 0 ? <EmptyState titulo="Aún no se realizan seguimientos" /> : (
          <div className="table-wrap" style={{ maxHeight: 420 }}>
            <table className="table small stack">
              <thead><tr><th>Fecha</th><th>Lead</th><th>Cliente</th><th>Tipo</th><th>Origen</th><th>Mensaje</th></tr></thead>
              <tbody>{real.map((s) => <tr key={s.id}><td className="nowrap tabular stack-fin">{fmt.fecha(s.fecha_realizada)}</td><td className="nowrap stack-titulo">{s.lead}</td><td className="nowrap" dir="auto" data-label="Cliente">{fmt.nombre(s.nombre)}</td><td data-label="Tipo">{s.tipo}</td><td data-label="Origen">{s.origen}</td><td className="muted wrap-text stack-ancho">{s.mensaje}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
