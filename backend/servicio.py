import os
import re
import random
import sqlite3
import sys
from contextlib import contextmanager

import pandas as pd
from faker import Faker

# El backend es autocontenido (usuario.py y el CSV viven en backend/)
# para que Vercel los incluya al desplegar el servicio.
CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
from usuario import Usuario  # noqa: E402
from grafo import ARISTA_USUARIO, MOTIVO_GENERO, TIPO_USUARIO, Grafo, construir_grafo, nodo_usuario  # noqa: E402
from recorridos import (  # noqa: E402
    componentes_usuarios,
    recomendar_por_generos,
    recomendar_populares,
    recomendar_por_atributo,
    recorrido_pasos,
)
from mst import bosque_expansion_minima  # noqa: E402

CANTIDAD_USUARIOS = 25
MIN_USUARIOS, MAX_USUARIOS = 2, 300
CANTIDAD_PELICULAS_VISTAS = 100
PELICULAS_A_RECOMENDAR = 5
PELICULAS_POR_FILA = 10  # filas "Más de tu director", "Más de tu actor" y "Populares"
SIN_GENERO = "sin peliculas vistas"
CAMPOS_BUSQUEDA = ["titulo", "director", "actores"]
MIN_DIRECTORES_SUGERIDOS = 3  # la lista de la búsqueda siempre muestra al menos 3 directores

# En Vercel solo /tmp es escribible (y no es persistente entre instancias)
CARPETA_BD = "/tmp" if os.environ.get("VERCEL") else CARPETA
RUTA_BD = os.path.join(CARPETA_BD, "streaming.db")

datos = pd.read_csv(os.path.join(CARPETA, "peliculas_streaming_1000.csv"))
peliculas_por_id = {p["movie_id"]: p for p in datos.to_dict(orient="records")}
fake = Faker("es_ES")


def limpiar_titulo(titulo):
    return re.sub(r"\d", "", titulo).strip()


def pelicula_a_json(pelicula):
    return {
        "id": pelicula["movie_id"],
        "titulo": limpiar_titulo(pelicula["titulo"]),
        "director": pelicula["director"],
        "genero": pelicula["genero"],
        "presupuesto": int(pelicula["presupuesto_usd_m"]),
        "actores": pelicula["actores"],
        "tipo": pelicula["tipo"],
    }


# ------------------------------- Base de datos -------------------------------

