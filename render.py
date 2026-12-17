#!/usr/bin/env python3
"""Render del vídeo floyd-warshall (1080×1920, 45,0 s, 30 fps).

Serie Algoritmos en Morelia (Reox Lab): esqueleto maestro §2.3 — gancho
con el fenómeno en movimiento, animación sobre el mapa vial real,
resultado, fragmento de código, cifra grande, resumen y tarjeta final.
Música: tema Reox Lab CC0, variante derivada del MD5 del slug módulo 3
(orden épica/ambiente/pulso). Uso en Magi: ``python3 render.py``.
Genera floyd-warshall-9x16-v100.mp4 y floyd-warshall-portada.png.
"""

import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw

import estilo
from estilo import (ALTO, ANCHO, BLANCO, CARBON, DORADO, FPS, GRIS,
                    VINO_CLARO, cabecera, fmt_km, fmt_numero, fuente,
                    mapa_base, recuadro_de, tarjeta_codigo, tarjeta_final,
                    texto_centrado, Proyeccion)
from modelo import cifras, medir

SLUG = "floyd-warshall"
PANEL_X, PANEL_ANCHO = 48, 984
T_ANIM = 16.0        # fin de la animación principal
T_RESULTADO = 21.0   # fin del plano de resultado
T_CODIGO = 27.0      # fin del fragmento de código
T_CIFRA = 34.0       # fin de la cifra grande
T_RESUMEN = 42.0     # fin del resumen; luego tarjeta final

# Paleta de datos: marca (dorado/vino/blanco) y dos tonos suaves de apoyo
# solo para distinguir zonas o direcciones en el mapa.
COLORES = {
    "dorado": DORADO,
    "vino": VINO_CLARO,
    "blanco": BLANCO,
    "gris": (140, 140, 150),
    "teal": (96, 178, 178),
    "violeta": (166, 140, 220),
    "verde": (120, 200, 140),
}


def ruta_musica():
    """Localiza el master WAV de la variante que toca a este slug.

    La variante se deriva del MD5 del slug módulo 3 (orden épica,
    ambiente, pulso), como manda la regla del tema musical.
    Devuelve: ruta al .wav normalizado en Magi o en el workspace.
    """
    variantes = ["epica", "ambiente", "pulso"]
    indice = int(hashlib.md5(SLUG.encode()).hexdigest(), 16) % 3
    nombre = f"reoxlab-tema-{variantes[indice]}-45s-norm.wav"
    for carpeta in (Path("/home/rixuko/musica-reoxlab"),
                    Path.home() / "workspace/reoxlab/musica"):
        if (carpeta / nombre).exists():
            print(f"música: {nombre}")
            return carpeta / nombre
    raise FileNotFoundError(nombre)


def variante_musica():
    """Devuelve el nombre de la variante CC0 que toca a este slug."""
    variantes = ["épica", "ambiente", "pulso"]
    indice = int(hashlib.md5(SLUG.encode()).hexdigest(), 16) % 3
    return variantes[indice]


def lienzo_base(titulo_lineas, paneles_y):
    """Crea el lienzo con cabecera, título y marcos de panel.

    Parámetros: líneas del título y lista de (y, alto) de cada panel.
    Devuelve: imagen RGB lista para pegar los paneles del mapa.
    """
    lienzo = Image.new("RGB", (ANCHO, ALTO), CARBON)
    cabecera(lienzo, "Simulado con Python · OpenStreetMap")
    dibujo = ImageDraw.Draw(lienzo)
    y = 282
    for linea in titulo_lineas:
        texto_centrado(dibujo, ANCHO // 2, y, linea,
                       fuente(54, "ExtraBold"), BLANCO)
        y += 68
    for py, alto in paneles_y:
        dibujo.rounded_rectangle(
            [PANEL_X - 4, py - 4, PANEL_X + PANEL_ANCHO + 4,
             py + alto + 4], radius=18, outline=(70, 70, 78), width=2)
    return lienzo


