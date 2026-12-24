import { useParams } from 'react-router-dom'
import { Printer } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fmt, mensualARows, useApi } from '../api'
import { Card, COLOR, EmptyState, ErrorState, Kpi, Loading, NOMBRE, PageHeader, Variacion } from '../components'

// Filas de la tabla comparativa por objetivo: [etiqueta, campo, formato]
const CONFIG = {
  oe1: {
    titulo: 'OE1 · Tiempo de respuesta en la atención de clientes potenciales',
    mejor: 'menor',
    principal: ['Tiempo promedio de respuesta', 'promedio_min', (v) => `${fmt.num(v)} min`],
    filas: [
      ['Leads registrados', 'leads', (v) => v],
      ['Leads respondidos', 'respondidos', (v) => v],
      ['Leads sin respuesta', 'sin_respuesta', (v) => v],
      ['Tiempo promedio de respuesta (min)', 'promedio_min', (v) => fmt.num(v)],
      ['Mediana (min)', 'mediana_min', (v) => fmt.num(v)],
      ['Tiempo mínimo (min)', 'minimo_min', (v) => fmt.num(v)],
      ['Tiempo máximo (min)', 'maximo_min', (v) => fmt.num(v)],
      ['% atendidos en ≤ 10 min', 'pct_menos_10min', (v) => `${fmt.num(v, 1)} %`],
    ],
    distribucion: { key: 'rango', valor: 'cantidad', titulo: 'Distribución de tiempos de respuesta (leads)' },
    mensual: 'Tiempo promedio de respuesta por mes (min)',
  },
  oe2: {
    titulo: 'OE2 · Seguimiento de clientes potenciales',
    mejor: 'mayor',
    principal: ['Seguimientos por cliente potencial', 'promedio_por_lead', (v) => fmt.num(v)],
    filas: [
      ['Leads registrados', 'leads', (v) => v],
      ['Total de seguimientos realizados', 'total_seguimientos', (v) => v],
      ['N.° promedio de seguimientos por lead', 'promedio_por_lead', (v) => fmt.num(v)],
      ['Leads con al menos un seguimiento', 'leads_con_seguimiento', (v) => v],
      ['Leads sin seguimiento', 'leads_sin_seguimiento', (v) => v],
      ['% leads con seguimiento', 'pct_con_seguimiento', (v) => `${fmt.num(v, 1)} %`],
      ['Seguimientos automáticos (n8n)', 'automaticos', (v) => v],
      ['Seguimientos manuales', 'manuales', (v) => v],
    ],
    distribucion: { key: 'seguimientos', valor: 'leads', titulo: 'Leads según número de seguimientos recibidos' },
    mensual: 'Promedio de seguimientos por lead, por mes',
  },
  oe3: {
    titulo: 'OE3 · Gestión de oportunidades comerciales',
    mejor: 'mayor',
    principal: ['Oportunidades gestionadas', 'gestionadas', (v) => v],
    filas: [
      ['Oportunidades registradas', 'registradas', (v) => v],
      ['Oportunidades gestionadas', 'gestionadas', (v) => v],
      ['% oportunidades gestionadas', 'pct_gestionadas', (v) => `${fmt.num(v, 1)} %`],
      ['Oportunidades sin gestión', 'no_gestionadas', (v) => v],
      ['Ganadas', 'ganadas', (v) => v],
      ['Perdidas', 'perdidas', (v) => v],
      ['En proceso', 'en_proceso', (v) => v],
      ['Tasa de conversión', 'tasa_conversion', (v) => `${fmt.num(v, 1)} %`],
      ['Monto ganado', 'monto_ganado', (v) => fmt.soles(v)],
    ],
    distribucion: { key: 'etapa', valor: 'cantidad', titulo: 'Embudo de ventas por etapa', fuente: 'embudo' },
    mensual: 'Oportunidades gestionadas por mes',
  },
}

