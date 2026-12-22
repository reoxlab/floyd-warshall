#!/usr/bin/env python3
"""Floyd-Warshall en Morelia: todas las distancias de una vez (Reox Lab).

Episodio 11/14 de «Algoritmos en Morelia» v2.0.0. Zona: cruces reales
del centro a 1 100 m a la redonda de la Catedral (grafo vial de
OpenStreetMap). La tabla de distancias empieza casi vacía —solo se
conocen los pares unidos por una calle directa— y Floyd-Warshall la
llena probando cada cruce como atajo intermedio: si pasar por k acorta
el viaje de i a j, la casilla se actualiza. Al final la tabla guarda la
distancia más corta de cada par alcanzable dentro del recorte.

La prueba medida contrasta el trabajo elemental: Floyd-Warshall hace
N³ comparaciones; repetir Dijkstra desde cada cruce revisa muchas
menos calles porque la red de calles es dispersa. La verificación
contra Dijkstra (muestra determinista de orígenes) da cero errores.

Al ejecutarse imprime las cifras medidas y las guarda en cifras.json.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from grafo import adyacencia, cargar_grafo, dijkstra, subgrafo_radio

CENTRO = (19.7026, -101.1949)   # Catedral de Morelia
RADIO_M = 1100.0
SIN_RUTA = 65535                # centinela uint16 para «sin ruta conocida»


def matriz_inicial(nodos, aristas, ids):
    """Matriz inicial: solo pares unidos por una calle directa.

    Parámetros: nodos y aristas del recorte e ids en orden de tabla.
    Devuelve: matriz float64 (N×N) en metros, infinito donde no hay
    calle directa y 0 en la diagonal. Respeta los sentidos únicos:
    la ida y la vuelta cuentan por separado.
    """
    indice = {nodo: i for i, nodo in enumerate(ids)}
    n = len(ids)
    dist = np.full((n, n), np.inf, dtype=np.float64)
    np.fill_diagonal(dist, 0.0)
    for a, b, longitud, unico in aristas:
        i, j = indice[a], indice[b]
        if longitud < dist[i, j]:
            dist[i, j] = longitud
        if not unico and longitud < dist[j, i]:
            dist[j, i] = longitud
    return dist


def floyd_warshall(dist, cada_instantanea=34):
    """Floyd-Warshall vectorizado con NumPy, ronda por cruce intermedio.

    Parámetros: matriz inicial en metros y cada cuántas rondas se guarda
    una instantánea para animar el llenado de la tabla.
    Devuelve: dict con la matriz final, la de siguiente salto (para
    reconstruir rutas), mejoras y pares resueltos por ronda e
    instantáneas uint16 en metros (SIN_RUTA si aún no hay ruta).
    """
    n = len(dist)
    d = dist.copy()
    siguiente = np.full((n, n), -1, dtype=np.int32)
    filas, columnas = np.where(np.isfinite(d))
    siguiente[filas, columnas] = columnas
    np.fill_diagonal(siguiente, np.arange(n))

    def instantanea():
        """Foto uint16 de la tabla actual, en metros redondeados."""
        foto = np.where(np.isfinite(d), np.minimum(d, SIN_RUTA - 1), SIN_RUTA)
        return foto.astype(np.uint16)

    instantaneas = [instantanea()]
    mejoras_por_ronda = []
    resueltos_por_ronda = [int(np.isfinite(d).sum()) - n]
    for k in range(n):
        via_k = d[:, k:k + 1] + d[k:k + 1, :]
        mejora = via_k < d - 1e-9
        mejoras_por_ronda.append(int(mejora.sum()))
        if mejora.any():
            # El siguiente salto hacia j pasando por k es el de i hacia k.
            siguiente = np.where(mejora, siguiente[:, k:k + 1], siguiente)
            d = np.where(mejora, via_k, d)
        resueltos_por_ronda.append(int(np.isfinite(d).sum()) - n)
        if (k + 1) % cada_instantanea == 0 or k == n - 1:
            instantaneas.append(instantanea())
    return {
        "final": d,
        "siguiente": siguiente,
        "mejoras_por_ronda": mejoras_por_ronda,
        "resueltos_por_ronda": resueltos_por_ronda,
        "instantaneas": instantaneas,
    }


def reconstruir_ruta(siguiente, i, j):
    """Ruta de índices i→j siguiendo la matriz de siguiente salto.

    Parámetros: matriz de siguiente salto e índices origen/destino.
    Devuelve: lista de índices de la ruta (vacía si no hay ruta).
    """
    if siguiente[i, j] < 0:
        return []
    ruta = [i]
    while ruta[-1] != j:
        ruta.append(int(siguiente[ruta[-1], j]))
        if len(ruta) > len(siguiente) + 1:
            return []
    return ruta


def ejemplo_atajo(dist_inicial, resultado):
    """Un atajo real y vistoso: i→j acortado al pasar por k.

    Parámetros: matriz inicial y dict de ``floyd_warshall``.
    Devuelve: (i, k, j, antes_m, despues_m) del par cuya mejora frente
    a la calle directa (o frente a no tener ruta) es grande y cuya ruta
    final pasa por un intermedio claro; se busca de forma determinista.
    """
    final = resultado["final"]
    siguiente = resultado["siguiente"]
    n = len(final)
    mejor = None
    # Muestra determinista de pares lejanos con ruta final larga.
    for i in range(0, n, 7):
        for j in range(0, n, 11):
            if i == j or not np.isfinite(final[i, j]):
                continue
            ruta = reconstruir_ruta(siguiente, i, j)
            if len(ruta) < 6:
                continue
            k = ruta[len(ruta) // 2]
            antes = dist_inicial[i, j]
            ahorro = (antes if np.isfinite(antes) else final[i, j] * 2) \
                - final[i, j]
            if mejor is None or ahorro > mejor[0]:
                mejor = (ahorro, i, k, j, antes, final[i, j], ruta)
    _, i, k, j, antes, despues, ruta = mejor
    return {"i": i, "k": k, "j": j, "antes_m": float(antes),
            "despues_m": float(despues), "ruta": ruta}


def verificar_contra_dijkstra(nodos, aristas, ids, final, paso=41):
    """Compara la tabla final contra Dijkstra en una muestra de orígenes.

    Parámetros: recorte, ids en orden de tabla, matriz final y paso de
    muestreo determinista. Devuelve: (origenes, pares_comparados,
    errores) contando también los pares inalcanzables coincidentes.
    """
    ady = adyacencia(nodos, aristas, dirigida=True)
    indice = {nodo: i for i, nodo in enumerate(ids)}
    origenes = ids[::paso]
    comparados, errores = 0, 0
    for origen in origenes:
        res = dijkstra(ady, origen)
        i = indice[origen]
        for destino in ids:
            if destino == origen:
                continue
            comparados += 1
            esperado = res["dist"].get(destino, np.inf)
            obtenido = final[i, indice[destino]]
            if np.isfinite(esperado) != np.isfinite(obtenido) or (
                    np.isfinite(esperado)
                    and abs(esperado - obtenido) > 1e-6):
                errores += 1
    return len(origenes), comparados, errores


def trabajo_dijkstra_repetido(nodos, aristas, ids):
    """Calles revisadas si se repite Dijkstra desde cada cruce.

    Parámetros: recorte e ids. Devuelve: total de calles revisadas
    sumando las N corridas (la alternativa dispersa a la tabla).
    """
    ady = adyacencia(nodos, aristas, dirigida=True)
    return sum(dijkstra(ady, origen)["calles_revisadas"] for origen in ids)


def medir():
    """Corre Floyd-Warshall en el centro y mide todo lo publicable.

    Devuelve: dict con el recorte, ids, matrices, instantáneas, curvas
    por ronda, ejemplo de atajo, par más lejano con su ruta y la
    verificación contra Dijkstra, para cifras, tests y render.
    """
    nodos_todos, aristas_todas = cargar_grafo()
    nodos, aristas = subgrafo_radio(nodos_todos, aristas_todas,
                                    *CENTRO, RADIO_M)
    ids = sorted(nodos)
    inicial = matriz_inicial(nodos, aristas, ids)
    resultado = floyd_warshall(inicial)
    final = resultado["final"]

    # Par alcanzable más lejano y su ruta reconstruida (ejemplo dorado).
    finita = np.where(np.isfinite(final), final, -1.0)
    i_max, j_max = np.unravel_index(np.argmax(finita), finita.shape)
    ruta_max = reconstruir_ruta(resultado["siguiente"], int(i_max), int(j_max))

    origenes, comparados, errores = verificar_contra_dijkstra(
        nodos, aristas, ids, final)
    return {
        "nodos": nodos, "aristas": aristas, "ids": ids,
        "inicial": inicial, "final": final,
        "siguiente": resultado["siguiente"],
        "instantaneas": resultado["instantaneas"],
        "mejoras_por_ronda": resultado["mejoras_por_ronda"],
        "resueltos_por_ronda": resultado["resueltos_por_ronda"],
        "atajo": ejemplo_atajo(inicial, resultado),
        "par_maximo": {"i": int(i_max), "j": int(j_max),
                       "distancia_m": float(final[i_max, j_max]),
                       "ruta": ruta_max},
        "verificacion": {"origenes": origenes, "comparados": comparados,
                         "errores": errores},
        "calles_dijkstra_repetido": trabajo_dijkstra_repetido(
            nodos, aristas, ids),
    }


def cifras(medicion):
    """Extrae las cifras publicables de una medición.

    Parámetros: el dict de ``medir``. Devuelve: dict JSON-serializable
    con cruces, pares, directos, resueltos, mejoras, distancias media
    y mayor, trabajo elemental de ambos métodos y verificación.
    """
    final = medicion["final"]
    n = len(medicion["ids"])
    pares = n * (n - 1)
    resueltos = int(np.isfinite(final).sum()) - n
    directos = int(np.isfinite(medicion["inicial"]).sum()) - n
    valores = final[np.isfinite(final)]
    comparaciones = n ** 3
    calles = medicion["calles_dijkstra_repetido"]
    return {
        "zona": "centro de Morelia, radio 1 100 m desde la Catedral",
        "cruces": n,
        "tramos": len(medicion["aristas"]),
        "pares": pares,
        "pares_directos": directos,
        "pares_resueltos": resueltos,
        "resueltos_pct": 100.0 * resueltos / pares,
        "mejoras_totales": sum(medicion["mejoras_por_ronda"]),
        "media_km": float(valores.mean()) / 1000.0,
        "mayor_km": medicion["par_maximo"]["distancia_m"] / 1000.0,
        "comparaciones_floyd": comparaciones,
        "calles_dijkstra_repetido": calles,
        "cociente_trabajo": comparaciones / calles,
        "verificacion": medicion["verificacion"],
    }


def main():
    """Mide, guarda cifras.json junto a este archivo e imprime el resumen."""
    datos = cifras(medir())
    ruta = Path(__file__).resolve().parent / "cifras.json"
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False))
    print(f"{datos['cruces']} cruces, {datos['pares']} pares, "
          f"directos {datos['pares_directos']}, "
          f"resueltos {datos['pares_resueltos']} "
          f"({datos['resueltos_pct']:.1f} %)")
    print(f"mejoras {datos['mejoras_totales']}, "
          f"media {datos['media_km']:.2f} km, "
          f"mayor {datos['mayor_km']:.2f} km")
    print(f"trabajo: Floyd {datos['comparaciones_floyd']} comparaciones "
          f"contra {datos['calles_dijkstra_repetido']} calles de Dijkstra "
          f"repetido ({datos['cociente_trabajo']:.0f}x)")
    print(f"verificacion: {datos['verificacion']}")


if __name__ == "__main__":
    main()
