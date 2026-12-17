# Floyd-Warshall en Morelia: todas las distancias de una vez — Reox Lab

Vídeo corto de la serie **Algoritmos en Morelia**: Floyd-Warshall sobre 12 zonas: al inicio solo conexiones directas entre vecinas (distancias viales reales); cada ronda permite una zona intermedia más.

## Cifras medidas

- Zonas: **12**, pares: **132**, mejoras: **122**
- Distancia mayor: **Santa María → Norte, 17,63 km**
- Media por par: **7,61 km** (vial directa óptima: 6,05 km)

## Cómo correr

```sh
python3 modelo.py       # mide e imprime las cifras (cifras.json)
python3 test_modelo.py  # tests del modelo
python3 render.py       # vídeo 1080×1920, 45 s (necesita ffmpeg y PIL)
```

El grafo vial (`datos/morelia.json.gz`, 64 115 nodos y 77 782 tramos) se
descargó de OpenStreetMap con `descargar_grafo.py` (Overpass API) y se
reutiliza en toda la serie. La música es el tema propio de Reox Lab
(CC0 1.0), variante «ambiente» derivada del slug.

## Datos y licencias

Calles © colaboradores de OpenStreetMap, licencia ODbL.
Código y vídeo: Reox Lab. Simulado con Python.
