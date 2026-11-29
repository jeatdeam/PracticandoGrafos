# GrafoFlix

Es una página tipo plataforma de streaming que recomienda películas usando grafos.

Los usuarios y las 1500 películas del catálogo forman un solo grafo. Con BFS se recomiendan películas, con DFS se buscan los grupos de usuarios conectados y con Kruskal se arma una versión simplificada de la red.

Deploy: https://practicandografos.vercel.app

## Cómo correrlo

Se necesitan dos terminales, una para el backend y otra para el frontend.

Backend (Python):

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Frontend (React):

```bash
cd frontend
npm install
npm run dev
```

Después se abre http://localhost:5173 en el navegador.

## Pruebas

```bash
cd backend
python -m unittest discover -s tests
```
