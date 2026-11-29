import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import { colorGenero } from '../colores'
import MovieCard from './MovieCard'
import MovieModal from './MovieModal'
import PerfilTarjeta from './PerfilTarjeta'

const POR_PAGINA = 40

const coincide = (p, genero, busqueda, campo) => {
  if (genero && p.genero !== genero) return false
  if (!busqueda) return true
  const texto = busqueda.toLowerCase()
  const valores = campo ? [p[campo]] : [p.titulo, p.director, p.actores]
  return valores.some((valor) => String(valor).toLowerCase().includes(texto))
}

const NOMBRE_CAMPO = { titulo: 'título', director: 'director', actores: 'actor' }

export default function Catalog({ perfilId, busqueda: { texto, campo }, onVisto, onHistorial, onConexiones }) {
  const [detalle, setDetalle] = useState(null)
  const vistas = detalle?.peliculas_vistas ?? []
  const [generos, setGeneros] = useState([])
  const [genero, setGenero] = useState('')
  const [busqueda, setBusqueda] = useState('')
  const [peliculas, setPeliculas] = useState([])
  const [total, setTotal] = useState(0)
  const [seleccion, setSeleccion] = useState(null)

  useEffect(() => {
    api.usuario(perfilId).then(setDetalle)
  }, [perfilId])

  useEffect(() => {
    const t = setTimeout(() => setBusqueda(texto.trim()), 300)
    return () => clearTimeout(t)
  }, [texto])

  useEffect(() => {
    api.peliculas({ genero, q: busqueda, campo, limite: POR_PAGINA, sinVistasDe: perfilId }).then((r) => {
      setPeliculas(r.peliculas)
      setTotal(r.total)
      setGeneros(r.generos)
    })
  }, [genero, busqueda, campo, perfilId])

  const cargarMas = async () => {
    const r = await api.peliculas({ genero, q: busqueda, campo, desde: peliculas.length, limite: POR_PAGINA, sinVistasDe: perfilId })
    setPeliculas((actuales) => [...actuales, ...r.peliculas.filter((p) => !actuales.some((a) => a.id === p.id))])
  }

  const idsVistas = useMemo(() => new Set(vistas.map((p) => p.id)), [vistas])
  const vistasFiltradas = useMemo(() => vistas.filter((p) => coincide(p, genero, busqueda, campo)), [vistas, genero, busqueda, campo])

  const ver = async (pelicula) => {
    const resultado = await api.ver(perfilId, pelicula.id)
    setDetalle(resultado.usuario)
    if (resultado.nueva) {
      setPeliculas((actuales) => actuales.filter((p) => p.id !== pelicula.id))
      setTotal((t) => Math.max(0, t - 1))
    }
    onVisto(resultado, pelicula)
  }

  return (
    <main className="catalogo">
      <div className="catalogo-cabecera">
        <h1>
          {busqueda
            ? <>Resultados para «{busqueda}»{campo && <span className="gris"> en {NOMBRE_CAMPO[campo]}</span>}</>
            : 'Explorar películas'}
        </h1>
      </div>

      <div className="chips-generos">
        <button className={genero === '' ? 'activo' : ''} onClick={() => setGenero('')}>Todos</button>
        {generos.map((g) => (
          <button
            key={g}
            className={genero === g ? 'activo' : ''}
            style={{ '--chip-color': colorGenero(g) }}
            onClick={() => setGenero(g)}
          >
            {g}
          </button>
        ))}
      </div>

      <p className="gris catalogo-total">{total} películas por ver · {vistas.length} vistas por ti</p>

      {peliculas.length === 0 ? (
        <p className="estado">No hay películas por ver que coincidan con la búsqueda.</p>
      ) : (
        <div className="catalogo-grid">
          {peliculas.map((p) => (
            <MovieCard key={p.id} pelicula={p} vista={false} onClick={setSeleccion} />
          ))}
        </div>
      )}

      {peliculas.length < total && (
        <div className="catalogo-mas">
          <button className="boton-borde" onClick={cargarMas}>Cargar más</button>
        </div>
      )}

      {detalle && (
        <section className="catalogo-vistas">
          <h2>Ya las viste <span className="fila-cantidad">{vistasFiltradas.length}</span></h2>
          <div className="catalogo-vistas-cuerpo">
            <PerfilTarjeta detalle={detalle} onHistorial={onHistorial} onConexiones={onConexiones} className="catalogo-perfil" />
            {vistasFiltradas.length > 0 ? (
              <div className="catalogo-grid">
                {vistasFiltradas.map((p) => (
                  <MovieCard key={p.id} pelicula={p} vista onClick={setSeleccion} />
                ))}
              </div>
            ) : (
              <p className="gris">
                {vistas.length ? 'Ninguna de las que viste coincide con la búsqueda.' : 'Todavía no viste ninguna película: pulsa una y dale a ▶ Ver.'}
              </p>
            )}
          </div>
        </section>
      )}

      <MovieModal
        pelicula={seleccion}
        vista={seleccion && idsVistas.has(seleccion.id)}
        onCerrar={() => setSeleccion(null)}
        onVer={ver}
      />
    </main>
  )
}
