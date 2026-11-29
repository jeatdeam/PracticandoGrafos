from grafo import ARISTA_USUARIO, ARISTA_VISTA, TIPO_PELICULA, TIPO_USUARIO, nodo_pelicula, nodo_usuario


def vecinos(grafo, u, tipo_arista=None):
    return sorted(
        grafo.vecinos(u, tipo_arista),
        key=lambda v: (grafo.nodos[v]["tipo"], grafo.nodos[v]["id"]),
    )


def nuevos_visitados(grafo):
    return {nodo: False for nodo in grafo.adyacencia}


# Función BFS
def bfs(grafo, s, tipo_arista=None, max_nivel=None, visited=None, pasos=None, componente=1):
    if visited is None:
        visited = nuevos_visitados(grafo)
    path = {s: None}
    nivel = {s: 0}
    queue = [s]
    visited[s] = True

    while queue:
        u = queue.pop(0)
        if max_nivel is None or nivel[u] < max_nivel:
            for v in vecinos(grafo, u, tipo_arista):
                if not visited[v]:
                    visited[v] = True
                    path[v] = u
                    nivel[v] = nivel[u] + 1
                    queue.append(v)
        if pasos is not None:
            pasos.append({"nodo": u, "padre": path[u], "componente": componente, "estructura": list(queue)})

    return path, nivel


def reconstruir_camino(path, destino):
    if destino not in path:
        return []
    camino = []
    nodo = destino
    while nodo is not None:
        camino.append(nodo)
        nodo = path[nodo]
    camino.reverse()
    return camino


def camino_entre_usuarios(grafo, id_origen, id_destino):
    path, _ = bfs(grafo, nodo_usuario(id_origen), ARISTA_USUARIO)
    return reconstruir_camino(path, nodo_usuario(id_destino))


# Candidatas del BFS
def candidatos_bfs(grafo, id_usuario):
    path, nivel = bfs(grafo, nodo_usuario(id_usuario), ARISTA_VISTA, max_nivel=3)

    candidatas = []
    for nodo in path:
        if nivel[nodo] != 3:
            continue
        usuarios = sorted(
            grafo.nodos[v]["id"]
            for v in grafo.adyacencia[nodo]
            if nivel.get(v) == 2
        )
        candidatas.append({
            "movie_id": grafo.nodos[nodo]["id"],
            "usuarios": usuarios,
            "camino": reconstruir_camino(path, nodo),
        })

    candidatas.sort(key=lambda c: (-len(c["usuarios"]), c["movie_id"]))
    return candidatas


# Puntaje del BFS
def puntuar_bfs(grafo, id_usuario):
    u = nodo_usuario(id_usuario)
    vistas_u = set(grafo.vecinos(u, ARISTA_VISTA))
    genero_u = grafo.nodos[u]["genero"]

    comunes = {}
    recomendaciones = []
    for c in candidatos_bfs(grafo, id_usuario):
        puntaje = 0
        for id_v in c["usuarios"]:
            v = nodo_usuario(id_v)
            if v not in comunes:
                comunes[v] = len(vistas_u & set(grafo.vecinos(v, ARISTA_VISTA)))
            puntaje += comunes[v]
        recomendaciones.append({
            "movie_id": c["movie_id"],
            "origen": "bfs",
            "puntaje": puntaje,
            "usuarios": c["usuarios"],
            "camino": c["camino"],
        })

    def es_otro_genero(r):
        return grafo.nodos[nodo_pelicula(r["movie_id"])]["genero"] != genero_u

    recomendaciones.sort(key=lambda r: (-r["puntaje"], es_otro_genero(r), r["movie_id"]))
    return recomendaciones


def recomendar_bfs(grafo, id_usuario, n=5):
    recomendaciones = puntuar_bfs(grafo, id_usuario)[:n]

    if len(recomendaciones) < n:
        elegidas = {r["movie_id"] for r in recomendaciones}
        recomendaciones += recomendar_populares(grafo, id_usuario, n - len(recomendaciones), excluir=elegidas)

    return recomendaciones