def etiqueta_panel(dibujo, py, alto, nombre, contador):
    """Dibuja el nombre del panel y su contador en vivo.

    Parámetros: dibujo, y y alto del panel, nombre y texto del contador
    (puede ser None). No devuelve nada.
    """
    f_nombre = fuente(40, "ExtraBold")
    caja = dibujo.textbbox((0, 0), nombre, font=f_nombre)
    ancho = caja[2] - caja[0] + 56
    dibujo.rounded_rectangle([PANEL_X + 18, py + 16, PANEL_X + 18 + ancho,
                              py + 92], radius=16, fill=(16, 16, 20))
    dibujo.text((PANEL_X + 46, py + 28), nombre, font=f_nombre, fill=DORADO)
    if contador:
        f = fuente(36, "Bold")
        caja = dibujo.textbbox((0, 0), contador, font=f)
        ancho_c = caja[2] - caja[0]
        x1 = PANEL_X + PANEL_ANCHO - 18 - ancho_c - 36
        dibujo.rounded_rectangle([x1, py + alto - 84,
                                  PANEL_X + PANEL_ANCHO - 18,
                                  py + alto - 16], radius=16,
                                 fill=(16, 16, 20))
        dibujo.text((x1 + 18 - caja[0], py + alto - 72 - caja[1]),
                    contador, font=f, fill=BLANCO)


def texto_contador(panel, progreso):
    """Calcula el texto del contador de un panel según el progreso.

    Parámetros: panel (con su especificación de contador) y progreso
    0..1 de la animación. Devuelve: texto listo o None si no hay.
    El contador puede interpolar entre inicio y fin, o seguir una lista
    de valores medidos (uno por etapa o muestreo).
    """
    espec = panel.get("contador")
    if not espec:
        return None
    if "valores" in espec:
        valores = espec["valores"]
        indice = min(int(progreso * len(valores)), len(valores) - 1)
        valor = valores[indice]
    else:
        valor = espec["inicio"] + (espec["fin"] - espec["inicio"]) * progreso
    decimales = espec.get("decimales", 0)
    if decimales:
        texto_valor = fmt_km(valor, decimales)
    else:
        texto_valor = fmt_numero(round(valor))
    return espec["plantilla"].format(v=texto_valor)


def dibujar_marcas(dibujo_panel, proyeccion, nodos, marcas, ancho):
    """Marca puntos fijos con etiqueta sobre un panel del mapa.

    Parámetros: dibujo del panel, proyección, nodos, lista de marcas
    (nodo, etiqueta, color, radio) y ancho del panel. No devuelve nada.
    """
    for nodo, etiqueta, color, radio in marcas:
        x, y = proyeccion.punto(*nodos[nodo])
        dibujo_panel.ellipse([x - radio, y - radio, x + radio, y + radio],
                             fill=COLORES[color], outline=CARBON, width=3)
        if etiqueta:
            f = fuente(30, "Bold")
            caja = dibujo_panel.textbbox((0, 0), etiqueta, font=f)
            tx = min(max(x + radio + 8, 10),
                     ancho - (caja[2] - caja[0]) - 10)
            dibujo_panel.text((tx, y - 18), etiqueta, font=f, fill=BLANCO,
                              stroke_width=3, stroke_fill=CARBON)


def dibujar_rutas(dibujo_panel, proyeccion, nodos, rutas):
    """Dibuja rutas finales (polilíneas de nodos) con núcleo blanco.

    Parámetros: dibujo del panel, proyección, nodos y lista de
    (ruta, color). No devuelve nada.
    """
    for ruta, color in rutas:
        if len(ruta) < 2:
            continue
        puntos = [proyeccion.punto(*nodos[n]) for n in ruta]
        dibujo_panel.line(puntos, fill=COLORES[color], width=10,
                          joint="curve")
        dibujo_panel.line(puntos, fill=BLANCO, width=4, joint="curve")


def panel_matriz(panel, progreso, ancho, alto):
    """Dibuja el panel de matriz de distancias según la etapa actual.

    Parámetros: panel con instantáneas de la matriz (km) y etiquetas,
    progreso 0..1 y tamaño del panel. Devuelve: imagen RGB del panel.
    """
    imagen = Image.new("RGB", (ancho, alto), estilo.PANEL)
    dibujo = ImageDraw.Draw(imagen)
    instantaneas = panel["instantaneas"]
    indice = min(int(progreso * len(instantaneas)), len(instantaneas) - 1)
    matriz = instantaneas[indice]
    n = len(matriz)
    margen_x, margen_y = 176, 70
    celda_x = (ancho - margen_x - 30) / n
    celda_y = (alto - margen_y - 30) / n
    maximo = max(max(fila) for fila in matriz) or 1.0
    f = fuente(24, "Bold")
    for i in range(n):
        etiqueta = panel["etiquetas"][i]
        dibujo.text((18, margen_y + i * celda_y + celda_y / 2 - 14),
                    etiqueta, font=f, fill=GRIS)
        for j in range(n):
            valor = matriz[i][j]
            fraccion = min(valor / maximo, 1.0)
            # De dorado (cerca) a vino oscuro (lejos); diagonal en carbón.
            if i == j:
                color = (40, 40, 46)
            else:
                color = tuple(round(DORADO[k] + (VINO_CLARO[k] - DORADO[k])
                                    * fraccion) for k in range(3))
            x0 = margen_x + j * celda_x
            y0 = margen_y + i * celda_y
            dibujo.rounded_rectangle(
                [x0 + 2, y0 + 2, x0 + celda_x - 2, y0 + celda_y - 2],
                radius=6, fill=color)
            texto = "—" if valor >= 29.9 else fmt_km(valor, 1)
            caja = dibujo.textbbox((0, 0), texto, font=f)
            dibujo.text((x0 + celda_x / 2 - (caja[2] - caja[0]) / 2,
                         y0 + celda_y / 2 - 14), texto, font=f, fill=CARBON)
    return imagen


