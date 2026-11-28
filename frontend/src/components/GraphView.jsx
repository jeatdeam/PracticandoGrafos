import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import { COLOR_GENERO } from '../colores'
import Grafo3D from './Grafo3D'
import RecorridoPanel from './RecorridoPanel'
import CargandoEsfera from './CargandoEsfera'

// Mismo nombre que usa el backend para quien aún no vio películas
const SIN_GENERO = 'sin peliculas vistas'
const VACIO = { nodes: [], links: [] }

export default function GraphView({ perfilId, usuarios }) {
  const [modo, setModo] = useState('completo')
  const [subId, setSubId] = useState(perfilId)
  const [inicioId, setInicioId] = useState(perfilId)
  // Grafo que devolvió el backend y para qué se pidió ('completo' o 'sub:<id>').
  // Así nunca se dibuja el grafo de otro modo si una respuesta llega tarde.
  const [respuesta, setRespuesta] = useState({ fuente: null, datos: VACIO })
  // Recorrido BFS/DFS: pasos que devuelve el backend y cuántos se muestran
  const [pasos, setPasos] = useState(null)
  const [paso, setPaso] = useState(0)
  // Cada clic en "Restablecer vista" suma 1 y el grafo vuelve a su encuadre
  const [reinicio, setReinicio] = useState(0)
  // Pausa del movimiento y pantalla completa (para explicar el grafo)
  const [pausado, setPausado] = useState(false)
  const [completa, setCompleta] = useState(false)
  const cuerpo = useRef(null)
  // "Pantalla completa": el grafo ocupa toda la página (CSS) y, si el navegador
  // lo permite, también toda la pantalla. Esc o "Reducir" lo devuelven
  useEffect(() => {
    if (!completa) return
    const alSalir = () => !document.fullscreenElement && setCompleta(false)
    const alTecla = (e) => e.key === 'Escape' && setCompleta(false)
    document.addEventListener('fullscreenchange', alSalir)
    window.addEventListener('keydown', alTecla)
    return () => {
      document.removeEventListener('fullscreenchange', alSalir)
      window.removeEventListener('keydown', alTecla)
    }
  }, [completa])
  const alternarCompleta = () => {
    if (completa) {
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {})
      setCompleta(false)
    } else {
      setCompleta(true)
      document.documentElement.requestFullscreen?.().catch(() => {})
    }
  }
  // Género elegido en la lista de géneros ('' = todos): en el grafo completo
  // agranda su figura (la lista solo se muestra en ese modo)
  const [generoFiltro, setGeneroFiltro] = useState('')
  // El grafo 3D ya terminó de dibujarse y se ve: recién ahí arranca el recorrido
  const [grafoListo, setGrafoListo] = useState(false)

  // Red simplificada: bosque de expansión mínima (Kruskal) que devuelve el backend
  const [bosque, setBosque] = useState(null)

  const esRecorrido = modo === 'bfs' || modo === 'dfs'
  const esSub = modo === 'sub'
  const esKruskal = modo === 'kruskal'

  // BFS, DFS y Kruskal trabajan sobre el grafo completo de usuarios
  const fuente = esSub ? `sub:${subId}` : 'completo'
  // Mientras no llega el grafo de este modo se usa uno vacío (se ve la esfera
  // de carga), nunca el del modo anterior
  const datos = respuesta.fuente === fuente ? respuesta.datos : VACIO

  // En cada efecto, "vigente" pasa a false si el modo cambia antes de que
  // llegue la respuesta: así una respuesta vieja no pisa a la nueva
  useEffect(() => {
    let vigente = true
    const pedir = esSub ? api.subGrafo(subId) : api.grafo()
    pedir
      .then((d) => vigente && setRespuesta({ fuente, datos: d }))
      .catch((e) => console.error('No se pudo cargar el grafo:', e))
    return () => { vigente = false }
  }, [fuente])

  useEffect(() => {
    let vigente = true
    setPasos(null)
    setPaso(0)
    if (esRecorrido) {
      api.recorrido(modo, inicioId)
        .then((d) => vigente && setPasos(d))
        .catch((e) => console.error('No se pudo calcular el recorrido:', e))
    }
    return () => { vigente = false }
  }, [modo, inicioId])

  useEffect(() => {
    let vigente = true
    if (esKruskal) {
      api.kruskal()
        .then((d) => vigente && setBosque(d))
        .catch((e) => console.error('No se pudo calcular la red simplificada:', e))
    }
    return () => { vigente = false }
  }, [esKruskal])

  // Usuarios que recorre el BFS/DFS: el sub-grafo del usuario inicial (los de
  // su mismo género favorito). Mientras carga, null: se muestran todos.
  const miembros = useMemo(
    () => (esRecorrido && pasos ? new Set(pasos.miembros.map(String)) : null),
    [esRecorrido, pasos],
  )

  // En BFS/DFS se muestra solo la figura que se recorre: los usuarios del
  // género del inicial, las aristas entre ellos y su esfera de género.
  // Se copian los nodos para no tocar los del grafo completo.
  const datosVista = useMemo(() => {
    if (esKruskal && bosque) {
      // Kruskal usa el grafo único (género o películas en común), así que sus
      // aristas pueden unir géneros distintos: se toman del bosque, no del
      // grafo por género que se dibuja en los otros modos
      const id = (x) => (typeof x === 'object' ? x.id : x)
      const nodes = datos.nodes.map((n) => ({ id: n.id, label: n.label, tipo: n.tipo, genero: n.genero }))
      const links = [
        ...datos.links.filter((l) => l.tipo !== 'usuario').map((l) => ({ source: id(l.source), target: id(l.target), tipo: l.tipo })),
        // Cada arista del bosque lleva su peso (distancia de Jaccard) para mostrarlo en la línea
        ...bosque.aristas.map((a) => ({ source: String(a.source), target: String(a.target), tipo: 'usuario', peso: a.peso })),
      ]
      return { nodes, links }
    }
    if (!miembros) return datos
    const usuariosVista = datos.nodes.filter((n) => n.tipo === 'usuario' && miembros.has(n.id))
    const generosVista = new Set(usuariosVista.map((n) => n.genero))
    const nodes = datos.nodes
      .filter((n) => (n.tipo === 'usuario' ? miembros.has(n.id) : generosVista.has(n.genero)))
      .map((n) => ({ id: n.id, label: n.label, tipo: n.tipo, genero: n.genero }))
    const ids = new Set(nodes.map((n) => n.id))
    const id = (x) => (typeof x === 'object' ? x.id : x)
    const links = datos.links
      .filter((l) => ids.has(id(l.source)) && ids.has(id(l.target)))
      .map((l) => ({ source: id(l.source), target: id(l.target), tipo: l.tipo }))
    return { nodes, links }
  }, [datos, miembros, esKruskal, bosque])

  // Estado del grafo en el paso actual: usuarios recorridos, orden de visita,
  // nodo actual y aristas del árbol (padre -> hijo) ya recorridas
  const estado = useMemo(() => {
    if (!esRecorrido) return null
    const visitados = new Map()
    const arbol = new Set()
    ;(pasos?.pasos ?? []).slice(0, paso).forEach((p, i) => {
      visitados.set(String(p.nodo), i + 1)
      if (p.padre !== null) arbol.add(`${p.padre}-${p.nodo}`)
    })
    const actual = pasos && paso > 0 ? String(pasos.pasos[paso - 1].nodo) : null
    return { miembros: miembros ?? new Set(), visitados, arbol, actual }
  }, [esRecorrido, pasos, paso, miembros])

  const nombreInicio = usuarios.find((u) => u.id === inicioId)?.nombre ?? inicioId
  const generoInicio = usuarios.find((u) => u.id === inicioId)?.genero_favorito ?? SIN_GENERO

  const generoDe = (u) => u.genero_favorito ?? SIN_GENERO
  const generos = useMemo(() => {
    const cuenta = new Map()
    usuarios.forEach((u) => cuenta.set(generoDe(u), (cuenta.get(generoDe(u)) ?? 0) + 1))
    return [...cuenta].sort((a, b) => a[0].localeCompare(b[0]))
  }, [usuarios])

  const verSubGrafo = (id) => {
    setSubId(id)
    setModo('sub')
  }

  const totalUsuarios = datosVista.nodes.filter((n) => n.tipo === 'usuario').length
  const conexiones = datosVista.links.filter((l) => l.tipo === 'usuario').length
  const nombreDe = (id) => usuarios.find((u) => u.id === id)?.nombre ?? id

  return (
    <main className="grafo-pagina">
      <div className="grafo-cabecera">
        <div>
          <h1>Grafo de usuarios</h1>
          <p className="gris">
            {esRecorrido
              ? `Recorrido ${modo.toUpperCase()} desde ${nombreInicio} sobre su sub-grafo: la figura de ${generoInicio === SIN_GENERO ? 'quienes no vieron películas' : generoInicio}, solo los usuarios de ese género favorito. Haz clic en un usuario o elige en la lista a alguien de otro género para recorrer su figura.`
              : esKruskal
                ? 'Red simplificada con Kruskal sobre el grafo único (mismo género o al menos 3 películas en común, por eso puede unir géneros): de todas esas conexiones se dejan solo las del bosque de expansión mínima, con costo = distancia de Jaccard entre sus películas vistas (los más parecidos quedan unidos). Une a todos los usuarios de cada componente con el menor número de aristas.'
                : 'Cada género es una figura separada: al centro su esfera y alrededor los usuarios con ese género favorito, conectados entre sí. Arrastra para girar y usa la rueda para acercar. Haz clic en una figura para agrandarla; con ella agrandada, clic en un usuario para ver su sub-grafo o clic fuera para volver.'}
          </p>
        </div>
        <div className="grafo-controles">
          <div className="segmentado">
            <button className={modo === 'completo' ? 'activo' : ''} onClick={() => setModo('completo')}>Grafo completo</button>
            <button className={modo === 'sub' ? 'activo' : ''} onClick={() => setModo('sub')}>Sub-grafo</button>
            <button className={modo === 'bfs' ? 'activo' : ''} onClick={() => setModo('bfs')}>BFS</button>
            <button className={modo === 'dfs' ? 'activo' : ''} onClick={() => setModo('dfs')}>DFS</button>
            <button className={modo === 'kruskal' ? 'activo' : ''} onClick={() => setModo('kruskal')}>Red simplificada</button>
          </div>
          {/* Lista de usuarios: solo en sub-grafo (cuyo sub-grafo se muestra) y en
              BFS/DFS (usuario inicial del recorrido) */}
          {(esSub || esRecorrido) && (
            <select
              className="selector"
              value={esSub ? subId : inicioId}
              onChange={(e) => (esRecorrido ? setInicioId : verSubGrafo)(Number(e.target.value))}
              aria-label={esRecorrido ? 'Usuario inicial del recorrido' : 'Buscar el sub-grafo de un usuario'}
            >
              {usuarios.map((u) => (
                <option key={u.id} value={u.id}>
                  {esRecorrido ? 'Inicio: ' : ''}{u.id}. {u.nombre} {u.apellido}{u.id === perfilId ? ' (tú)' : ''} — {u.genero_favorito ?? 'sin películas'}
                </option>
              ))}
            </select>
          )}
          {/* Lista de géneros: solo en el grafo completo, para agrandar una figura */}
          {modo === 'completo' && (
            <select
              className="selector"
              value={generoFiltro}
              onChange={(e) => setGeneroFiltro(e.target.value)}
              aria-label="Agrandar la figura de un género"
            >
              <option value="">Todos los géneros</option>
              {generos.map(([g, n]) => (
                <option key={g} value={g}>{g === SIN_GENERO ? 'Sin películas' : g} ({n})</option>
              ))}
            </select>
          )}
        </div>
      </div>

      <div ref={cuerpo} className={`grafo-cuerpo ${esRecorrido ? 'con-panel' : ''} ${completa ? 'maximizado' : ''}`}>
        <div className="grafo-lienzo">
          <Grafo3D
            datos={datosVista}
            destacadoId={esSub ? subId : esRecorrido ? inicioId : perfilId}
            onNodeClick={esRecorrido ? setInicioId : verSubGrafo}
            interactivo
            recorrido={estado}
            onListo={setGrafoListo}
            reinicio={reinicio}
            pausado={pausado}
            enfocarGenero={modo === 'completo' ? generoFiltro : ''}
            // El grafo completo se muestra un 50% más grande (la red simplificada,
            // más extendida, en tamaño normal para que entre entera)
            escala={modo === 'completo' ? 1.5 : 1}
          />
          {/* Mientras el grafo se acomoda (invisible) se muestra la esfera de carga */}
          {!grafoListo && (
            <div className="grafo-cargando">
              <CargandoEsfera tamano={130} texto="Dibujando el grafo..." />
            </div>
          )}
          <div className="grafo-botones">
            <button className="grafo-restablecer grafo-icono" onClick={() => setPausado(!pausado)} title={pausado ? 'Reanudar' : 'Pausar'} aria-label={pausado ? 'Reanudar' : 'Pausar'}>
              {pausado ? '▶' : '❚❚'}
            </button>
            <button className="grafo-restablecer grafo-icono" onClick={() => setReinicio(reinicio + 1)} title="Restablecer vista" aria-label="Restablecer vista">
              ⟲
            </button>
            <button className="grafo-restablecer grafo-icono" onClick={alternarCompleta} title={completa ? 'Reducir' : 'Pantalla completa'} aria-label={completa ? 'Reducir' : 'Pantalla completa'}>
              {completa ? '⤡' : '⤢'}
            </button>
          </div>
          <div className="grafo-stats">
            <span><b>{totalUsuarios}</b> usuarios</span>
            <span><b>{conexiones}</b> aristas entre usuarios</span>
            {esKruskal && bosque && (
              <>
                <span>de <b>{bosque.aristas_grafo}</b> en el grafo</span>
                <span><b>{bosque.arboles}</b> {bosque.arboles === 1 ? 'árbol' : 'árboles'} = <b>{bosque.componentes_dfs}</b> {bosque.componentes_dfs === 1 ? 'componente' : 'componentes'} (DFS)</span>
                <span>costo total <b>{bosque.costo_total}</b></span>
              </>
            )}
          </div>
          {esRecorrido ? (
            <div className="leyenda">
              <span><i style={{ background: '#ffd23f' }} />Actual</span>
              <span><i style={{ background: '#e0e0e0' }} />Visitado (con su número de orden)</span>
              <span><i style={{ background: '#5a5a5a' }} />Sin visitar</span>
              <span><i style={{ background: 'radial-gradient(circle, #00f0ff 30%, transparent 32%) 0 0 / 4px 4px', width: 18, height: 4, borderRadius: 0 }} />Arista del árbol (puntos)</span>
            </div>
          ) : (
            <div className="leyenda">
              {Object.entries(COLOR_GENERO).map(([g, c]) => (
                <span key={g}><i style={{ background: c }} />{g}</span>
              ))}
            </div>
          )}
        </div>
        {esRecorrido && (
          <RecorridoPanel tipo={modo} datos={pasos} paso={paso} setPaso={setPaso} nombreDe={nombreDe} grafoListo={grafoListo} />
        )}
      </div>
    </main>
  )
}
