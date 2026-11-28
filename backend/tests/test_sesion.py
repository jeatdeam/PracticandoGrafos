"""Sesión del navegador: cualquier instancia del backend reconstruye el mismo estado.

Simula dos instancias de Vercel con dos objetos Project_Streaming distintos que
reciben la misma sesión (cantidad, semilla, vistas). Usa bases SQLite temporales.
"""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest

CARPETA_BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CARPETA_BACKEND)

FALTAN = [m for m in ("pandas", "faker", "fastapi", "httpx") if importlib.util.find_spec(m) is None]


@unittest.skipIf(FALTAN, f"Faltan dependencias: {', '.join(FALTAN)}")
class TestSesion(unittest.TestCase):

    def setUp(self):
        import servicio
        self.servicio = servicio
        self.temporal = tempfile.TemporaryDirectory()
        self.ruta_original = servicio.RUTA_BD
        servicio.RUTA_BD = os.path.join(self.temporal.name, "sesion.db")

    def tearDown(self):
        self.servicio.RUTA_BD = self.ruta_original
        self.temporal.cleanup()

    def instancia(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.servicio.Project_Streaming()

    def estado(self, p):
        return {
            "usuarios": [p.usuario_a_json(u) for u in p.usuarios_registrados],
            "aristas": p.resumen()["aristas"],
            "conexiones": {u: sorted(p.grafo[u]) for u in p.usuarios_registrados},
            "recomendadas": [r["id"] for r in p.detalle_usuario(0)["recomendadas"]],
            "kruskal": p.kruskal(),
        }

    def asegurar(self, p, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            p.asegurar_sesion(*args)

    def test_dos_instancias_con_la_misma_sesion_responden_igual(self):
        a, b = self.instancia(), self.instancia()
        self.asegurar(a, 12, 2026, [])
        self.asegurar(b, 12, 2026, [])
        self.assertEqual(self.estado(a), self.estado(b))
        self.assertEqual(len(a.usuarios_registrados), 12)

    def test_otra_semilla_da_otros_usuarios(self):
        a, b = self.instancia(), self.instancia()
        self.asegurar(a, 12, 1, [])
        self.asegurar(b, 12, 2, [])
        self.assertNotEqual(self.estado(a)["usuarios"], self.estado(b)["usuarios"])

    def test_vista_marcada_en_una_instancia_se_ve_en_la_otra(self):
        a, b = self.instancia(), self.instancia()
        self.asegurar(a, 12, 7, [])
        vistas_0 = {p["movie_id"] for p in a.usuarios_registrados[0].get_peliculasVistas()}
        nueva = next(m for m in self.servicio.peliculas_por_id if m not in vistas_0)

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(a.ver_pelicula(0, nueva)["nueva"])   # el navegador la agrega a su sesión
        self.asegurar(b, 12, 7, [(0, nueva)])                    # siguiente petición, otra instancia
        self.assertEqual(self.estado(a), self.estado(b))
        self.assertIn(nueva, {p["movie_id"] for p in b.usuarios_registrados[0].get_peliculasVistas()})

    def test_misma_sesion_no_reconstruye(self):
        a = self.instancia()
        self.asegurar(a, 12, 3, [])
        grafo = a.grafo_completo
        self.asegurar(a, 12, 3, [])
        self.assertIs(a.grafo_completo, grafo)

    def test_api_con_sesion(self):
        from fastapi.testclient import TestClient
        import app
        cliente = TestClient(app.app)
        s = "cantidad=10&semilla=99&vistas="
        primero = cliente.get(f"/api/usuarios?{s}").json()
        self.assertEqual(len(primero), 10)
        self.assertEqual(cliente.get(f"/api/usuarios?{s}").json(), primero)
        detalle = cliente.get(f"/api/usuarios/0?{s}").json()
        vistas = {p["id"] for p in detalle["peliculas_vistas"]}
        nueva = next(m for m in self.servicio.peliculas_por_id if m not in vistas)
        self.assertTrue(cliente.post(f"/api/usuarios/0/ver/{nueva}?{s}").json()["nueva"])
        despues = cliente.get(f"/api/usuarios/0?cantidad=10&semilla=99&vistas=0:{nueva}").json()
        self.assertEqual(despues["cantidad_vistas"], detalle["cantidad_vistas"] + 1)
        self.assertEqual(cliente.get("/api/usuarios?cantidad=10&semilla=99&vistas=x").status_code, 400)


if __name__ == "__main__":
    unittest.main()
