#!/usr/bin/env python3
"""Descarga el grafo vial de Morelia desde OpenStreetMap (Overpass API).

Serie «Algoritmos en Morelia» de Reox Lab: este grafo se descarga una sola
vez y se reutiliza en todos los vídeos de la serie. Nodos = puntos de las
calles (intersecciones y vértices), aristas = tramos entre nodos vecinos
con longitud en metros (haversine). Se conserva el sentido único
(``oneway``) para los algoritmos de rutas; los de árbol de expansión usan
la versión no dirigida.

Datos © colaboradores de OpenStreetMap, licencia ODbL.
Salida: datos/morelia-osm.json.gz (crudo) y datos/morelia.json.gz
(procesado: nodos y aristas listos para cargar).
"""

import gzip
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

# Recuadro de Morelia: sur, oeste, norte, este (grados). Cubre del
# Estadio Morelos al norte hasta Ciudad Universitaria y Xangari al sur.
BBOX = (19.640, -101.285, 19.775, -101.105)

# Calles transitables en coche; se excluyen senderos, ciclovías y escaleras.
CONSULTA = """
[out:json][timeout:180];
way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]
({sur},{oeste},{norte},{este});
out body;
>;
out skel qt;
""".format(sur=BBOX[0], oeste=BBOX[1], norte=BBOX[2], este=BBOX[3])

# overpass-api.de vetó la IP de Magi (2026-12-14); se prueban espejos
# públicos en orden hasta que uno responda.
URLS_OVERPASS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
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


def descargar():
    """Descarga el JSON crudo de Overpass para el recuadro de Morelia.

    Devuelve: el diccionario JSON tal como lo entrega Overpass.
    """
    datos = urllib.parse.urlencode({"data": CONSULTA}).encode()
    ultimo_error = None
    for url in URLS_OVERPASS:
        peticion = urllib.request.Request(
            url, data=datos,
            headers={"User-Agent": "ReoxLab-AlgoritmosMorelia/1.0 (reoxlab.com)"})
        try:
            with urllib.request.urlopen(peticion, timeout=300) as respuesta:
                print(f"descargado desde {url}")
                return json.loads(respuesta.read().decode("utf-8"))
        except Exception as error:  # espejo caído o veto: probar el siguiente
            print(f"falló {url}: {error}")
            ultimo_error = error
    raise ultimo_error


def procesar(crudo):
    """Convierte el JSON de Overpass en nodos y aristas con longitud.

    Parámetros: crudo, el diccionario devuelto por ``descargar``.
    Devuelve: dict con ``nodos`` {id: [lat, lon]} y ``aristas`` como lista
    de [id_a, id_b, longitud_m, sentido_unico] (sentido único: 1 si la
    calle solo permite ir de a hacia b, 0 si es doble sentido). Solo se
    conserva la componente conexa más grande (sin islas viales).
    """
    coords = {}
    vias = []
    for elemento in crudo["elements"]:
        if elemento["type"] == "node":
            coords[elemento["id"]] = (elemento["lat"], elemento["lon"])
        elif elemento["type"] == "way":
            vias.append(elemento)

    aristas = []
    vecinos = {}
    for via in vias:
        etiquetas = via.get("tags", {})
        unico = 1 if etiquetas.get("oneway") in ("yes", "true", "1") else 0
        if etiquetas.get("oneway") == "-1":
            unico = -1  # sentido único contrario al orden de los nodos
        nodos_via = [n for n in via["nodes"] if n in coords]
        for a, b in zip(nodos_via, nodos_via[1:]):
            if a == b:
                continue
            lat1, lon1 = coords[a]
            lat2, lon2 = coords[b]
            longitud = haversine_m(lat1, lon1, lat2, lon2)
            if longitud < 0.5:
                continue
            if unico == -1:
                a, b, unico_arista = b, a, 1
            else:
                unico_arista = unico
            aristas.append([a, b, round(longitud, 2), unico_arista])
            vecinos.setdefault(a, set()).add(b)
            vecinos.setdefault(b, set()).add(a)

    # Componente conexa más grande (BFS sin dirigir): fuera islas.
    vistos = set()
    mejor = set()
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

    nodos = {str(n): [round(coords[n][0], 7), round(coords[n][1], 7)]
             for n in mejor}
    aristas = [a for a in aristas if a[0] in mejor and a[1] in mejor]
    return {"nodos": nodos, "aristas": aristas,
            "bbox": list(BBOX),
            "fuente": "OpenStreetMap (ODbL) vía Overpass API"}


def main():
    """Descarga, procesa y guarda el grafo; imprime el resumen medido."""
    destino = Path(__file__).resolve().parent / "datos"
    destino.mkdir(exist_ok=True)
    crudo = descargar()
    with gzip.open(destino / "morelia-osm.json.gz", "wt") as f:
        json.dump(crudo, f)
    grafo = procesar(crudo)
    with gzip.open(destino / "morelia.json.gz", "wt") as f:
        json.dump(grafo, f)
    km = sum(a[2] for a in grafo["aristas"]) / 1000.0
    print(f"nodos: {len(grafo['nodos'])}")
    print(f"aristas: {len(grafo['aristas'])}")
    print(f"longitud total de calles: {km:.1f} km")


if __name__ == "__main__":
    main()
