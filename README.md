# Floyd-Warshall en Morelia: todas las distancias de una vez — Reox Lab

Vídeo corto de la serie **Algoritmos en Morelia** (episodio 11 de 14):
Floyd-Warshall sobre los cruces reales del centro de Morelia. La tabla
de distancias empieza casi vacía —solo se conocen los pares unidos por
una calle directa— y cada cruce prueba ser atajo: si pasar por él
acorta un viaje, la casilla se actualiza. Al final, una sola tabla
guarda la distancia más corta de cada par alcanzable.

## Cifras medidas

Zona: centro de Morelia, radio de 1 100 m desde la Catedral.

- **1 019 cruces** y **1 354 tramos** de calles reales.
- **1 037 342 pares** de cruces (ida y vuelta por separado); al inicio
  solo se conocen **1 845** pares directos.
- Tras **1 019 rondas** y **3 805 220 mejoras** de casillas, quedan
  resueltos **996 067 pares (96,0 %)**; el resto no tiene ruta dentro
  del recorte por los sentidos únicos.
- Distancia media entre pares con ruta: **1,41 km**; la mayor:
  **3,33 km**.
- Verificación contra Dijkstra en 25 orígenes (25 450 pares):
  **0 errores**.
- Trabajo contado: Floyd-Warshall hace **1 058 millones** de
  comparaciones (N³); repetir Dijkstra desde cada cruce revisa
  **1,82 millones** de calles. En calles dispersas, Dijkstra repetido
  trabaja unas **582× menos**; Floyd-Warshall gana en simplicidad y en
  redes densas, donde casi todo está conectado con todo.

## Cómo correr

```sh
python3 modelo.py       # mide e imprime las cifras (cifras.json)
python3 test_modelo.py  # tests del modelo
python3 render.py --rapido  # fotogramas, mosaico y portada
python3 render.py       # vídeo 1080×1920, 60 s (necesita ffmpeg y PIL)
```

El grafo vial (`datos/morelia.json.gz`, 64 115 nodos y 77 782 tramos)
se descargó de OpenStreetMap con `descargar_grafo.py` (Overpass API) y
se reutiliza en toda la serie. Simulado con Python y NumPy.

## Datos y licencias

Calles © colaboradores de OpenStreetMap, licencia ODbL.
Código y vídeo: Reox Lab.
