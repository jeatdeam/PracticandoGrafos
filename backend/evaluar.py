import contextlib
import io
import os
import random
import sys
import tempfile
from collections import Counter

from grafo import construir_grafo
from recorridos import recomendar_bfs, recomendar_por_atributo

N = 5
PROPORCION_PRUEBA = 0.2
POBLACIONES = [(25, 7), (25, 42), (100, 7), (100, 42)]
SEMILLA_SEPARACION = 2026
METODOS = ["bfs", "aleatorio", "popularidad", "genero", "director", "actor"]


# Separación 80/20
def separar_vistas(vistas, proporcion=PROPORCION_PRUEBA, semilla=SEMILLA_SEPARACION):
    rng = random.Random(semilla)
    entrenamiento, prueba = {}, {}
    for id_usuario in sorted(vistas):
        lista = list(vistas[id_usuario])
        rng.shuffle(lista)
        corte = int(proporcion * len(lista))
        prueba[id_usuario] = lista[:corte]
        entrenamiento[id_usuario] = lista[corte:]
    return entrenamiento, prueba


def genero_favorito(vistas_usuario, genero_de):
    if not vistas_usuario:
        return None
    return Counter(genero_de[m] for m in vistas_usuario).most_common(1)[0][0]


def rec_bfs(grafo, id_usuario, n=N):
    return [r["movie_id"] for r in recomendar_bfs(grafo, id_usuario, n)]


def rec_atributo(grafo, id_usuario, atributo, n=N):
    return [r["movie_id"] for r in recomendar_por_atributo(grafo, id_usuario, atributo, n)["recomendaciones"]]


def rec_aleatorio(vistas_usuario, catalogo, rng, n=N):
    vistas = set(vistas_usuario)
    no_vistas = [m for m in catalogo if m not in vistas]
    return rng.sample(no_vistas, min(n, len(no_vistas)))


def rec_popularidad(vistas_usuario, catalogo, conteo, n=N):
    vistas = set(vistas_usuario)
    candidatas = [m for m in catalogo if m not in vistas]
    candidatas.sort(key=lambda m: (-conteo.get(m, 0), m))
    return candidatas[:n]


def rec_genero(vistas_usuario, catalogo, genero_de, favorito, n=N):
    if favorito is None:
        return []
    vistas = set(vistas_usuario)
    return [m for m in catalogo if genero_de[m] == favorito and m not in vistas][:n]


# Precision y Recall
def precision_recall(recomendadas, prueba, n=N):
    aciertos = len(set(recomendadas[:n]) & set(prueba))
    return aciertos / n, aciertos / len(prueba), aciertos


# Evaluación
def evaluar(peliculas, vistas, n=N, proporcion=PROPORCION_PRUEBA, semilla=SEMILLA_SEPARACION):
    catalogo = [p["movie_id"] for p in peliculas]
    genero_de = {p["movie_id"]: p["genero"] for p in peliculas}
    entrenamiento, prueba = separar_vistas(vistas, proporcion, semilla)

    usuarios = {
        u: {"nombre": str(u), "genero_favorito": genero_favorito(entrenamiento[u], genero_de), "vistas": entrenamiento[u]}
        for u in entrenamiento
    }
    grafo = construir_grafo(peliculas, usuarios)
    conteo = Counter(m for lista in entrenamiento.values() for m in lista)
    rng = random.Random(semilla)

    sumas = {m: {"precision": 0.0, "recall": 0.0, "aciertos": 0} for m in METODOS}
    evaluados = [u for u in sorted(vistas) if prueba[u]]
    azar = 0.0
    for u in evaluados:
        listas = {
            "bfs": rec_bfs(grafo, u, n),
            "aleatorio": rec_aleatorio(entrenamiento[u], catalogo, rng, n),
            "popularidad": rec_popularidad(entrenamiento[u], catalogo, conteo, n),
            "genero": rec_genero(entrenamiento[u], catalogo, genero_de, usuarios[u]["genero_favorito"], n),
            "director": rec_atributo(grafo, u, "director", n),
            "actor": rec_atributo(grafo, u, "actores", n),
        }
        for metodo, recomendadas in listas.items():
            p, r, a = precision_recall(recomendadas, prueba[u], n)
            sumas[metodo]["precision"] += p
            sumas[metodo]["recall"] += r
            sumas[metodo]["aciertos"] += a
        azar += len(prueba[u]) / (len(catalogo) - len(entrenamiento[u]))

    total = len(evaluados)
    return {
        "usuarios_evaluados": total,
        "usuarios_sin_prueba": len(vistas) - total,
        "metodos": {
            m: {
                "precision": s["precision"] / total if total else 0.0,
                "recall": s["recall"] / total if total else 0.0,
                "aciertos": s["aciertos"],
            }
            for m, s in sumas.items()
        },
        "azar_esperado": azar / total if total else 0.0,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import servicio

    temporal = tempfile.TemporaryDirectory()
    servicio.RUTA_BD = os.path.join(temporal.name, "evaluacion.db")
    proyecto = servicio.Project_Streaming()
    peliculas = list(servicio.peliculas_por_id.values())

    print(f"N = {N}; prueba = {int(PROPORCION_PRUEBA * 100)} % de las vistas de cada usuario; semilla de separación = {SEMILLA_SEPARACION}\n")
    print("| Usuarios | Semilla | Evaluados | Método | Precision@5 | Recall@5 | Aciertos | Precision@5 esperada al azar |")
    print("|---|---|---|---|---|---|---|---|")
    for cantidad, semilla in POBLACIONES:
        with contextlib.redirect_stdout(io.StringIO()):
            proyecto.generar(cantidad, semilla)
        vistas = {u: [p["movie_id"] for p in usuario.get_peliculasVistas()]
                  for u, usuario in proyecto.usuarios_registrados.items()}
        r = evaluar(peliculas, vistas)
        for metodo in METODOS:
            m = r["metodos"][metodo]
            print(f"| {cantidad} | {semilla} | {r['usuarios_evaluados']} | {metodo} | {m['precision']:.4f} | "
                  f"{m['recall']:.4f} | {m['aciertos']} | {r['azar_esperado']:.4f} |")
    temporal.cleanup()


if __name__ == "__main__":
    main()
