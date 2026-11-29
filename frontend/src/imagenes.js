export const imagenPelicula = (id, ancho, alto) =>
  `https://picsum.photos/seed/${encodeURIComponent(id)}/${ancho}/${alto}`

export const fotoUsuario = (usuario) =>
  imagenPelicula(`usuario-${usuario.id}-${usuario.nombre}-${usuario.apellido}`, 240, 240)

export const ocultarSiFalla = (e) => { e.currentTarget.style.display = 'none' }
