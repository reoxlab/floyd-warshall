"""Carga del grafo vial de Morelia y utilidades compartidas de la serie.

El grafo lo genera ``descargar_grafo.py`` desde OpenStreetMap (ODbL) y se
guarda en ``datos/morelia.json.gz``: nodos {id: [lat, lon]} y aristas
[id_a, id_b, longitud_m, sentido_unico].
"""

import gzip
import heapq
import json
import math
from pathlib import Path

RADIO_TIERRA_M = 6_371_000.0


def haversine_m(lat1, lon1, lat2, lon2):
    """Distancia en metros entre dos coordenadas (fórmula haversine).

    Parámetros: latitudes y longitudes en grados.
    Devuelve: distancia sobre la esfera terrestre, en metros.
    """
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * RADIO_TIERRA_M * math.asin(math.sqrt(a))


def cargar_grafo(ruta=None):
    """Carga el grafo procesado de Morelia desde el JSON comprimido.

    Parámetros: ruta opcional al .json.gz; por defecto busca
    ``datos/morelia.json.gz`` junto a este archivo o en la carpeta padre
    (los repos de cada vídeo viven un nivel debajo del grafo compartido).
    Devuelve: (nodos, aristas) con ids enteros; nodos {id: (lat, lon)} y
    aristas como lista de tuplas (a, b, longitud_m, sentido_unico).
    """
    if ruta is None:
        aqui = Path(__file__).resolve().parent
        for candidata in (aqui / "datos" / "morelia.json.gz",
                          aqui.parent / "datos" / "morelia.json.gz"):
            if candidata.exists():
                ruta = candidata
                break
    with gzip.open(ruta, "rt") as f:
        datos = json.load(f)
    nodos = {int(i): (lat, lon) for i, (lat, lon) in datos["nodos"].items()}
    aristas = [(a, b, float(lon_m), int(unico))
               for a, b, lon_m, unico in datos["aristas"]]
    return nodos, aristas


def adyacencia(nodos, aristas, dirigida=True):
    """Construye la lista de adyacencia del grafo.

    Parámetros: nodos y aristas de ``cargar_grafo``; si ``dirigida`` es
    verdadero respeta el sentido único de las calles, si no, cada arista
    vale en ambos sentidos (para árboles de expansión).
    Devuelve: dict {nodo: [(vecino, longitud_m), ...]}.
    """
    ady = {n: [] for n in nodos}
    for a, b, longitud, unico in aristas:
        ady[a].append((b, longitud))
        if not dirigida or not unico:
            ady[b].append((a, longitud))
    return ady


def nodo_mas_cercano(nodos, lat, lon):
    """Encuentra el nodo del grafo más cercano a una coordenada.

    Parámetros: nodos del grafo y la coordenada buscada en grados.
    Devuelve: (id_del_nodo, distancia_m) del nodo más próximo.
    """
    mejor, mejor_d = None, float("inf")
    for nodo, (nlat, nlon) in nodos.items():
        d = haversine_m(lat, lon, nlat, nlon)
        if d < mejor_d:
            mejor, mejor_d = nodo, d
    return mejor, mejor_d


def subgrafo_radio(nodos, aristas, lat, lon, radio_m):
    """Recorta el grafo a los nodos dentro de un radio de un punto.

    Parámetros: grafo completo, centro en grados y radio en metros.
    Devuelve: (nodos_sub, aristas_sub) solo con la componente conexa más
    grande del recorte, para que el árbol de expansión cubra una sola zona.
    """
    dentro = {n for n, (nlat, nlon) in nodos.items()
              if haversine_m(lat, lon, nlat, nlon) <= radio_m}
    aristas_sub = [(a, b, l, u) for a, b, l, u in aristas
                   if a in dentro and b in dentro]
    vecinos = {}
    for a, b, _, _ in aristas_sub:
        vecinos.setdefault(a, set()).add(b)
        vecinos.setdefault(b, set()).add(a)
    vistos, mejor = set(), set()
    for inicio in vecinos:
        if inicio in vistos:
            continue
        pila, componente = [inicio], set()
        while pila:
            nodo = pila.pop()
            if nodo in componente:
                continue
            componente.add(nodo)
            pila.extend(vecinos[nodo] - componente)
        vistos |= componente
        if len(componente) > len(mejor):
            mejor = componente
    nodos_sub = {n: nodos[n] for n in mejor}
    aristas_sub = [a for a in aristas_sub if a[0] in mejor and a[1] in mejor]
    return nodos_sub, aristas_sub


