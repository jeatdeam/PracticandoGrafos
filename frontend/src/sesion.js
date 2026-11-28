// Sesión del navegador: cantidad de usuarios, semilla y películas marcadas como vistas.
// Se guarda en sessionStorage (dura mientras la pestaña esté abierta, no necesita
// cuenta) y viaja en cada petición. Con la misma semilla, el backend genera siempre
// los mismos usuarios, así que cualquier instancia de Vercel responde igual.

const CLAVE = 'grafoflix-sesion'

function guardar(sesion) {
  try { sessionStorage.setItem(CLAVE, JSON.stringify(sesion)) } catch { /* sin almacenamiento */ }
}

export function leerSesion() {
  try { return JSON.parse(sessionStorage.getItem(CLAVE)) } catch { return null }
}

// Al generar: semilla al azar, así cada generación es distinta pero reproducible
export function nuevaSesion(cantidad) {
  const sesion = { cantidad, semilla: Math.floor(Math.random() * 1e9), vistas: [] }
  guardar(sesion)
  return sesion
}

// Al volver al menú de generar
export function borrarSesion() {
  try { sessionStorage.removeItem(CLAVE) } catch { /* sin almacenamiento */ }
}

export function agregarVista(idUsuario, idPelicula) {
  const sesion = leerSesion()
  const vista = `${idUsuario}:${idPelicula}`
  if (!sesion || sesion.vistas.includes(vista)) return
  sesion.vistas.push(vista)
  guardar(sesion)
}

// "cantidad=25&semilla=123&vistas=3:MOV_0010,..." para agregar a cada petición
export function parametrosSesion() {
  const sesion = leerSesion()
  if (!sesion) return ''
  return new URLSearchParams({ cantidad: sesion.cantidad, semilla: sesion.semilla, vistas: sesion.vistas.join(',') }).toString()
}
