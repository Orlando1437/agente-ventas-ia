import { useState } from 'react'
import { Download } from 'lucide-react'
import { fmt, useApi } from '../api'
import { Card, EmptyState, ErrorState, Loading, PageHeader } from '../components'

export default function Ficha() {
  const [periodo, setPeriodo] = useState('')
  const qs = periodo ? `?periodo=${periodo}` : ''
  const { data: filas, error, loading, reload } = useApi(`/reportes/ficha${qs}`, { mantener: true })

  return (
    <>
      <PageHeader title="Ficha de registro de indicadores de gestión de ventas" subtitle="Instrumento de recolección de datos (Anexo 3), generado automáticamente desde la base de datos MySQL">
        <select aria-label="Periodo" value={periodo} onChange={(e) => setPeriodo(e.target.value)}>
          <option value="">Preprueba y posprueba</option><option value="PRE">Preprueba</option><option value="POST">Posprueba</option>
        </select>
        <a className="btn" href={`/api/reportes/ficha.csv${qs}`}><Download size={14} aria-hidden="true" />Exportar a Excel (CSV)</a>
      </PageHeader>
      {error ? <ErrorState error={error} onRetry={reload} /> : (
        <Card>
          {loading && !filas ? <Loading bloques={[360]} /> : filas.length === 0 ? (
            <EmptyState titulo="Sin registros en este periodo">Los registros aparecen cuando el sistema atiende clientes potenciales.</EmptyState>
          ) : (
            <>
              <div className="muted small" style={{ marginBottom: 8 }}>{fmt.plural(filas.length, 'registro', 'registros')}</div>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th className="num">N.°</th><th>Periodo</th><th>ID Lead</th><th>Fecha</th><th>Canal</th><th>Hora consulta</th><th>Hora respuesta</th><th className="num">Tiempo respuesta (min)</th><th className="num">N.° seguimientos</th><th>Oportunidad gestionada</th></tr></thead>
                  <tbody>{filas.map((f) => (
                    <tr key={f.n}>
                      <td className="num">{f.n}</td><td>{f.periodo}</td><td className="nowrap"><b>{f.id_lead}</b></td><td className="nowrap tabular">{f.fecha}</td><td>{f.canal}</td>
                      <td className="tabular">{f.hora_consulta}</td><td className="nowrap tabular">{f.hora_respuesta}</td>
                      <td className="num">{f.tiempo_respuesta_min === null ? 'Sin respuesta' : fmt.num(f.tiempo_respuesta_min)}</td>
                      <td className="num">{f.n_seguimientos}</td><td className="nowrap">{f.oportunidad_gestionada}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </>
          )}
        </Card>
      )}
    </>
  )
}