def dijkstra(ady, origen, destino=None):
    """Dijkstra clásico: explora por distancia acumulada, sin brújula.

    Parámetros: adyacencia dirigida, nodo origen y destino opcional
    (si se da, se detiene al asentarlo).
    Devuelve: dict con distancia_m al destino (o None), ruta (lista de
    nodos), orden de nodos asentados, calles revisadas (aristas examinadas
    al relajar) y el mapa de distancias.
    """
    dist = {origen: 0.0}
    previo = {}
    asentados = []
    calles = 0
    exploradas = []
    cola = [(0.0, origen)]
    cerrados = set()
    while cola:
        d, nodo = heapq.heappop(cola)
        if nodo in cerrados:
            continue
        cerrados.add(nodo)
        asentados.append(nodo)
        if nodo == destino:
            break
        for vecino, longitud in ady[nodo]:
            calles += 1
            exploradas.append((nodo, vecino))
            nueva = d + longitud
            if nueva < dist.get(vecino, float("inf")):
                dist[vecino] = nueva
                previo[vecino] = nodo
                heapq.heappush(cola, (nueva, vecino))
    return _resultado(dist, previo, asentados, calles, destino, exploradas)


def astar(ady, nodos, origen, destino):
    """A*: como Dijkstra, pero la prioridad suma la heurística a la meta.

    Parámetros: adyacencia dirigida, nodos (para coordenadas), origen y
    destino. La heurística es la distancia en línea recta (haversine),
    admisible porque ninguna calle es más corta que la recta.
    Devuelve: el mismo dict que ``dijkstra``.
    """
    lat_d, lon_d = nodos[destino]

    def heuristica(nodo):
        """Distancia en línea recta del nodo a la meta, en metros."""
        lat, lon = nodos[nodo]
        return haversine_m(lat, lon, lat_d, lon_d)

    dist = {origen: 0.0}
    previo = {}
    asentados = []
    calles = 0
    exploradas = []
    cola = [(heuristica(origen), 0.0, origen)]
    cerrados = set()
    while cola:
        _, d, nodo = heapq.heappop(cola)
        if nodo in cerrados:
            continue
        cerrados.add(nodo)
        asentados.append(nodo)
        if nodo == destino:
            break
        for vecino, longitud in ady[nodo]:
            calles += 1
            exploradas.append((nodo, vecino))
            nueva = d + longitud
            if nueva < dist.get(vecino, float("inf")):
                dist[vecino] = nueva
                previo[vecino] = nodo
                heapq.heappush(cola, (nueva + heuristica(vecino), nueva, vecino))
    return _resultado(dist, previo, asentados, calles, destino, exploradas)


def _resultado(dist, previo, asentados, calles, destino, exploradas):
    """Arma el dict de resultado de Dijkstra/A* reconstruyendo la ruta.

    Parámetros: distancias, predecesores, orden de asentados, calles
    revisadas y destino (puede ser None).
    Devuelve: dict con distancia_m, ruta, asentados, calles_revisadas, dist.
    """
    ruta = []
    if destino is not None and destino in dist:
        nodo = destino
        while nodo is not None:
            ruta.append(nodo)
            nodo = previo.get(nodo)
        ruta.reverse()
    return {
        "distancia_m": dist.get(destino) if destino is not None else None,
        "ruta": ruta,
        "asentados": asentados,
        "calles_revisadas": calles,
        "exploradas": exploradas,
        "dist": dist,
    }