@contextmanager
def conectar():
    """Abre la base, confirma los cambios al terminar y la cierra."""
    con = sqlite3.connect(RUTA_BD)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def crear_tablas():
    with conectar() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id       INTEGER PRIMARY KEY,
                nombre   TEXT NOT NULL,
                apellido TEXT NOT NULL,
                correo   TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS vistas (
                orden      INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
                movie_id   TEXT NOT NULL,
                UNIQUE (usuario_id, movie_id)
            );
            """
        )


class Project_Streaming:

    def __init__(self):
        self.usuarios_registrados = {}
        self.grafo = {}            # vista de usuarios: id -> [ids conectados]
        self.grafo_completo = None  # grafo único (usuarios + películas), ver grafo.py
        # Vista por género (solo para dibujar y recorrer): usuarios unidos solo si
        # comparten género favorito, así cada género queda como una figura aparte
        self.grafo_genero = None    # Grafo con nodos de usuario y aristas de mismo género
        self.vecinos_genero = {}    # id -> [ids del mismo género favorito]
        self.recomendaciones = {}
        self.filas_extra = {}       # id -> filas por director, actor y popularidad
        # Sesión del navegador (cantidad, semilla, vistas agregadas) con la que se
        # construyó el estado actual; None = modo local, estado guardado en SQLite
        self.sesion = None
        crear_tablas()

    def iniciar(self):
        """Carga los usuarios guardados. Si la base está vacía, el frontend
        pregunta cuántos generar."""
        self.cargar()

    def generar(self, cantidad=CANTIDAD_USUARIOS, semilla=None):
        if semilla is not None:
            random.seed(semilla)
            Faker.seed(semilla)
        self.generar_usuarios(cantidad)
        self.asignar_peliculas()
        self.guardar()
        self.actualizar()
        self.sesion = None  # modo local: el estado vuelve a ser el de la base

    def asegurar_sesion(self, cantidad, semilla, vistas):
        """Deja el estado igual a la sesión que envía el navegador.

        En Vercel hay varias copias (instancias) del backend que no comparten
        memoria ni base de datos. Por eso el navegador guarda su sesión
        (cantidad de usuarios, semilla y las películas que marcó como vistas) y
        la envía en cada petición. Con la misma semilla, random genera siempre
        los mismos usuarios y vistas, así que cualquier instancia reconstruye
        exactamente el mismo grafo.

        vistas: lista de (id_usuario, movie_id) en el orden en que se marcaron.
        Si es la misma sesión y solo hay vistas nuevas al final, se agregan
        esas; si cambió la cantidad o la semilla, se genera todo de nuevo.
        """
        if self.sesion is not None and self.sesion[:2] == (cantidad, semilla) \
                and vistas[:len(self.sesion[2])] == self.sesion[2]:
            nuevas = vistas[len(self.sesion[2]):]
            if not nuevas:
                return  # ya está construida
        else:
            random.seed(semilla)
            Faker.seed(semilla)
            self.generar_usuarios(cantidad)
            self.asignar_peliculas()
            nuevas = vistas

        for id_usuario, movie_id in nuevas:
            if id_usuario in self.usuarios_registrados and movie_id in peliculas_por_id:
                self.usuarios_registrados[id_usuario].ver_pelicula(peliculas_por_id[movie_id])
        self.actualizar()
        self.sesion = (cantidad, semilla, list(vistas))

    def actualizar(self):
        """Recalcula géneros favoritos, grafo y recomendaciones."""
        for usuario in self.usuarios_registrados.values():
            usuario.obtener_generos_vistos()
        self.generar_grafo()
        self.generar_recomendaciones()

    def generar_usuarios(self, cantidad):
        self.usuarios_registrados = {}
        for indice in range(cantidad):
            self.usuarios_registrados[indice] = Usuario(
                fake.first_name(), fake.last_name(), fake.email(), indice
            )

    def asignar_peliculas(self):
        for usuario in self.usuarios_registrados.values():
            for _ in range(random.randint(0, CANTIDAD_PELICULAS_VISTAS)):
                posicion_random = random.randint(0, len(datos) - 1)
                usuario.ver_pelicula(datos.iloc[posicion_random].to_dict())

    def guardar(self):
        with conectar() as con:
            con.execute("DELETE FROM vistas")
            con.execute("DELETE FROM usuarios")
            con.execute("DELETE FROM sqlite_sequence WHERE name = 'vistas'")
            for id_usuario, u in self.usuarios_registrados.items():
                con.execute(
                    "INSERT INTO usuarios (id, nombre, apellido, correo) VALUES (?, ?, ?, ?)",
                    (id_usuario, u.nombre, u.apellido, u.correo),
                )
                con.executemany(
                    "INSERT INTO vistas (usuario_id, movie_id) VALUES (?, ?)",
                    [(id_usuario, p["movie_id"]) for p in u.get_peliculasVistas()],
                )

    def cargar(self):
        with conectar() as con:
            filas = con.execute("SELECT id, nombre, apellido, correo FROM usuarios ORDER BY id").fetchall()
            vistas = con.execute("SELECT usuario_id, movie_id FROM vistas ORDER BY orden").fetchall()

        if not filas:
            return False

        self.usuarios_registrados = {
            id_usuario: Usuario(nombre, apellido, correo, id_usuario)
            for id_usuario, nombre, apellido, correo in filas
        }
        for id_usuario, movie_id in vistas:
            if movie_id in peliculas_por_id:
                self.usuarios_registrados[id_usuario].ver_pelicula(peliculas_por_id[movie_id])

        self.actualizar()
        return True

    def ver_pelicula(self, id_usuario, movie_id):
        """Registra que el usuario vio la película, la guarda en la base y actualiza el grafo."""
        usuario = self.usuarios_registrados[id_usuario]
        genero_anterior = usuario.get_generoFav()
        cantidad_antes = len(usuario.get_peliculasVistas())

        usuario.ver_pelicula(peliculas_por_id[movie_id])
        nueva = len(usuario.get_peliculasVistas()) > cantidad_antes

        if nueva:
            if self.sesion is None:
                # Modo local: se guarda en la base
                with conectar() as con:
                    con.execute(
                        "INSERT OR IGNORE INTO vistas (usuario_id, movie_id) VALUES (?, ?)",
                        (id_usuario, movie_id),
                    )
            else:
                # Modo sesión: el navegador agregará esta vista a su sesión
                self.sesion[2].append((id_usuario, movie_id))
            self.actualizar()

        return {
            "nueva": nueva,
            "genero_anterior": genero_anterior,
            "usuario": self.detalle_usuario(id_usuario),
        }

    def generar_grafo(self):
        """Construye el grafo único (usuarios + 1500 películas). Dos usuarios se
        conectan si comparten género favorito válido o películas vistas."""
        usuarios = {
            id_usuario: {
                "nombre": u.nombre,
                "genero_favorito": u.get_generoFav(),
                "vistas": [p["movie_id"] for p in u.get_peliculasVistas()],
            }
            for id_usuario, u in self.usuarios_registrados.items()
        }
        self.grafo_completo = construir_grafo(peliculas_por_id.values(), usuarios)
        # Vista filtrada del mismo grafo: solo aristas usuario-usuario
        self.grafo = {u: self.grafo_completo.usuarios_conectados(u) for u in self.usuarios_registrados}
        self.generar_grafo_genero()

    def generar_grafo_genero(self):
        """Vista por género del grafo único: los mismos usuarios, pero solo las
        aristas usuario-usuario que tienen el motivo "genero". Es la que se dibuja
        (grafo completo y sub-grafo) y la que recorren BFS y DFS en la animación,
        para que cada género sea una figura separada. Las recomendaciones y
        Kruskal siguen usando el grafo único completo."""
        self.grafo_genero = Grafo()
        for u in self.usuarios_registrados:
            self.grafo_genero.agregar_nodo(nodo_usuario(u), tipo=TIPO_USUARIO, id=u)
        for u in self.usuarios_registrados:
            for v in self.grafo[u]:
                arista = self.conexion(u, v)
                if u < v and MOTIVO_GENERO in arista["motivos"]:
                    self.grafo_genero.agregar_arista(nodo_usuario(u), nodo_usuario(v), **arista)
        self.vecinos_genero = {u: self.grafo_genero.usuarios_conectados(u) for u in self.usuarios_registrados}

    def conexion(self, id_1, id_2):
        """Motivos y películas comunes de la arista usuario-usuario."""
        return self.grafo_completo.arista(nodo_usuario(id_1), nodo_usuario(id_2))

    def resumen(self):
        """Conteo verificable de vértices y aristas del grafo construido."""
        if self.grafo_completo is None:  # base vacía: aún no se generó nada
            self.generar_grafo()
        return self.grafo_completo.conteo()

    def generar_recomendaciones(self):
        """Descarta las recomendaciones guardadas: el grafo cambió. Se vuelven a
        calcular con BFS solo cuando se pide un perfil (recomendaciones_de)."""
        self.recomendaciones = {}
        self.filas_extra = {}

    def recomendaciones_de(self, id_usuario):
        """Recomendaciones del usuario con BFS, repartidas por sus géneros:
        3 del favorito y el resto de los que más vio después
        (recorridos.recomendar_por_generos)."""
        if id_usuario not in self.recomendaciones:
            self.recomendaciones[id_usuario] = recomendar_por_generos(
                self.grafo_completo, id_usuario, PELICULAS_A_RECOMENDAR
            )
        return self.recomendaciones[id_usuario]

    def filas_extra_de(self, id_usuario):
        """Recomendaciones por director favorito, actor favorito y popularidad
        (recorridos.recomendar_por_atributo y recomendar_populares). Se guardan
        hasta que el grafo cambie, igual que las del BFS."""
        if id_usuario not in self.filas_extra:
            por_director = recomendar_por_atributo(self.grafo_completo, id_usuario, "director", PELICULAS_POR_FILA)
            por_actor = recomendar_por_atributo(self.grafo_completo, id_usuario, "actores", PELICULAS_POR_FILA)
            self.filas_extra[id_usuario] = {
                "por_director": {
                    "nombre": por_director["favorito"],
                    "vistas": por_director["vistas_del_favorito"],
                    "peliculas": [self.recomendacion_a_json(r) for r in por_director["recomendaciones"]],
                },
                "por_actor": {
                    "nombre": por_actor["favorito"],
                    "vistas": por_actor["vistas_del_favorito"],
                    "peliculas": [self.recomendacion_a_json(r) for r in por_actor["recomendaciones"]],
                },
                "populares": [
                    self.recomendacion_a_json(r)
                    for r in recomendar_populares(self.grafo_completo, id_usuario, PELICULAS_POR_FILA)
                ],
            }
        return self.filas_extra[id_usuario]

    def recomendacion_a_json(self, recomendacion):
        """Película recomendada + por qué: origen, puntaje y el camino del BFS
        (usuario -> película en común -> otro usuario -> película)."""
        explicacion = None
        if recomendacion["origen"] == "bfs":
            _, pelicula_comun, vecino, _ = recomendacion["camino"]
            explicacion = {
                "pelicula": pelicula_a_json(peliculas_por_id[self.grafo_completo.nodos[pelicula_comun]["id"]])["titulo"],
                "usuario": self.grafo_completo.nodos[vecino]["nombre"],
            }
        return {
            **pelicula_a_json(peliculas_por_id[recomendacion["movie_id"]]),
            "origen": recomendacion["origen"],
            "puntaje": recomendacion["puntaje"],
            "usuarios_que_la_vieron": len(recomendacion["usuarios"]),
            "explicacion": explicacion,
        }

    # ------------------------- Serialización para la API -------------------------

    def catalogo(self, genero=None, busqueda=None, desde=0, limite=40, sin_vistas_de=None, campo=None):
        """Página del catálogo. Con sin_vistas_de (id de usuario) se quitan las
        películas que ese usuario ya vio (en Explorar pasan a "Ya las viste").
        campo limita la búsqueda a "titulo", "director" o "actores" (None = los tres)."""
        filtradas = datos
        if sin_vistas_de in self.usuarios_registrados:
            vistas = {p["movie_id"] for p in self.usuarios_registrados[sin_vistas_de].get_peliculasVistas()}
            filtradas = filtradas[~filtradas["movie_id"].isin(vistas)]
        if genero:
            filtradas = filtradas[filtradas["genero"] == genero]
        if busqueda:
            texto = busqueda.lower()
            columnas = [campo] if campo in CAMPOS_BUSQUEDA else CAMPOS_BUSQUEDA
            coincide = False
            for columna in columnas:
                coincide = coincide | filtradas[columna].str.lower().str.contains(texto, regex=False)
            filtradas = filtradas[coincide]
        pagina = filtradas.iloc[desde: desde + limite].to_dict(orient="records")
        return {
            "total": len(filtradas),
            "generos": sorted(datos["genero"].unique().tolist()),
            "peliculas": [pelicula_a_json(p) for p in pagina],
        }

    def sugerencias(self, texto="", campo=None, id_usuario=None, limite=8):
        """Sugerencias para la lista desplegable de la búsqueda.

        Cada una: {"texto", "campo", "recomendado"}. Se ordenan primero las que
        empiezan con el texto, luego por cuántas películas de ese director/actor
        vio el usuario y luego alfabéticamente. Si coinciden menos de 3
        directores (y se busca en todo o en director), se completa con los
        directores que más vio el usuario, marcados como recomendados.
        """
        texto = (texto or "").strip().lower()
        usuario = self.usuarios_registrados.get(id_usuario)
        vistas = usuario.get_peliculasVistas() if usuario else []

        conteo = {"director": {}, "actores": {}}
        for p in vistas:
            conteo["director"][p["director"]] = conteo["director"].get(p["director"], 0) + 1
            for actor in p["actores"].split(", "):
                conteo["actores"][actor] = conteo["actores"].get(actor, 0) + 1

        def ordenar(valores, cuenta):
            return sorted(valores, key=lambda v: (not v.lower().startswith(texto), -cuenta.get(v, 0), v))

        def coincidentes(columna):
            if columna == "actores":
                valores = set(datos["actores"].str.split(", ").explode())
            elif columna == "titulo":
                valores = {limpiar_titulo(t) for t in datos["titulo"]}
            else:
                valores = set(datos[columna])
            return [v for v in valores if texto in v.lower()]

        resultado = []
        if campo in (None, "", "director"):
            directores = ordenar(coincidentes("director"), conteo["director"])
            tope = limite if campo == "director" else MIN_DIRECTORES_SUGERIDOS
            resultado += [{"texto": d, "campo": "director", "recomendado": False} for d in directores[:tope]]
            if len(resultado) < MIN_DIRECTORES_SUGERIDOS:
                # Completa con los directores que más vio (o los más frecuentes del catálogo)
                frecuentes = datos["director"].value_counts().to_dict()
                elegidos = {s["texto"] for s in resultado}
                resto = sorted(
                    (d for d in frecuentes if d not in elegidos),
                    key=lambda d: (-conteo["director"].get(d, 0), -frecuentes[d], d),
                )
                resultado += [
                    {"texto": d, "campo": "director", "recomendado": True}
                    for d in resto[: MIN_DIRECTORES_SUGERIDOS - len(resultado)]
                ]
        if texto and campo in (None, "", "actores"):
            actores = ordenar(coincidentes("actores"), conteo["actores"])
            resultado += [{"texto": a, "campo": "actores", "recomendado": False} for a in actores[: 3 if not campo else limite]]
        if texto and campo in (None, "", "titulo"):
            titulos = ordenar(coincidentes("titulo"), {})
            resultado += [{"texto": t, "campo": "titulo", "recomendado": False} for t in titulos[: 3 if not campo else limite]]
        return resultado

    def usuario_a_json(self, id_usuario):
        usuario = self.usuarios_registrados[id_usuario]
        return {
            "id": id_usuario,
            "nombre": usuario.nombre,
            "apellido": usuario.apellido,
            "correo": usuario.correo,
            "genero_favorito": usuario.get_generoFav(),
            "cantidad_vistas": len(usuario.get_peliculasVistas()),
        }

    def detalle_usuario(self, id_usuario):
        usuario = self.usuarios_registrados[id_usuario]
        conteo = {}
        for p in usuario.get_peliculasVistas():
            conteo[p["genero"]] = conteo.get(p["genero"], 0) + 1
        return {
            **self.usuario_a_json(id_usuario),
            # Las más recientes primero
            "peliculas_vistas": [pelicula_a_json(p) for p in reversed(usuario.get_peliculasVistas())],
            "recomendadas": [self.recomendacion_a_json(r) for r in self.recomendaciones_de(id_usuario)],
            **self.filas_extra_de(id_usuario),
            "generos": dict(sorted(conteo.items(), key=lambda x: -x[1])),
            "conexiones": [
                {
                    **self.usuario_a_json(v),
                    "motivos": self.conexion(id_usuario, v)["motivos"],
                    "peliculas_comunes": len(self.conexion(id_usuario, v)["comunes"]),
                }
                for v in self.grafo[id_usuario]
            ],
        }

    def grafo_json(self, nodos_usuario=None, vecinos=None):
        """Vista por género para el frontend: usuarios unidos solo si comparten
        género favorito, así cada género queda como una figura separada. Los
        nodos "g:<género>" son el centro de cada figura (agrupadores visuales, no
        vértices del grafo). Si se pasa una lista de nodos, devuelve solo ese
        sub-grafo. vecinos (id -> ids) elige qué aristas dibujar; por defecto,
        las de mismo género."""
        ids = list(self.usuarios_registrados) if nodos_usuario is None else nodos_usuario
        vecinos = self.vecinos_genero if vecinos is None else vecinos
        nodos, aristas, agregadas, generos = [], [], set(), set()

        for u in ids:
            usuario = self.usuarios_registrados[u]
            genero = usuario.genero_preferido or SIN_GENERO
            generos.add(genero)
            nodos.append({"id": str(u), "label": f"{usuario.nombre}-{u}", "tipo": "usuario", "genero": genero})
            aristas.append({"source": f"g:{genero}", "target": str(u), "tipo": "genero"})

            for v in vecinos.get(u, []):
                if v in ids and (u, v) not in agregadas:
                    arista = self.conexion(u, v)
                    aristas.append({
                        "source": str(u), "target": str(v), "tipo": ARISTA_USUARIO,
                        "motivos": arista["motivos"], "comunes": len(arista["comunes"]),
                    })
                    agregadas.add((u, v))
                    agregadas.add((v, u))

        for genero in generos:
            nodos.append({"id": f"g:{genero}", "label": genero, "tipo": "genero", "genero": genero})

        return {"nodes": nodos, "links": aristas}

    def sub_grafo_json(self, id_usuario):
        """El usuario, su género favorito y sus colegas de ese mismo género."""
        return self.grafo_json([id_usuario] + self.vecinos_genero[id_usuario])

    def conexiones_json(self, id_usuario):
        """Sub-grafo de todas las conexiones del usuario en el grafo único (por
        género o por películas en común): él en el centro, unido a cada vecino."""
        conectados = self.grafo[id_usuario]
        vecinos = {id_usuario: conectados, **{v: [id_usuario] for v in conectados}}
        return self.grafo_json([id_usuario] + conectados, vecinos)

    def kruskal(self):
        """Red simplificada: bosque de expansión mínima (Kruskal + UFDS, mst.py)
        de la vista de usuarios, junto con las componentes que da DFS para
        comprobar que coinciden con el número de árboles."""
        if self.grafo_completo is None:  # base vacía: aún no se generó nada
            self.generar_grafo()
        bosque = bosque_expansion_minima(self.grafo_completo)
        componentes = componentes_usuarios(self.grafo_completo)
        return {
            "aristas": [{**a, "peso": round(a["peso"], 4)} for a in bosque["aristas"]],
            "costo_total": round(bosque["costo_total"], 4),
            "arboles": bosque["arboles"],
            "aristas_grafo": bosque["aristas_grafo"],
            "componentes_dfs": len(componentes["componentes"]),
        }

    def recorrido(self, tipo, inicio, todo=False):
        """Pasos de un BFS o DFS para la animación paso a paso, sobre la vista por
        género: recorre el sub-grafo (la figura del género) del usuario inicial,
        no todo el grafo. Usa los algoritmos de recorridos.py."""
        if self.grafo_genero is None:  # base vacía: aún no se generó nada
            self.generar_grafo()
        datos = recorrido_pasos(self.grafo_genero, tipo, inicio, todo)
        datos["genero"] = self.usuarios_registrados[inicio].genero_preferido or SIN_GENERO
        return datos

    def matriz_adyacencia(self):
        nodos = sorted(self.grafo)
        return {
            "nodos": [self.usuarios_registrados[n].nombre for n in nodos],
            "matriz": [[1 if j in self.grafo[i] else 0 for j in nodos] for i in nodos],
        }
