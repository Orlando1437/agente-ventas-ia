// Datos extremos (skill break-ui). Solo en desarrollo: ?data=worst | empty | one | many
// Límites reales: leads.nombre 120, oportunidades.titulo 160, productos.nombre 120,
// leads.telefono 20, interacciones.mensaje TEXT (sin límite).

export const MODOS = ['demo', 'worst', 'empty', 'one', 'many']

export function modoActual() {
  if (!import.meta.env.DEV) return 'demo'
  const m = new URLSearchParams(window.location.search).get('data')
  return MODOS.includes(m) ? m : 'demo'
}

const lead = (o) => ({
  id: 1, codigo: 'L-0001', nombre: 'Ana Torres', telefono: '987654321', canal: 'WhatsApp', periodo: 'POST',
  estado: 'calificado', score: 60, clasificacion: 'Tibio', producto_interes: 'Laptop Lenovo IdeaPad Slim 3 Ryzen 5',
  fecha_consulta: '2026-10-20T10:15', tiempo_respuesta_min: 0.4, atendido_por: 'Agente IA', seguimientos: 1,
  seguimiento_pendiente: false, oportunidad_etapa: 'Cotización', es_demo: true, ...o,
})

const TITULO_LARGO = 'Laptop ASUS TUF Gaming F15 RTX 4050 + Monitor Samsung 27" Curvo + Teclado mecánico Redragon Kumara K552 + Mouse Logitech G203 (pedido corporativo, 12 unidades)'
const URL_LARGA = 'https://example.com/catalogo/laptops/asus-tuf-gaming-f15-rtx4050-16gb-512gb?utm_source=instagram&utm_campaign=cyber-wow-2026&ref=story-2026-10-24'

const LEADS_WORST = [
  lead({ id: 1, codigo: 'L-12840', nombre: 'Aleksandra Wiśniewska-Kowalczyk', telefono: '+51 987 654 321 x20', canal: 'Instagram', producto_interes: TITULO_LARGO.slice(0, 120), tiempo_respuesta_min: 1284.5, atendido_por: 'Agente IA + asesor', score: 100, clasificacion: 'Caliente', seguimientos: 12, seguimiento_pendiente: true, oportunidad_etapa: 'Negociación' }),
  lead({ id: 2, codigo: 'L-12841', nombre: 'Christopher Alexander Montgomery III', producto_interes: null, tiempo_respuesta_min: null, atendido_por: 'Manual (vendedor)', score: null, clasificacion: null, seguimientos: 0, oportunidad_etapa: null, periodo: 'PRE', estado: 'nuevo' }),
  lead({ id: 3, codigo: 'L-12842', nombre: 'Jo', tiempo_respuesta_min: 0.0004, score: 0, clasificacion: 'Frío', seguimientos: 1, oportunidad_etapa: 'Perdida' }),
  lead({ id: 4, codigo: 'L-12843', nombre: 'Đặng Thị Ngọc Hân', producto_interes: 'Monitor Samsung 27" Curvo', tiempo_respuesta_min: 59.99, oportunidad_etapa: 'Ganada' }),
  lead({ id: 5, codigo: 'L-12844', nombre: '王秀英', canal: 'Web', tiempo_respuesta_min: 61 }),
  lead({ id: 6, codigo: 'L-12845', nombre: 'María José de la Cruz y Fernández Hinostroza-Vallejos de Santa Ana', canal: 'Facebook', seguimientos: 1 }),
  lead({ id: 7, codigo: 'L-12846', nombre: '<script>alert(1)</script> &amp;', clasificacion: 'Caliente', score: 88 }),
  lead({ id: 8, codigo: 'L-12847', nombre: '', telefono: '', producto_interes: '', atendido_por: '' }),
  lead({ id: 9, codigo: 'L-12848', nombre: '🦊 Fox', tiempo_respuesta_min: 14403.2 }),
]