export default function Reporte() {
  const { oe } = useParams()
  const cfg = CONFIG[oe]
  const { data: r, error, loading, reload } = useApi(`/reportes/${cfg ? oe : 'oe1'}`)
  if (!cfg) return <EmptyState titulo="Reporte no encontrado">Elige OE1, OE2 u OE3 en el menú.</EmptyState>
  const header = (
    <PageHeader title={cfg.titulo} subtitle={r ? `Dimensión: ${r.dimension} · Indicador: ${r.indicador}` : null}>
      <button className="btn ghost" onClick={() => window.print()}><Printer size={14} aria-hidden="true" />Imprimir</button>
    </PageHeader>
  )
  if (loading) return <>{header}<Loading bloques={[96, 340, 280]} /></>
  if (error) return <>{header}<ErrorState error={error} onRetry={reload} /></>

  const { PRE, POST } = r.periodos
  const [lab, campo, f] = cfg.principal
  const fuente = cfg.distribucion.fuente ?? 'distribucion'
  const dist = PRE[fuente].map((x, i) => ({ nombre: x[cfg.distribucion.key], PRE: x[cfg.distribucion.valor], POST: POST[fuente][i][cfg.distribucion.valor] }))
  const canal = oe === 'oe1' ? Object.keys(PRE.por_canal).map((c) => ({ canal: c, PRE: PRE.por_canal[c], POST: POST.por_canal[c] })) : null

  return (
    <>
      {header}
      <div className="kpi-grid">
        <Kpi label={`${lab} · preprueba`} value={f(PRE[campo])} hint={PRE.rango} />
        <Kpi label={`${lab} · posprueba`} value={f(POST[campo])} hint={POST.rango} accent />
        <Kpi label="Variación" value={<Variacion valor={r.variacion_pct} mejor={cfg.mejor} />} hint={cfg.mejor === 'menor' ? 'Menor es mejor' : 'Mayor es mejor'} />
      </div>
      <div className="grid-2">
        <Card title="Tabla comparativa preprueba / posprueba">
          <table className="table">
            <thead><tr><th>Medida</th><th className="num">{NOMBRE.PRE}</th><th className="num">{NOMBRE.POST}</th></tr></thead>
            <tbody>{cfg.filas.map(([l, c, fx]) => (
              <tr key={c}><td>{l}</td><td className="num">{fx(PRE[c])}</td><td className="num"><b>{fx(POST[c])}</b></td></tr>
            ))}</tbody>
          </table>
          {r.interpretacion && <p className="interp"><b>Interpretación:</b> {r.interpretacion}</p>}
        </Card>
        <Card title={cfg.distribucion.titulo}>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={dist}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="nombre" interval={0} tick={{ fontSize: 12 }} /><YAxis />
              <Tooltip /><Legend />
              <Bar isAnimationActive={false} dataKey="PRE" name={NOMBRE.PRE} fill={COLOR.PRE} radius={[4, 4, 0, 0]} />
              <Bar isAnimationActive={false} dataKey="POST" name={NOMBRE.POST} fill={COLOR.POST} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title={cfg.mensual}>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={mensualARows(r.mensual)}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="mes" /><YAxis />
              <Tooltip /><Legend />
              <Line isAnimationActive={false} dataKey="PRE" name={NOMBRE.PRE} stroke={COLOR.PRE} strokeWidth={3} />
              <Line isAnimationActive={false} dataKey="POST" name={NOMBRE.POST} stroke={COLOR.POST} strokeWidth={3} />
            </LineChart>
          </ResponsiveContainer>
        </Card>
        {canal ? (
          <Card title="Tiempo promedio de respuesta por canal (min)">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={canal}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="canal" /><YAxis />
                <Tooltip /><Legend />
                <Bar isAnimationActive={false} dataKey="PRE" name={NOMBRE.PRE} fill={COLOR.PRE} radius={[4, 4, 0, 0]} />
                <Bar isAnimationActive={false} dataKey="POST" name={NOMBRE.POST} fill={COLOR.POST} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        ) : (
          <Card title={oe === 'oe2' ? 'Seguimientos por tipo' : 'Resultado de las oportunidades'}>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={oe === 'oe2'
                ? [{ n: 'Automáticos', PRE: PRE.automaticos, POST: POST.automaticos }, { n: 'Manuales', PRE: PRE.manuales, POST: POST.manuales }]
                : [{ n: 'Gestionadas', PRE: PRE.gestionadas, POST: POST.gestionadas }, { n: 'Sin gestión', PRE: PRE.no_gestionadas, POST: POST.no_gestionadas }, { n: 'Ganadas', PRE: PRE.ganadas, POST: POST.ganadas }]}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="n" /><YAxis />
                <Tooltip /><Legend />
                <Bar isAnimationActive={false} dataKey="PRE" name={NOMBRE.PRE} fill={COLOR.PRE} radius={[4, 4, 0, 0]} />
                <Bar isAnimationActive={false} dataKey="POST" name={NOMBRE.POST} fill={COLOR.POST} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        )}
      </div>
    </>
  )
}
