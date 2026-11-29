
const CLAVE = 'grafoflix-sesion'

function guardar(sesion) {
  try { sessionStorage.setItem(CLAVE, JSON.stringify(sesion)) } catch { }
}

export function leerSesion() {
  try { return JSON.parse(sessionStorage.getItem(CLAVE)) } catch { return null }
}

export function nuevaSesion(cantidad) {
  const sesion = { cantidad, semilla: Math.floor(Math.random() * 1e9), vistas: [] }
  guardar(sesion)
  return sesion
}

export function borrarSesion() {
  try { sessionStorage.removeItem(CLAVE) } catch { }
}

export function agregarVista(idUsuario, idPelicula) {
  const sesion = leerSesion()
  const vista = `${idUsuario}:${idPelicula}`
  if (!sesion || sesion.vistas.includes(vista)) return
  sesion.vistas.push(vista)
  guardar(sesion)
}

export function parametrosSesion() {
  const sesion = leerSesion()
  if (!sesion) return ''
  return new URLSearchParams({ cantidad: sesion.cantidad, semilla: sesion.semilla, vistas: sesion.vistas.join(',') }).toString()
}
