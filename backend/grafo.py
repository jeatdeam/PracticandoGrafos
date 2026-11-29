PREFIJO_USUARIO = "U:"
PREFIJO_PELICULA = "P:"

TIPO_USUARIO = "usuario"
TIPO_PELICULA = "pelicula"

ARISTA_VISTA = "vista"
ARISTA_USUARIO = "usuario"

MOTIVO_GENERO = "genero"
MOTIVO_PELICULAS = "peliculas"

MIN_PELICULAS_COMUNES = 3


def nodo_usuario(id_usuario):
    return f"{PREFIJO_USUARIO}{id_usuario}"


def nodo_pelicula(movie_id):
    return f"{PREFIJO_PELICULA}{movie_id}"


def separar_actores(actores):
    if not isinstance(actores, str):
        return []
    return [a.strip() for a in actores.split(",") if a.strip()]


def clave_arista(a, b):
    return (a, b) if a <= b else (b, a)


# Clase Grafo
class Grafo:

    def __init__(self):
        self.adyacencia = {}
        self.nodos = {}
        self.aristas = {}

    def agregar_nodo(self, nodo, **atributos):
        if nodo not in self.adyacencia:
            self.adyacencia[nodo] = []
        self.nodos[nodo] = atributos

    def agregar_arista(self, a, b, **atributos):
        if a == b:
            raise ValueError("No se permiten lazos (arista de un nodo consigo mismo)")
        if a not in self.adyacencia or b not in self.adyacencia:
            raise KeyError(f"Ambos nodos deben existir antes de unirlos: {a}, {b}")
        clave = clave_arista(a, b)
        if clave in self.aristas:
            return
        self.aristas[clave] = atributos
        self.adyacencia[a].append(b)
        self.adyacencia[b].append(a)

    def arista(self, a, b):
        return self.aristas.get(clave_arista(a, b))

    def vecinos(self, nodo, tipo_arista=None):
        if tipo_arista is None:
            return list(self.adyacencia[nodo])
        return [v for v in self.adyacencia[nodo] if self.aristas[clave_arista(nodo, v)]["tipo"] == tipo_arista]

    def usuarios_conectados(self, id_usuario):
        return [
            self.nodos[v]["id"]
            for v in self.vecinos(nodo_usuario(id_usuario), ARISTA_USUARIO)
        ]

    def conteo(self):
        vertices = {TIPO_USUARIO: 0, TIPO_PELICULA: 0}
        for atributos in self.nodos.values():
            vertices[atributos["tipo"]] += 1
        aristas = {ARISTA_VISTA: 0, ARISTA_USUARIO: 0}
        for atributos in self.aristas.values():
            aristas[atributos["tipo"]] += 1
        return {
            "vertices": {**vertices, "total": len(self.nodos)},
            "aristas": {**aristas, "total": len(self.aristas)},
        }


# Motivos de conexión
def motivos_conexion(genero_1, genero_2, comunes, min_comunes=MIN_PELICULAS_COMUNES):
    motivos = []
    if genero_1 is not None and genero_1 == genero_2:
        motivos.append(MOTIVO_GENERO)
    if len(comunes) >= min_comunes:
        motivos.append(MOTIVO_PELICULAS)
    return motivos


# Construcción del grafo
def construir_grafo(peliculas, usuarios, min_comunes=MIN_PELICULAS_COMUNES):
    if min_comunes < 1:
        raise ValueError("min_comunes debe ser al menos 1")

    grafo = Grafo()

    for p in peliculas:
        grafo.agregar_nodo(
            nodo_pelicula(p["movie_id"]),
            tipo=TIPO_PELICULA,
            id=p["movie_id"],
            titulo=p.get("titulo"),
            genero=p["genero"],
            director=p.get("director"),
            actores=separar_actores(p.get("actores")),
        )

    vistas = {}
    for id_usuario, datos in usuarios.items():
        grafo.agregar_nodo(
            nodo_usuario(id_usuario),
            tipo=TIPO_USUARIO,
            id=id_usuario,
            nombre=datos.get("nombre"),
            genero=datos.get("genero_favorito"),
        )
        vistas[id_usuario] = {m for m in datos["vistas"] if nodo_pelicula(m) in grafo.nodos}

    for id_usuario, conjunto in vistas.items():
        for movie_id in sorted(conjunto):
            grafo.agregar_arista(nodo_usuario(id_usuario), nodo_pelicula(movie_id), tipo=ARISTA_VISTA)

    ids = list(usuarios)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            u, v = ids[i], ids[j]
            comunes = sorted(vistas[u] & vistas[v])
            motivos = motivos_conexion(
                usuarios[u].get("genero_favorito"),
                usuarios[v].get("genero_favorito"),
                comunes,
                min_comunes,
            )
            if motivos:
                grafo.agregar_arista(
                    nodo_usuario(u), nodo_usuario(v),
                    tipo=ARISTA_USUARIO, motivos=motivos, comunes=comunes,
                )

    return grafo
