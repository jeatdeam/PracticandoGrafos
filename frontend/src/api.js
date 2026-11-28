import { agregarVista, parametrosSesion } from './sesion'

// Todas las peticiones llevan la sesión del navegador (ver sesion.js)
async function pedir(url, opciones) {
  const sesion = parametrosSesion()
  if (sesion) url += (url.includes('?') ? '&' : '?') + sesion
  const respuesta = await fetch(url, opciones)
  if (!respuesta.ok) throw new Error(`Error ${respuesta.status} en ${url}`)
  return respuesta.json()
}

export const api = {
  usuarios: () => pedir('/api/usuarios'),
  usuario: (id) => pedir(`/api/usuarios/${id}`),
  ver: async (idUsuario, idPelicula) => {
    const resultado = await pedir(`/api/usuarios/${idUsuario}/ver/${idPelicula}`, { method: 'POST' })
    if (resultado.nueva) agregarVista(idUsuario, idPelicula)
    return resultado
  },
  peliculas: ({ genero, q, campo, desde = 0, limite = 40, sinVistasDe }) => {
    const params = new URLSearchParams({ desde, limite })
    if (sinVistasDe !== undefined && sinVistasDe !== null) params.set('sin_vistas_de', sinVistasDe)
    if (genero) params.set('genero', genero)
    if (q) params.set('q', q)
    if (q && campo) params.set('campo', campo)
    return pedir(`/api/peliculas?${params}`)
  },
  sugerencias: ({ q, campo, usuario }) => {
    const params = new URLSearchParams({ q })
    if (campo) params.set('campo', campo)
    if (usuario !== undefined && usuario !== null) params.set('usuario', usuario)
    return pedir(`/api/sugerencias?${params}`)
  },
  grafo: () => pedir('/api/grafo'),
  subGrafo: (id) => pedir(`/api/grafo/${id}`),
  conexiones: (id) => pedir(`/api/conexiones/${id}`),
  recorrido: (tipo, id) => pedir(`/api/recorrido/${tipo}/${id}`),
  kruskal: () => pedir('/api/kruskal'),
  regenerar: (cantidad) => pedir(`/api/generar?cantidad=${cantidad}`, { method: 'POST' }),
}
