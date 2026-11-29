from grafo import ARISTA_USUARIO, ARISTA_VISTA
from recorridos import nodos_usuario


# Clase Graph (UFDS)
class Graph:
    def __init__(self, vertices):
        self.V = vertices
        self.graph = []

    def addEdge(self, u, v, w):
        self.graph.append([u, v, w])

    def find(self, parent, i):
        if parent[i] == i:
            return i
        return self.find(parent, parent[i])

    def applyUnion(self, parent, rank, x, y):
        xroot = self.find(parent, x)
        yroot = self.find(parent, y)
        if rank[xroot] < rank[yroot]:
            parent[xroot] = yroot
        elif rank[xroot] > rank[yroot]:
            parent[yroot] = xroot
        else:
            parent[yroot] = xroot
            rank[xroot] += 1

    # Función Kruskal
    def kruskalMST(self):
        result = []
        i, e, tot_weight = 0, 0, 0
        self.graph = sorted(self.graph, key=lambda item: item[2])
        parent = []
        rank = []
        for node in range(self.V):
            parent.append(node)
            rank.append(0)

        while e < self.V - 1 and i < len(self.graph):
            u, v, w = self.graph[i]
            i = i + 1
            x = self.find(parent, u)
            y = self.find(parent, v)
            if x != y:
                e = e + 1
                result.append([u, v, w])
                self.applyUnion(parent, rank, x, y)

        for u, v, weight in result:
            tot_weight += weight

        return result, tot_weight


# Distancia de Jaccard
def distancia_jaccard(a, b):
    union = a | b
    if not union:
        return 1.0
    return 1 - len(a & b) / len(union)


# Bosque de expansión mínima
def bosque_expansion_minima(grafo):
    nodos = nodos_usuario(grafo)
    usuarios = [grafo.nodos[n]["id"] for n in nodos]
    indice = {id_usuario: i for i, id_usuario in enumerate(usuarios)}
    vistas = {n: set(grafo.vecinos(n, ARISTA_VISTA)) for n in nodos}

    g = Graph(len(usuarios))
    for (a, b), atributos in grafo.aristas.items():
        if atributos["tipo"] == ARISTA_USUARIO:
            g.addEdge(indice[grafo.nodos[a]["id"]], indice[grafo.nodos[b]["id"]], distancia_jaccard(vistas[a], vistas[b]))

    result, tot_weight = g.kruskalMST()
    return {
        "aristas": [{"source": usuarios[u], "target": usuarios[v], "peso": w} for u, v, w in result],
        "costo_total": tot_weight,
        "arboles": len(usuarios) - len(result),
        "aristas_grafo": len(g.graph),
    }