def ranking_generos(grafo, id_usuario):
    u = nodo_usuario(id_usuario)
    conteo = {}
    for p in grafo.vecinos(u, ARISTA_VISTA):
        genero = grafo.nodos[p]["genero"]
        conteo[genero] = conteo.get(genero, 0) + 1
    favorito = grafo.nodos[u]["genero"]
    resto = sorted((g for g in conteo if g != favorito), key=lambda g: (-conteo[g], g))
    return ([favorito] if favorito in conteo else []) + resto


# Recomendación por géneros
def recomendar_por_generos(grafo, id_usuario, n=5, del_favorito=3):
    generos = ranking_generos(grafo, id_usuario)
    if not generos:
        return recomendar_populares(grafo, id_usuario, n)

    favorito, siguientes = generos[0], generos[1:] or generos[:1]
    plan = [favorito] * min(del_favorito, n)
    plan += [siguientes[i % len(siguientes)] for i in range(n - len(plan))]

    candidatas = puntuar_bfs(grafo, id_usuario)
    elegidas = set()
    recomendaciones = []

    def genero_de(r):
        return grafo.nodos[nodo_pelicula(r["movie_id"])]["genero"]

    for genero in plan:
        r = next((c for c in candidatas if c["movie_id"] not in elegidas and genero_de(c) == genero), None)
        if r is None:
            populares = recomendar_populares(grafo, id_usuario, 1, excluir=elegidas, genero=genero)
            r = populares[0] if populares else None
        if r is not None:
            elegidas.add(r["movie_id"])
            recomendaciones.append(r)

    for c in candidatas:
        if len(recomendaciones) >= n:
            break
        if c["movie_id"] not in elegidas:
            elegidas.add(c["movie_id"])
            recomendaciones.append(c)
    if len(recomendaciones) < n:
        recomendaciones += recomendar_populares(grafo, id_usuario, n - len(recomendaciones), excluir=elegidas)

    return recomendaciones


def popularidad(grafo, p):
    return len(grafo.adyacencia[p])


def recomendar_populares(grafo, id_usuario, n=5, excluir=(), genero=None):
    vistas_u = set(grafo.vecinos(nodo_usuario(id_usuario), ARISTA_VISTA))
    excluir = {nodo_pelicula(m) for m in excluir}
    populares = [
        p for p, atributos in grafo.nodos.items()
        if atributos["tipo"] == TIPO_PELICULA and p not in vistas_u and p not in excluir
        and (genero is None or atributos["genero"] == genero)
    ]
    populares.sort(key=lambda p: (-popularidad(grafo, p), grafo.nodos[p]["id"]))
    return [
        {
            "movie_id": grafo.nodos[p]["id"],
            "origen": "popularidad",
            "puntaje": popularidad(grafo, p),
            "usuarios": [],
            "camino": [],
        }
        for p in populares[:n]
    ]


def valores_de(grafo, p, atributo):
    valor = grafo.nodos[p].get(atributo)
    if valor is None:
        return []
    return list(valor) if isinstance(valor, (list, tuple)) else [valor]


def favorito_por_atributo(grafo, id_usuario, atributo):
    conteo = {}
    for p in grafo.vecinos(nodo_usuario(id_usuario), ARISTA_VISTA):
        for valor in valores_de(grafo, p, atributo):
            conteo[valor] = conteo.get(valor, 0) + 1
    if not conteo:
        return None, 0
    valor = min(conteo, key=lambda v: (-conteo[v], v))
    return valor, conteo[valor]


