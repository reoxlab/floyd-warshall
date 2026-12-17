"""Tests de floyd-warshall: matriz final completa y con desigualdad triangular.

Se corren con ``python3 -m pytest test_modelo.py`` o directamente con
``python3 test_modelo.py`` (sin pytest) desde esta carpeta.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo import medir

_MEDICION = None


def medicion():
    """Devuelve la medición compartida, calculándola una sola vez."""
    global _MEDICION
    if _MEDICION is None:
        _MEDICION = medir()
    return _MEDICION

def test_matriz_completa():
    """Tras Floyd-Warshall todo par de zonas tiene distancia finita."""
    m = medicion()
    for fila in m["final"]:
        assert all(v < float("inf") for v in fila)


def test_desigualdad_triangular():
    """La matriz final cumple d[i][j] ≤ d[i][k] + d[k][j] para todo k."""
    m = medicion()
    d, n = m["final"], len(m["final"])
    for i in range(n):
        for j in range(n):
            for k in range(n):
                assert d[i][j] <= d[i][k] + d[k][j] + 1e-6


def test_no_mejor_que_vial_directa():
    """Pasar por zonas no supera a la ruta vial óptima directa."""
    m = medicion()
    n = len(m["final"])
    for i in range(n):
        for j in range(n):
            assert m["final"][i][j] >= m["vial"][i][j] - 1e-6
    assert sum(m["mejoras_por_ronda"]) > 0

if __name__ == "__main__":
    for nombre, funcion in sorted(globals().items()):
        if nombre.startswith("test_"):
            funcion()
            print(f"OK {nombre}")
    print("todos los tests en verde")
