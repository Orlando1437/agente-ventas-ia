import { useNavigate, useLocation } from 'react-router-dom'
import { MODOS, modoActual } from './fixtures'

const ETIQUETA = { demo: 'Demo data', worst: 'Worst case', empty: 'Empty', one: 'One', many: '1,000 rows' }

/** Selector solo para desarrollo (break-ui). Cambia el dataset en la URL y recarga la vista. */
export default function DataToggle() {
  const nav = useNavigate()
  const { pathname, search } = useLocation()
  const actual = modoActual()
  const cambiar = (m) => {
    const p = new URLSearchParams(search)
    if (m === 'demo') p.delete('data')
    else p.set('data', m)
    nav(`${pathname}${p.size ? `?${p}` : ''}`)
    window.location.reload()
  }
  return (
    <div className="dev-toggle" role="group" aria-label="Datos de prueba (solo desarrollo)">
      {MODOS.map((m) => (
        <button key={m} aria-pressed={actual === m} onClick={() => cambiar(m)}>{ETIQUETA[m]}</button>
      ))}
    </div>
  )
}