const DETALLE_WORST = {
  ...LEADS_WORST[0],
  interacciones: [
    { fecha: '2026-10-20T10:15', emisor: 'cliente', mensaje: `Hola, vi esto en su historia ${URL_LARGA}`, intencion: 'precio' },
    { fecha: '2026-10-20T10:15', emisor: 'agente', mensaje: 'Línea uno\nLínea dos con salto de línea\nLínea tres', intencion: 'precio' },
    { fecha: '2026-10-20T10:20', emisor: 'cliente', mensaje: 'Necesito cotizar para mi empresa. '.repeat(40).trim(), intencion: 'compra' },
    { fecha: '2026-10-20T10:20', emisor: 'agente', mensaje: '**Excelente** <b>elección</b> &amp; gracias', intencion: 'compra' },
  ],
  seguimientos_detalle: Array.from({ length: 12 }, (_, i) => ({
    id: i + 1, fecha_programada: `2026-10-${String(10 + i).padStart(2, '0')}T09:00`, fecha_realizada: i < 11 ? `2026-10-${String(10 + i).padStart(2, '0')}T09:01` : null,
    tipo: i % 3 ? 'Automático' : 'Manual', origen: i % 3 ? 'n8n' : 'vendedor', estado: i < 11 ? 'realizado' : 'pendiente', mensaje: '',
  })),
  oportunidades: [
    { id: 1, titulo: TITULO_LARGO, monto: 12345678.9, etapa: 'Negociación', gestionada: true },
    { id: 2, titulo: 'Mouse', monto: 0, etapa: 'Perdida', gestionada: false },
  ],
}

// La etapa "Calificado" queda vacía a propósito; "Ganada" recibe 40 tarjetas.
const OPS_WORST = [
  { id: 1, lead_id: 1, lead: 'L-12840', nombre: 'Aleksandra Wiśniewska-Kowalczyk', clasificacion: 'Caliente', score: 100, titulo: TITULO_LARGO, monto: 12345678.9, etapa: 'Negociación', gestionada: true },
  { id: 2, lead_id: 8, lead: 'L-12847', nombre: '', clasificacion: null, score: null, titulo: 'RAM', monto: 0, etapa: 'Prospecto', gestionada: false },
  { id: 3, lead_id: 5, lead: 'L-12844', nombre: '王秀英', clasificacion: 'Tibio', score: 55, titulo: 'Impresora Epson EcoTank L3250', monto: 749, etapa: 'Cotización', gestionada: true },
  ...Array.from({ length: 40 }, (_, i) => ({ id: 100 + i, lead_id: 3, lead: `L-${2000 + i}`, nombre: 'Jo', clasificacion: 'Frío', score: 20, titulo: 'Mouse Logitech G203 Lightsync', monto: 89, etapa: 'Ganada', gestionada: true })),
  { id: 4, lead_id: 9, lead: 'L-12848', nombre: '🦊 Fox', clasificacion: 'Frío', score: 10, titulo: 'Benachrichtigungseinstellungen-Bundle', monto: 1, etapa: 'Perdida', gestionada: true },
]

const PEND_WORST = LEADS_WORST.slice(0, 6).map((l, i) => ({
  id: i + 1, lead_id: l.id, lead: l.codigo, nombre: l.nombre, periodo: 'POST', canal: l.canal, tipo: 'Automático', origen: 'n8n',
  estado: 'pendiente', fecha_programada: '2026-10-25T09:00', fecha_realizada: null, mensaje: null,
}))

const muchos = Array.from({ length: 1000 }, (_, i) => lead({ id: i + 1, codigo: `L-${String(i + 1).padStart(4, '0')}`, nombre: `Cliente ${i + 1}` }))

const TABLA = {
  worst: { leads: LEADS_WORST, detalle: DETALLE_WORST, ops: OPS_WORST, pend: PEND_WORST },
  empty: { leads: [], detalle: { ...lead({ nombre: 'Jo' }), interacciones: [], seguimientos_detalle: [], oportunidades: [] }, ops: [], pend: [] },
  one: { leads: [LEADS_WORST[2]], detalle: { ...LEADS_WORST[2], interacciones: [DETALLE_WORST.interacciones[0]], seguimientos_detalle: [DETALLE_WORST.seguimientos_detalle[0]], oportunidades: [DETALLE_WORST.oportunidades[1]] }, ops: [OPS_WORST[1]], pend: [PEND_WORST[0]] },
  many: { leads: muchos, detalle: DETALLE_WORST, ops: OPS_WORST, pend: PEND_WORST },
}

/** Devuelve el dato de prueba para una ruta GET, o undefined para usar la API real. */
export function fixtureFor(path) {
  const modo = modoActual()
  if (modo === 'demo') return undefined
  const t = TABLA[modo]
  if (/^\/leads\/\d+/.test(path)) return t.detalle
  if (path.startsWith('/leads')) return t.leads
  if (path.startsWith('/oportunidades')) return t.ops
  if (path.startsWith('/seguimientos?estado=pendiente')) return t.pend
  return undefined
}
