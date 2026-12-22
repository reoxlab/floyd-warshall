"""Tests de floyd-warshall v2: tabla completa, verificada contra Dijkstra.

Se corren con ``python3 -m pytest test_modelo.py`` o directamente con
``python3 test_modelo.py`` (sin pytest) desde esta carpeta.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import cifras, medir, reconstruir_ruta

_MEDICION = None


def medicion():
    """Devuelve la medición compartida, calculándola una sola vez."""
    global _MEDICION
    if _MEDICION is None:
        _MEDICION = medir()
    return _MEDICION


def test_tabla_empieza_casi_vacia_y_se_llena():
    """Directos pocos, resueltos casi todos, mejoras positivas."""
    datos = cifras(medicion())
    assert datos["pares_directos"] < datos["pares"] // 100
    assert datos["pares_resueltos"] > 0.95 * datos["pares"]
    assert datos["mejoras_totales"] > datos["pares"]


def test_diagonal_cero_y_solo_mejora():
    """La diagonal es 0 y ninguna casilla empeora respecto al inicio."""
    m = medicion()
    assert np.all(np.diag(m["final"]) == 0.0)
    finitas = np.isfinite(m["inicial"])
    assert np.all(m["final"][finitas] <= m["inicial"][finitas] + 1e-9)


def test_desigualdad_triangular_muestra():
    """d[i][j] ≤ d[i][k] + d[k][j] en una muestra determinista de ternas."""
    d = medicion()["final"]
    n = len(d)
    for i in range(0, n, 37):
        for j in range(0, n, 41):
            for k in range(0, n, 43):
                if np.isfinite(d[i, k]) and np.isfinite(d[k, j]):
                    assert d[i, j] <= d[i, k] + d[k, j] + 1e-6


def test_verificado_contra_dijkstra():
    """La muestra contra Dijkstra no da errores."""
    verificacion = medicion()["verificacion"]
    assert verificacion["errores"] == 0
    assert verificacion["comparados"] > 20000


def test_ruta_maxima_suma_su_distancia():
    """La ruta reconstruida del par mayor suma su distancia de tabla."""
    m = medicion()
    ruta = m["par_maximo"]["ruta"]
    assert len(ruta) >= 2
    suma = sum(m["inicial"][a, b] for a, b in zip(ruta, ruta[1:]))
    assert abs(suma - m["par_maximo"]["distancia_m"]) < 1e-6
    assert reconstruir_ruta(m["siguiente"], ruta[0], ruta[-1]) == ruta


def test_trabajo_floyd_mayor_que_dijkstra_repetido():
    """En calles dispersas, N³ comparaciones superan a Dijkstra repetido."""
    datos = cifras(medicion())
    assert datos["comparaciones_floyd"] > datos["calles_dijkstra_repetido"]
    assert datos["cociente_trabajo"] > 100


if __name__ == "__main__":
    for nombre, funcion in sorted(globals().items()):
        if nombre.startswith("test_"):
            funcion()
            print(f"OK {nombre}")
    print("todos los tests en verde")