def main():
    """Mide, anima los 1 350 fotogramas y codifica el MP4 con la música."""
    medicion = medir()
    datos = cifras(medicion)
    config = construir_config(datos)
    nodos = medicion["nodos"]
    aristas_vista = medicion["aristas_vista"]
    paneles = medicion["paneles"]

    if len(paneles) == 2:
        paneles_y = [(435, 545), (1000, 545)]
    else:
        paneles_y = [(435, 1110)]

    # Proyección común a los paneles de mapa.
    recuadro = recuadro_de(nodos, medicion["recuadro_ids"], margen_frac=0.06)
    proyecciones, bases, capas, punteros = [], [], [], []
    for panel, (py, alto) in zip(paneles, paneles_y):
        proyeccion = Proyeccion(*recuadro, PANEL_ANCHO, alto, margen=30)
        proyecciones.append(proyeccion)
        if panel.get("tipo") == "matriz":
            bases.append(None)
            capas.append(None)
        else:
            base = mapa_base(nodos, aristas_vista, proyeccion,
                             PANEL_ANCHO, alto)
            bases.append(base)
            capas.append(base.copy())
        punteros.append(0)

    lienzo_gancho = lienzo_base(config["gancho"], paneles_y)
    lienzo_titulo = lienzo_base(config["titulo"], paneles_y)
    lienzo_final = Image.new("RGB", (ANCHO, ALTO), CARBON)
    tarjeta_final(lienzo_final)

    salida = Path(__file__).resolve().parent / f"{SLUG}-9x16-v100.mp4"
    proceso = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{ANCHO}x{ALTO}", "-r", str(FPS), "-i", "-",
         "-i", str(ruta_musica()),
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-threads", "2", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-shortest", str(salida)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)

    total_fotogramas = int(estilo.DURACION_S * FPS)
    portada = None
    for fotograma in range(total_fotogramas):
        t = fotograma / FPS
        if t >= T_RESUMEN:
            proceso.stdin.write(lienzo_final.tobytes())
            continue
        progreso = min(t / T_ANIM, 1.0)

        lienzo = (lienzo_gancho if t < 3.0 else lienzo_titulo).copy()
        for i, panel in enumerate(paneles):
            py, alto = paneles_y[i]
            if panel.get("tipo") == "matriz":
                imagen_panel = panel_matriz(panel, progreso,
                                            PANEL_ANCHO, alto)
                lienzo.paste(imagen_panel, (PANEL_X, py))
            elif panel.get("tipo") == "puntos_etapas":
                imagen_panel = bases[i].copy()
                dibujo_panel = ImageDraw.Draw(imagen_panel)
                etapas = panel["etapas"]
                indice = min(int(progreso * len(etapas)), len(etapas) - 1)
                for nodo, color in etapas[indice]:
                    x, y = proyecciones[i].punto(*nodos[nodo])
                    dibujo_panel.ellipse([x - 5, y - 5, x + 5, y + 5],
                                         fill=COLORES[color])
                for lat, lon in panel["centroides"][indice]:
                    x, y = proyecciones[i].punto(lat, lon)
                    dibujo_panel.ellipse([x - 16, y - 16, x + 16, y + 16],
                                         fill=BLANCO, outline=CARBON,
                                         width=4)
                dibujar_marcas(dibujo_panel, proyecciones[i], nodos,
                               panel.get("marcas", []), PANEL_ANCHO)
                lienzo.paste(imagen_panel, (PANEL_X, py))
            else:
                segmentos = panel.get("segmentos", [])
                meta = int(len(segmentos) * progreso)
                if meta > punteros[i]:
                    dibujo_capa = ImageDraw.Draw(capas[i])
                    for a, b, color, grosor in segmentos[punteros[i]:meta]:
                        dibujo_capa.line(
                            [proyecciones[i].punto(*nodos[a]),
                             proyecciones[i].punto(*nodos[b])],
                            fill=COLORES[color], width=grosor)
                    punteros[i] = meta
                imagen_panel = capas[i].copy()
                dibujo_panel = ImageDraw.Draw(imagen_panel)
                # Puntos progresivos (p. ej. PageRank): aparecen en orden.
                puntos = panel.get("puntos_progresivos", [])
                meta_puntos = int(len(puntos) * progreso)
                for nodo, color, radio in puntos[:meta_puntos]:
                    x, y = proyecciones[i].punto(*nodos[nodo])
                    dibujo_panel.ellipse(
                        [x - radio, y - radio, x + radio, y + radio],
                        fill=COLORES[color], outline=CARBON, width=2)
                if progreso >= 0.98:
                    dibujar_rutas(dibujo_panel, proyecciones[i], nodos,
                                  panel.get("rutas", []))
                dibujar_marcas(dibujo_panel, proyecciones[i], nodos,
                               panel.get("marcas", []), PANEL_ANCHO)
                lienzo.paste(imagen_panel, (PANEL_X, py))

        dibujo = ImageDraw.Draw(lienzo)
        for i, panel in enumerate(paneles):
            py, alto = paneles_y[i]
            etiqueta_panel(dibujo, py, alto, panel["nombre"],
                           texto_contador(panel, progreso))

        # Franja inferior: una cifra por plano.
        if t < T_ANIM:
            lineas = config["animacion"]
            y = 1660
            for linea in lineas:
                texto_centrado(dibujo, ANCHO // 2, y, linea,
                               fuente(40, "SemiBold"), GRIS)
                y += 60
        elif t < T_RESULTADO:
            texto_centrado(dibujo, ANCHO // 2, 1640,
                           config["resultado_titulo"],
                           fuente(48, "Bold"), BLANCO)
            texto_centrado(dibujo, ANCHO // 2, 1710,
                           config["resultado_cifra"],
                           fuente(92, "ExtraBold"), DORADO)
        elif t < T_CODIGO:
            tarjeta_codigo(lienzo, config["codigo"],
                           config["codigo_titulo"])
        elif t < T_CIFRA:
            texto_centrado(dibujo, ANCHO // 2, 1630, config["cifra_grande"],
                           fuente(84, "ExtraBold"), DORADO)
            texto_centrado(dibujo, ANCHO // 2, 1740, config["cifra_sub"],
                           fuente(54, "Bold"), BLANCO)
        else:
            y = 1630
            for linea in config["resumen"]:
                texto_centrado(dibujo, ANCHO // 2, y, linea,
                               fuente(46, "Bold"), BLANCO)
                y += 68
            texto_centrado(dibujo, ANCHO // 2, y + 6,
                           "Calles reales de Morelia · OpenStreetMap",
                           fuente(36, "SemiBold"), GRIS)
        if portada is None and t >= 18.0:
            portada = lienzo.copy()
        proceso.stdin.write(lienzo.tobytes())

    proceso.stdin.close()
    proceso.wait()
    if portada is not None:
        portada.save(Path(__file__).resolve().parent
                     / f"{SLUG}-portada.png")
    print(f"vídeo: {salida} ({salida.stat().st_size / 1e6:.1f} MB)")


def construir_config(datos):
    """Textos en pantalla del vídeo, con las cifras medidas.

    Parámetros: dict de cifras del modelo.
    Devuelve: dict con gancho, título, código, cifra grande y resumen.
    """
    return {
        "gancho": ["Todas las distancias", "de Morelia, de una vez"],
        "titulo": ["Floyd-Warshall", "12 zonas, todos los pares"],
        "animacion": ["Cada ronda permite pasar",
                      "por una zona intermedia más"],
        "resultado_titulo": "Pares calculados",
        "resultado_cifra": f"{datos['pares']} pares",
        "codigo_titulo": "Tres ciclos y ya",
        "codigo": [
            "for k in zonas:        # intermedia permitida",
            "  for i in zonas:",
            "    for j in zonas:",
            "      d[i][j] = min(d[i][j], d[i][k]+d[k][j])",
        ],
        "cifra_grande": f"{datos['mejoras_totales']} mejoras",
        "cifra_sub": "al permitir intermedias",
        "resumen": [
            f"Mayor: {datos['par_mayor']}",
            f"{fmt_km(datos['distancia_mayor_km'])} km",
            f"Media: {fmt_km(datos['media_final_km'])} km por par",
        ],
    }


if __name__ == "__main__":
    main()
