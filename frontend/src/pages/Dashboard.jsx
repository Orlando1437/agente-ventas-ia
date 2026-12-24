import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fmt, mensualARows, useApi } from '../api'
import { Card, COLOR, ErrorState, Kpi, Loading, NOMBRE, PageHeader, Variacion } from '../components'

const CLASIF_COLOR = { Caliente: '#dc2626', Tibio: '#f59e0b', 'Frío': '#0ea5e9' }
const SIN_ANIM = { isAnimationActive: false }

export default function Dashboard() {
  const { data: d, error, loading, reload } = useApi('/reportes/general')
  const header = <PageHeader title="Dashboard comercial" subtitle="Objetivo general: gestión de ventas antes y después de implementar el agente inteligente" />
  if (loading) return <>{header}<Loading bloques={[96, 200, 280]} /></>
  if (error) return <>{header}<ErrorState error={error} onRetry={reload} /></>

  const [oe1, oe2, oe3] = d.indicadores
  const decimales = (i) => (i.objetivo === 'OE3' ? 0 : 2)
  return (
    <>
      {header}
      <div className="kpi-grid">
        <Kpi label="Leads atendidos (posprueba)" value={fmt.entero(d.totales.POST.leads)} hint={d.totales.POST.rango} />
        <Kpi accent label="Tiempo prom. de respuesta" value={`${fmt.num(oe1.post)} min`} hint={<>Antes {fmt.num(oe1.pre)} min <Variacion valor={oe1.variacion_pct} mejor="menor" /></>} />
        <Kpi accent label="Seguimientos por lead" value={fmt.num(oe2.post)} hint={<>Antes {fmt.num(oe2.pre)} <Variacion valor={oe2.variacion_pct} mejor="mayor" /></>} />
        <Kpi accent label="Oportunidades gestionadas" value={fmt.entero(oe3.post)} hint={<>Antes {fmt.entero(oe3.pre)} <Variacion valor={oe3.variacion_pct} mejor="mayor" /></>} />
        <Kpi label="Ventas ganadas (posprueba)" value={fmt.soles(d.totales.POST.monto_ganado)} hint={`${fmt.plural(d.totales.POST.ganadas, 'venta', 'ventas')} · antes ${fmt.soles(d.totales.PRE.monto_ganado)}`} />
      </div>

      <Card title="Indicadores de gestión de ventas: preprueba vs. posprueba">
        <div className="table-wrap">
          <table className="table stack">
            <thead><tr><th>Objetivo</th><th>Indicador</th><th className="num">Preprueba</th><th className="num">Posprueba</th><th className="num">Variación</th></tr></thead>
            <tbody>
              {d.indicadores.map((i) => (
                <tr key={i.objetivo}>
                  <td className="stack-titulo"><b>{i.objetivo}</b></td><td className="wrap-text stack-ancho">{i.indicador}</td>
                  <td className="num" data-label="Preprueba">{fmt.num(i.pre, decimales(i))} {i.unidad}</td>
                  <td className="num" data-label="Posprueba"><b>{fmt.num(i.post, decimales(i))} {i.unidad}</b></td>
                  <td className="num stack-fin"><Variacion valor={i.variacion_pct} mejor={i.mejor} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid-2">
        <Card title="Tiempo promedio de respuesta por mes (min)">
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={mensualARows(d.mensual_oe1)}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="mes" /><YAxis />
              <Tooltip /><Legend />
              <Line {...SIN_ANIM} dataKey="PRE" name={NOMBRE.PRE} stroke={COLOR.PRE} strokeWidth={3} />
              <Line {...SIN_ANIM} dataKey="POST" name={NOMBRE.POST} stroke={COLOR.POST} strokeWidth={3} />
            </LineChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Embudo de ventas (posprueba)">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={d.embudo_post} layout="vertical" margin={{ left: 30 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="etapa" width={90} />
              <Tooltip />
              <Bar {...SIN_ANIM} dataKey="cantidad" name="Oportunidades" fill={COLOR.POST} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Leads por canal digital">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={d.canales}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="canal" /><YAxis allowDecimals={false} />
              <Tooltip /><Legend />
              <Bar {...SIN_ANIM} dataKey="PRE" name={NOMBRE.PRE} fill={COLOR.PRE} radius={[4, 4, 0, 0]} />
              <Bar {...SIN_ANIM} dataKey="POST" name={NOMBRE.POST} fill={COLOR.POST} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Clasificación inteligente de leads (lead scoring)">
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie {...SIN_ANIM} data={d.clasificacion_post} dataKey="cantidad" nameKey="clasificacion" innerRadius={55} outerRadius={90} label={(e) => `${e.clasificacion}: ${e.cantidad}`}>
                {d.clasificacion_post.map((c) => <Cell key={c.clasificacion} fill={CLASIF_COLOR[c.clasificacion]} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </Card>
      </div>
    </>
  )
}
