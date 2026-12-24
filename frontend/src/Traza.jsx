import { ChevronRight, ExternalLink } from 'lucide-react'
import { fmt, N8N_URL } from './api'

/** Desglose de cómo el agente produjo una respuesta: entrada, reglas, prompt, modelo y guardado. */
export default function Traza({ meta, msTotal }) {
  if (!meta?.traza) return null
  const porN8n = meta.via === 'n8n'
  const urlEjecucion = porN8n && meta.n8n_ejecucion ? `${N8N_URL}/workflow/${meta.n8n_flujo}/executions/${meta.n8n_ejecucion}` : null
  const pasos = [
    {
      paso: porN8n ? 'Entrada: webhook de n8n' : 'Entrada: API directa',
      detalle: [porN8n
        ? `Flujo «Mensaje entrante», ejecución #${meta.n8n_ejecucion}`
        : 'n8n no respondió; el chat llamó directo a la API para no interrumpir la atención'],
      enlace: urlEjecucion,
    },
    ...meta.traza,
  ]

  return (
    <details className="traza">
      <summary>
        <ChevronRight size={14} aria-hidden="true" className="traza-chevron" />
        Cómo respondió el agente · {pasos.length} pasos{msTotal ? ` · ${fmt.num(msTotal / 1000)} s en total` : ''}
      </summary>
      <ol className="traza-pasos">
        {pasos.map((p, i) => (
          <li key={i}>
            <div className="traza-titulo">
              <b>{p.paso}</b>
              {p.ms !== null && p.ms !== undefined && <span className="traza-ms">{fmt.entero(p.ms)} ms</span>}
            </div>
            {p.detalle.map((d, k) => <div key={k} className="traza-detalle">{d}</div>)}
            {p.enlace && (
              <a className="traza-link" href={p.enlace} target="_blank" rel="noreferrer">
                Ver esta ejecución en n8n<ExternalLink size={12} aria-hidden="true" />
              </a>
            )}
            {p.prompt && (
              <details className="traza-prompt">
                <summary>Ver el prompt enviado al modelo</summary>
                <pre>{p.prompt}</pre>
              </details>
            )}
          </li>
        ))}
      </ol>
    </details>
  )
}
