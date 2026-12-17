#!/usr/bin/env python3
"""Floyd-Warshall entre zonas de Morelia (Reox Lab).

La distancia más corta entre todos los pares de 12 zonas de la ciudad,
de una sola vez. Al inicio solo se conocen las conexiones directas entre
zonas vecinas (distancias viales reales entre ellas); Floyd-Warshall va
permitiendo pasar por una zona intermedia más en cada ronda y la matriz
de 12×12 se llena de mejoras. Al final, cada par tiene su mejor ruta
pasando por zonas intermedias.

Al ejecutarse imprime las cifras medidas y las guarda en cifras.json.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grafo import adyacencia, cargar_grafo, dijkstra, haversine_m, nodo_mas_cercano

ZONAS = [
    ("Centro", 19.7026, -101.1949),
    ("Acueducto", 19.7006, -101.1853),
    ("Estadio", 19.7328, -101.1819),
    ("Norte", 19.7420, -101.2050),
    ("Norponiente", 19.7250, -101.2200),
    ("Poniente", 19.7050, -101.2320),
    ("Tres Puentes", 19.6990, -101.2090),
    ("Surponiente", 19.6820, -101.2150),
    ("Sur", 19.6760, -101.1950),
    ("Santa María", 19.6680, -101.1850),
    ("Suroriente", 19.6850, -101.1650),
    ("Oriente", 19.7080, -101.1550),
]
VECINAS_DIRECTAS = 4  # conexiones directas conocidas por zona


def matriz_inicial(ady, nodos, puntos):
    """Matriz inicial: solo conexiones directas entre zonas vecinas.

    Parámetros: adyacencia, nodos del grafo y nodos de cada zona.
    Devuelve: (dist, directas) con dist[i][j] en metros si j es de las
    vecinas directas de i (distancia vial real) o infinito si no, y la
    lista de pares directos conocidos.
    """
    n = len(puntos)
    vial = []
    for origen in puntos:
        res = dijkstra(ady, origen)
        vial.append([res["dist"][destino] for destino in puntos])
    dist = [[float("inf")] * n for _ in range(n)]
    directas = []
    for i in range(n):
        dist[i][i] = 0.0
        vecinas = sorted((j for j in range(n) if j != i),
                         key=lambda j: haversine_m(*nodos[puntos[i]],
                                                   *nodos[puntos[j]]))
        for j in vecinas[:VECINAS_DIRECTAS]:
            dist[i][j] = vial[i][j]
            directas.append((i, j))
    return dist, directas, vial


def floyd_warshall(dist):
    """Floyd-Warshall: permite una zona intermedia más en cada ronda.

    Parámetros: matriz inicial de distancias en metros (infinito si no
    hay conexión directa conocida).
    Devuelve: (final, instantaneas, mejoras_por_ronda) con la matriz
    tras cada ronda (en km, para dibujar) y cuántos pares mejoraron al
    permitir cada zona intermedia.
    """
    n = len(dist)
    d = [fila[:] for fila in dist]
    instantaneas = [[[min(v, 30000.0) / 1000.0 for v in fila]
                      for fila in d]]
    mejoras_por_ronda = []
    for k in range(n):
        mejoras = 0
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j] - 1e-9:
                    d[i][j] = d[i][k] + d[k][j]
                    mejoras += 1
        mejoras_por_ronda.append(mejoras)
        instantaneas.append([[min(v, 30000.0) / 1000.0 for v in fila]
                             for fila in d])
    return d, instantaneas, mejoras_por_ronda


def medir():
    """Corre Floyd-Warshall entre las 12 zonas y mide las mejoras.

    Devuelve: dict con nodos, vista, paneles (mapa y matriz), matrices
    inicial/final/vial y mejoras por ronda para cifras y tests.
    """
    nodos, aristas = cargar_grafo()
    ady = adyacencia(nodos, aristas, dirigida=True)
    puntos = [nodo_mas_cercano(nodos, lat, lon)[0] for _, lat, lon in ZONAS]
    inicial, directas, vial = matriz_inicial(ady, nodos, puntos)
    final, instantaneas, mejoras = floyd_warshall(inicial)

    segmentos = [(puntos[i], puntos[j], "dorado", 5) for i, j in directas]
    marcas = [(puntos[i], ZONAS[i][0], "blanco", 12)
              for i in range(len(ZONAS))]
    paneles = [
        {"nombre": "12 zonas · conexiones directas",
         "segmentos": segmentos, "marcas": marcas, "rutas": [],
         "contador": {"plantilla": "{v} pares calculados", "inicio": 0,
                      "fin": len(ZONAS) * (len(ZONAS) - 1)}},
        {"nombre": "Matriz de distancias (km)", "tipo": "matriz",
         "instantaneas": instantaneas,
         "etiquetas": [nombre for nombre, _, _ in ZONAS],
         "contador": {"plantilla": "{v} mejoras en total", "inicio": 0,
                      "fin": sum(mejoras)}},
    ]
    return {
        "nodos": nodos, "aristas_vista": aristas,
        "recuadro_ids": puntos, "paneles": paneles,
        "puntos": puntos, "inicial": inicial, "final": final,
        "vial": vial, "mejoras_por_ronda": mejoras,
        "directas": directas,
    }


def cifras(medicion):
    """Extrae las cifras publicables de una medición.

    Parámetros: el dict de ``medir``.
    Devuelve: dict JSON-serializable con pares, mejoras, distancia
    mayor de la matriz y comparación contra la vial directa.
    """
    final, vial = medicion["final"], medicion["vial"]
    n = len(final)
    pares = [(i, j) for i in range(n) for j in range(n) if i != j]
    mayor = max(pares, key=lambda par: final[par[0]][par[1]])
    return {
        "zonas": n,
        "pares": len(pares),
        "mejoras_totales": sum(medicion["mejoras_por_ronda"]),
        "mejoras_por_ronda": medicion["mejoras_por_ronda"],
        "distancia_mayor_km": final[mayor[0]][mayor[1]] / 1000.0,
        "par_mayor": f"{ZONAS[mayor[0]][0]} → {ZONAS[mayor[1]][0]}",
        "media_final_km": sum(final[i][j] for i, j in pares)
        / len(pares) / 1000.0,
        "media_vial_km": sum(vial[i][j] for i, j in pares)
        / len(pares) / 1000.0,
    }


def main():
    """Mide, guarda cifras.json junto a este archivo e imprime el resumen."""
    datos = cifras(medir())
    ruta = Path(__file__).resolve().parent / "cifras.json"
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False))
    print(f"{datos['zonas']} zonas, {datos['pares']} pares, "
          f"{datos['mejoras_totales']} mejoras")
    print(f"mayor distancia: {datos['par_mayor']} "
          f"{datos['distancia_mayor_km']:.2f} km")
    print(f"media: {datos['media_final_km']:.2f} km (vial directa: "
          f"{datos['media_vial_km']:.2f} km)")


if __name__ == "__main__":
    main()