# Recomendación por director y actor
def recomendar_por_atributo(grafo, id_usuario, atributo, n=5):
    if atributo not in ("director", "actores"):
        raise ValueError('El atributo debe ser "director" o "actores"')
    favorito, cantidad = favorito_por_atributo(grafo, id_usuario, atributo)
    if favorito is None:
        return {"favorito": None, "vistas_del_favorito": 0, "recomendaciones": []}

    vistas_u = set(grafo.vecinos(nodo_usuario(id_usuario), ARISTA_VISTA))
    candidatas = [
        p for p, atributos in grafo.nodos.items()
        if atributos["tipo"] == TIPO_PELICULA and p not in vistas_u
        and favorito in valores_de(grafo, p, atributo)
    ]
    candidatas.sort(key=lambda p: (-popularidad(grafo, p), grafo.nodos[p]["id"]))
    origen = "director" if atributo == "director" else "actor"
    return {
        "favorito": favorito,
        "vistas_del_favorito": cantidad,
        "recomendaciones": [
            {
                "movie_id": grafo.nodos[p]["id"],
                "origen": origen,
                "puntaje": popularidad(grafo, p),
                "usuarios": [],
                "camino": [],
            }
            for p in candidatas[:n]
        ],
    }


# Función DFS
def dfs(grafo, s, tipo_arista=None, visited=None, pasos=None, componente=1):
    if visited is None:
        visited = nuevos_visitados(grafo)
    path = {s: None}
    llamadas = []

    def _dfs(u):
        visited[u] = True
        llamadas.append(u)
        if pasos is not None:
            pasos.append({"nodo": u, "padre": path[u], "componente": componente, "estructura": list(llamadas)})
        for v in vecinos(grafo, u, tipo_arista):
            if not visited[v]:
                path[v] = u
                _dfs(v)
        llamadas.pop()

    _dfs(s)
    return path


def nodos_usuario(grafo):
    return sorted(
        (n for n, atributos in grafo.nodos.items() if atributos["tipo"] == TIPO_USUARIO),
        key=lambda n: grafo.nodos[n]["id"],
    )


# Componentes conexas
def componentes_usuarios(grafo):
    visited = nuevos_visitados(grafo)
    componentes = []
    for s in nodos_usuario(grafo):
        if not visited[s]:
            path = dfs(grafo, s, ARISTA_USUARIO, visited)
            componentes.append(sorted(grafo.nodos[n]["id"] for n in path))
    componentes.sort(key=lambda c: (-len(c), c[0]))
    return {
        "componentes": componentes,
        "aislados": sorted(c[0] for c in componentes if len(c) == 1),
    }


def resumen_componentes(grafo):
    usuarios = componentes_usuarios(grafo)
    peliculas_sin_vistas = sum(
        1 for n, atributos in grafo.nodos.items()
        if atributos["tipo"] == TIPO_PELICULA and not grafo.adyacencia[n]
    )
    return {
        "componentes": len(usuarios["componentes"]),
        "mayor": len(usuarios["componentes"][0]) if usuarios["componentes"] else 0,
        "aislados": len(usuarios["aislados"]),
        "peliculas_sin_vistas": peliculas_sin_vistas,
    }


# Recorrido paso a paso
def recorrido_pasos(grafo, tipo, id_inicio, todo=False):
    if tipo not in ("bfs", "dfs"):
        raise ValueError("El recorrido debe ser bfs o dfs")
    inicio = nodo_usuario(id_inicio)
    orden_inicio = [inicio] + ([n for n in nodos_usuario(grafo) if n != inicio] if todo else [])

    visited = nuevos_visitados(grafo)
    pasos = []
    componente = 0
    for s in orden_inicio:
        if visited[s]:
            continue
        componente += 1
        if tipo == "bfs":
            bfs(grafo, s, ARISTA_USUARIO, visited=visited, pasos=pasos, componente=componente)
        else:
            dfs(grafo, s, ARISTA_USUARIO, visited=visited, pasos=pasos, componente=componente)

    def id_de(n):
        return None if n is None else grafo.nodos[n]["id"]

    pasos = [
        {**p, "nodo": id_de(p["nodo"]), "padre": id_de(p["padre"]), "estructura": [id_de(n) for n in p["estructura"]]}
        for p in pasos
    ]
    return {
        "tipo": tipo,
        "inicio": id_inicio,
        "componentes": componente,
        "miembros": sorted(p["nodo"] for p in pasos),
        "pasos": pasos,
    }
