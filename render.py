#!/usr/bin/env python3
"""Render v2.0.0 de floyd-warshall — «Algoritmos en Morelia» 11/14.

Vídeo vertical 1080×1920, 30 fps, 60,0 s. Explica en orden el problema
real (todas las distancias entre los 1 019 cruces del centro), qué hace
Floyd-Warshall en palabras llanas (la tabla empieza casi vacía y cada
cruce prueba ser atajo), la prueba medida sobre el grafo real de calles
de Morelia (OpenStreetMap) y el veredicto honesto: en calles dispersas
repetir Dijkstra trabaja mucho menos; Floyd gana en simplicidad.

Uso:
    python3 render.py --rapido          # fotogramas + mosaico + portada
    python3 render.py                   # vídeo sin música + eventos
    python3 render.py --musica pista.wav  # vídeo final a -14 LUFS

La tarjeta de cierre es el activo canónico de la marca
(``assets/tarjeta-suscripcion-oficial.png`` o junto a este archivo),
compuesto exacto en los últimos 2,8 s, sin redibujarlo.
"""

import argparse
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from estilo import cargar_logo, fmt_km, fmt_numero, fuente, fuente_mono
from grafo import cargar_grafo
from modelo import SIN_RUTA, medir, reconstruir_ruta

ANCHO, ALTO = 1080, 1920
FPS = 30
DURACION_S = 60.0
AQUI = Path(__file__).resolve().parent

# Paleta fija de la serie «Algoritmos en Morelia».
FONDO = (11, 34, 57)          # #0B2239 mapa nocturno azul petróleo
CARBON = (19, 19, 21)         # #131315
PANEL = (13, 27, 43)
PANEL_CLARO = (18, 38, 59)
CALLE = (214, 205, 182)       # crema tenue (se dibuja con alfa bajo)
CREMA = (245, 242, 235)
GRIS = (176, 190, 205)
CIAN = (53, 208, 230)         # #35D0E6 algoritmo A / conocido
CORAL = (255, 122, 89)        # #FF7A59 algoritmo B / contraste
DORADO = (204, 167, 87)       # #CCA757 resultado óptimo
VINO = (128, 0, 30)           # #80001E solo cabecera/leyenda

MARGEN = 44
MAPA = (MARGEN, 316, ANCHO - MARGEN, 1500)       # panel protagonista
INFERIOR = (MARGEN, 1524, ANCHO - MARGEN, 1876)  # contadores / texto


def suavizar(u):
    """Easing suave (smoothstep) para cámara, contadores y fundidos.

    Parámetros: u en [0, 1]. Devuelve: valor suavizado en [0, 1].
    """
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def interpolar(a, b, u):
    """Interpola linealmente entre a y b con factor u en [0, 1]."""
    return a + (b - a) * u


def mezclar(c1, c2, u):
    """Mezcla dos colores RGB con factor u en [0, 1]; devuelve tupla RGB."""
    return tuple(round(interpolar(a, b, u)) for a, b in zip(c1, c2))


def ancho_texto(dibujo, texto, fnt):
    """Ancho en píxeles de un texto con la fuente dada."""
    caja = dibujo.textbbox((0, 0), texto, font=fnt)
    return caja[2] - caja[0]


def texto_en(dibujo, x, y, texto, fnt, color, ancla="la"):
    """Dibuja texto con ancla PIL («la», «ma» centro, «ra» derecha)."""
    dibujo.text((x, y), texto, font=fnt, fill=color, anchor=ancla)


def pastilla(dibujo, x, y, texto, fnt, borde, fondo=(8, 18, 30),
             texto_color=CREMA, ancla="la", relleno_x=20, alto=None):
    """Dibuja una etiqueta en pastilla oscura con borde de color.

    Parámetros: dibujo, posición (según ancla), texto, fuente y borde.
    Devuelve: caja (x0, y0, x1, y1) dibujada.
    """
    ancho = ancho_texto(dibujo, texto, fnt) + 2 * relleno_x
    alto = alto or (fnt.size + 26)
    if ancla == "ma":
        x0 = x - ancho / 2
    elif ancla == "ra":
        x0 = x - ancho
    else:
        x0 = x
    caja = [x0, y, x0 + ancho, y + alto]
    dibujo.rounded_rectangle(caja, radius=alto / 2, fill=fondo,
                             outline=borde, width=3)
    dibujo.text((x0 + ancho / 2, y + alto / 2), texto, font=fnt,
                fill=texto_color, anchor="mm")
    return tuple(caja)


class Mundo:
    """Mapa base pre-renderizado de la zona y capas sobre él.

    Proyecta lat/lon a píxeles de un lienzo «mundo» que cubre el recorte
    de 1 100 m con margen; la cámara recorta y escala ese lienzo por
    fotograma. Las calles de toda la ciudad van tenues y las de la zona
    un poco más presentes.
    """

    def __init__(self, medicion):
        """Construye el mapa base y precalcula puntos en píxeles mundo.

        Parámetros: dict de ``modelo.medir``. No devuelve nada.
        """
        self.m = medicion
        nodos = medicion["nodos"]
        lats = [lat for lat, _lon in nodos.values()]
        lons = [lon for _lat, lon in nodos.values()]
        self.lat0 = (min(lats) + max(lats)) / 2
        self.lon0 = (min(lons) + max(lons)) / 2
        self.cos_lat = math.cos(math.radians(self.lat0))
        self.escala = 1.05  # píxeles mundo por metro
        ancho_m = (max(lons) - min(lons)) * 111_320 * self.cos_lat
        alto_m = (max(lats) - min(lats)) * 110_540
        self.ancho = int(ancho_m * self.escala) + 900
        self.alto = int(alto_m * self.escala) + 900
        self.base = self._mapa_base()
        self.puntos = {nodo: self.px(nodos[nodo]) for nodo in medicion["ids"]}
        self.centro_px = self.px((19.7026, -101.1949))

    def px(self, latlon):
        """Convierte (lat, lon) en píxeles del lienzo mundo.

        Parámetros: tupla (latitud, longitud) en grados.
        Devuelve: tupla (x, y) en píxeles mundo (y crece hacia el sur).
        """
        lat, lon = latlon
        x = (lon - self.lon0) * 111_320 * self.cos_lat * self.escala \
            + self.ancho / 2
        y = (self.lat0 - lat) * 110_540 * self.escala + self.alto / 2
        return (x, y)

    def _mapa_base(self):
        """Dibuja las calles reales en crema tenue sobre azul petróleo.

        Devuelve: imagen RGB del lienzo mundo con viñeta suave.
        """
        yy = np.linspace(0, 1, self.alto)[:, None]
        xx = np.linspace(0, 1, self.ancho)[None, :]
        base = np.array(FONDO, dtype=np.float32)
        factor = 1.10 - 0.28 * yy - 0.35 * ((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
        fondo = np.clip(base[None, None, :] * factor[:, :, None], 0, 255)
        img = Image.fromarray(fondo.astype(np.uint8), "RGB")
        capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        nodos_todos, aristas_todas = cargar_grafo()
        for a, b, _longitud, _unico in aristas_todas:
            p1, p2 = self.px(nodos_todos[a]), self.px(nodos_todos[b])
            if -50 <= p1[0] <= self.ancho + 50 and -50 <= p1[1] <= self.alto + 50:
                dibujo.line([p1, p2], fill=CALLE + (72,), width=1)
        nodos = self.m["nodos"]
        for a, b, _longitud, _unico in self.m["aristas"]:
            dibujo.line([self.px(nodos[a]), self.px(nodos[b])],
                        fill=CALLE + (135,), width=2)
        img.paste(Image.alpha_composite(
            img.convert("RGBA"), capa).convert("RGB"), (0, 0))
        return img

    def capa_ruta(self, ids_ruta, color=DORADO, fraccion=1.0, pulso=None):
        """Capa RGBA con una ruta de nodos dibujada con halo.

        Parámetros: ids de la ruta, color, fracción dibujada y posición
        opcional del pulso luminoso (fracción 0–1). Devuelve: RGBA mundo.
        """
        capa = Image.new("RGBA", (self.ancho, self.alto), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        puntos = [self.puntos[nodo] for nodo in ids_ruta]
        if len(puntos) < 2:
            return capa
        acum = [0.0]
        for p1, p2 in zip(puntos, puntos[1:]):
            acum.append(acum[-1] + math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
        objetivo = acum[-1] * min(1.0, max(0.0, fraccion))
        parcial = [puntos[0]]
        for i in range(1, len(puntos)):
            if acum[i] <= objetivo:
                parcial.append(puntos[i])
            else:
                tramo = acum[i] - acum[i - 1] or 1.0
                u = (objetivo - acum[i - 1]) / tramo
                parcial.append((interpolar(puntos[i - 1][0], puntos[i][0], u),
                                interpolar(puntos[i - 1][1], puntos[i][1], u)))
                break
        if len(parcial) >= 2:
            dibujo.line(parcial, fill=color + (90,), width=13, joint="curve")
            dibujo.line(parcial, fill=color + (255,), width=6, joint="curve")
            dibujo.line(parcial, fill=(255, 240, 200, 255), width=2,
                        joint="curve")
        if pulso is not None and 0 <= pulso <= 1:
            # Punto del pulso sobre la ruta completa.
            meta = acum[-1] * pulso
            i = next(i for i in range(1, len(acum)) if acum[i] >= meta)
            tramo = acum[i] - acum[i - 1] or 1.0
            u = (meta - acum[i - 1]) / tramo
            x = interpolar(puntos[i - 1][0], puntos[i][0], u)
            y = interpolar(puntos[i - 1][1], puntos[i][1], u)
            for radio, alfa in ((44, 60), (26, 130), (12, 255)):
                dibujo.ellipse([x - radio, y - radio, x + radio, y + radio],
                               fill=(255, 226, 150, alfa))
        return capa

    def capa_circulo(self, radio_m):
        """Capa con el círculo de la zona (radio en metros) en dorado."""
        capa = Image.new("RGBA", (self.ancho, self.alto), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(capa)
        cx, cy = self.centro_px
        r = radio_m * self.escala
        dibujo.ellipse([cx - r, cy - r, cx + r, cy + r],
                       outline=DORADO + (220,), width=5)
        return capa

    def vista(self, centro, ancho_vista, capas, destino_ancho, destino_alto):
        """Recorta el mundo con la cámara pedida y compone las capas.

        Parámetros: centro (x, y) mundo, ancho visible en px mundo, capas
        RGBA mundo y tamaño destino. Devuelve: imagen RGB destino.
        """
        alto_vista = ancho_vista * destino_alto / destino_ancho
        x0 = round(centro[0] - ancho_vista / 2)
        y0 = round(centro[1] - alto_vista / 2)
        img = Image.new("RGBA", (round(ancho_vista), round(alto_vista)),
                        FONDO + (255,))
        recorte = (max(0, x0), max(0, y0),
                   min(self.ancho, x0 + round(ancho_vista)),
                   min(self.alto, y0 + round(alto_vista)))
        destino = (recorte[0] - x0, recorte[1] - y0)
        img.alpha_composite(self.base.crop(recorte).convert("RGBA"), destino)
        for capa in capas:
            img.alpha_composite(capa.crop(recorte), destino)
        return img.convert("RGB").resize((destino_ancho, destino_alto),
                                          Image.LANCZOS)

    def a_panel(self, punto, centro, ancho_vista, panel):
        """Convierte un punto mundo a coordenadas del panel en pantalla."""
        ancho_panel = panel[2] - panel[0]
        alto_panel = panel[3] - panel[1]
        alto_vista = ancho_vista * alto_panel / ancho_panel
        x = panel[0] + (punto[0] - (centro[0] - ancho_vista / 2)) \
            / ancho_vista * ancho_panel
        y = panel[1] + (punto[1] - (centro[1] - alto_vista / 2)) \
            / alto_vista * alto_panel
        return (x, y)

    def metros_por_pixel_panel(self, ancho_vista, panel):
        """Metros reales que representa un píxel del panel con esta cámara."""
        return (ancho_vista / self.escala) / (panel[2] - panel[0])


# ---------------------------------------------------------------- escena

_LOGO = None
_TARJETA = None


def logo():
    """Logo v2 dorado de cabecera (cacheado), alto 118 px."""
    global _LOGO
    if _LOGO is None:
        _LOGO = cargar_logo(118)
    return _LOGO


def tarjeta_oficial():
    """Tarjeta canónica de suscripción, exacta, 1080×1920 (cacheada)."""
    global _TARJETA
    if _TARJETA is None:
        for candidata in (AQUI / "assets" / "tarjeta-suscripcion-oficial.png",
                          AQUI / "tarjeta-suscripcion-oficial.png"):
            if candidata.exists():
                _TARJETA = Image.open(candidata).convert("RGB")
                break
        else:
            raise FileNotFoundError("tarjeta-suscripcion-oficial.png no encontrada")
    return _TARJETA


def cabecera_serie(lienzo):
    """Cabecera fija: logo v2, serie 11/14 y pastilla de herramientas."""
    img_logo = logo()
    lienzo.paste(img_logo, (MARGEN, 24), img_logo)
    dibujo = ImageDraw.Draw(lienzo)
    x = MARGEN + img_logo.width + 24
    texto_en(dibujo, x, 30, "REOX LAB", fuente(46, "ExtraBold"), DORADO)
    texto_en(dibujo, x + 2, 92, "ALGORITMOS EN MORELIA · 11/14",
             fuente(29, "SemiBold"), CREMA)
    pastilla(dibujo, ANCHO - MARGEN, 34, "Simulado con Python / NumPy",
             fuente(27, "SemiBold"), DORADO, ancla="ra", relleno_x=18)
    dibujo.rectangle([0, 164, ANCHO, 168], fill=VINO)


def titulo(lienzo, linea1, linea2, color2, avance=1.0):
    """Título de acto en dos líneas bajo la cabecera, con entrada suave."""
    dibujo = ImageDraw.Draw(lienzo)
    dy = round((1 - suavizar(avance)) * 10)
    texto_en(dibujo, MARGEN, 180 + dy, linea1, fuente(53, "ExtraBold"), CREMA)
    texto_en(dibujo, MARGEN, 244 + dy, linea2, fuente(53, "ExtraBold"), color2)


def pegar_panel(lienzo, imagen, panel, borde=(58, 84, 112)):
    """Pega una imagen en un panel con esquinas redondeadas y borde."""
    ancho, alto = panel[2] - panel[0], panel[3] - panel[1]
    mascara = Image.new("L", (ancho, alto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, ancho - 1, alto - 1],
                                              radius=26, fill=255)
    lienzo.paste(imagen, (panel[0], panel[1]), mascara)
    ImageDraw.Draw(lienzo).rounded_rectangle(
        [panel[0], panel[1], panel[2] - 1, panel[3] - 1],
        radius=26, outline=borde, width=3)


def pin(dibujo, x, y, color, escala=1.0):
    """Pin de lugar: anillo crema, núcleo de color y tallo hacia el punto."""
    r = 17 * escala
    cy = y - 44 * escala
    dibujo.line([x, y, x, cy + r * 0.6], fill=CREMA,
                width=max(2, round(4 * escala)))
    dibujo.ellipse([x - r, cy - r, x + r, cy + r], fill=color, outline=CREMA,
                   width=max(2, round(4 * escala)))
    dibujo.ellipse([x - r * 0.38, cy - r * 0.38, x + r * 0.38, cy + r * 0.38],
                   fill=CREMA)
    dibujo.ellipse([x - 5, y - 5, x + 5, y + 5], fill=CREMA)


def etiqueta_lugar(dibujo, punto, texto, color, desplazamiento, panel):
    """Pastilla de lugar con línea guía hasta su punto, dentro del panel."""
    fnt = fuente(31, "Bold")
    ancho = ancho_texto(dibujo, texto, fnt) + 40
    alto = 58
    x0 = min(max(punto[0] + desplazamiento[0], panel[0] + 14),
             panel[2] - 14 - ancho)
    y0 = min(max(punto[1] + desplazamiento[1], panel[1] + 14),
             panel[3] - 14 - alto)
    centro = (x0 + ancho / 2, y0 + alto / 2)
    dibujo.line([punto, centro], fill=color, width=3)
    dibujo.ellipse([punto[0] - 6, punto[1] - 6, punto[0] + 6, punto[1] + 6],
                   fill=color, outline=CREMA, width=2)
    pastilla(dibujo, x0, y0, texto, fnt, color, alto=alto)


def adornos_mapa(lienzo, mundo, centro, ancho_vista, panel, leyenda):
    """Escala «500 m», flecha de norte y leyenda dentro del mapa."""
    dibujo = ImageDraw.Draw(lienzo)
    mpp = mundo.metros_por_pixel_panel(ancho_vista, panel)
    px_500 = 500 / mpp
    x0, y0 = panel[0] + 30, panel[3] - 44
    dibujo.rectangle([x0 - 12, y0 - 34, x0 + px_500 + 12, y0 + 16],
                     fill=(8, 18, 30))
    dibujo.rectangle([x0, y0, x0 + px_500 / 2, y0 + 8], fill=CREMA)
    dibujo.rectangle([x0 + px_500 / 2, y0, x0 + px_500, y0 + 8], fill=DORADO)
    texto_en(dibujo, x0 + px_500 / 2, y0 - 32, "500 m",
             fuente(26, "SemiBold"), CREMA, ancla="ma")
    nx, ny = panel[2] - 52, panel[1] + 58
    dibujo.ellipse([nx - 30, ny - 30, nx + 30, ny + 30], fill=(8, 18, 30),
                   outline=(58, 84, 112), width=2)
    dibujo.polygon([(nx, ny - 20), (nx - 9, ny + 8), (nx + 9, ny + 8)],
                   fill=DORADO)
    texto_en(dibujo, nx, ny + 10, "N", fuente(24, "Bold"), CREMA, ancla="ma")
    y = panel[1] + 22
    for texto, color in leyenda:
        pastilla(dibujo, panel[0] + 22, y, texto, fuente(28, "Bold"), color,
                 alto=52, relleno_x=18)
        y += 64


def panel_inferior(lienzo):
    """Fondo del panel inferior de contadores/texto. Modifica en sitio."""
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle(INFERIOR, radius=26, fill=PANEL,
                             outline=(58, 84, 112), width=3)


def contador(lienzo, etiqueta, valor, unidad, color, progreso,
             x=MARGEN + 36, y=INFERIOR[1] + 30, ancho_barra=920):
    """Contador vivo grande con etiqueta, unidad y barra de progreso."""
    dibujo = ImageDraw.Draw(lienzo)
    texto_en(dibujo, x, y, etiqueta, fuente(31, "SemiBold"), GRIS)
    f_valor = fuente(88, "ExtraBold")
    texto_en(dibujo, x, y + 44, valor, f_valor, color)
    texto_en(dibujo, x + ancho_texto(dibujo, valor, f_valor) + 18, y + 88,
             unidad, fuente(36, "Bold"), CREMA)
    by = y + 168
    dibujo.rounded_rectangle([x, by, x + ancho_barra, by + 16], radius=8,
                             fill=(30, 48, 70))
    if progreso > 0:
        dibujo.rounded_rectangle(
            [x, by, x + max(16, ancho_barra * min(1.0, progreso)), by + 16],
            radius=8, fill=color)


def texto_inferior(lienzo, lineas, y=INFERIOR[1] + 238, tamano=35, color=CREMA):
    """Líneas de explicación en el panel inferior, centradas."""
    dibujo = ImageDraw.Draw(lienzo)
    for i, linea in enumerate(lineas):
        texto_en(dibujo, ANCHO / 2, y + i * (tamano + 12), linea,
                 fuente(tamano, "SemiBold"), color, ancla="ma")


# ---------------------------------------------------------------- matriz

def _lut_matriz():
    """Tabla de color de la matriz: cian corto, dorado medio, coral lejos."""
    paradas = [(0.0, CIAN), (0.45, (120, 220, 180)), (0.72, DORADO),
               (1.0, CORAL)]
    lut = np.zeros((256, 3), dtype=np.uint8)
    for i in range(256):
        u = i / 255
        for (u1, c1), (u2, c2) in zip(paradas, paradas[1:]):
            if u1 <= u <= u2:
                lut[i] = mezclar(c1, c2, (u - u1) / (u2 - u1))
                break
    return lut


_LUT = _lut_matriz()


def imagen_matriz(instantanea, lado, maximo_m=3400.0):
    """Imagen de la tabla de distancias coloreada por distancia.

    Parámetros: instantánea uint16 en metros, lado en píxeles y distancia
    que satura la escala. Sin ruta queda oscuro. Devuelve: imagen RGB.
    """
    valores = instantanea.astype(np.float32)
    indice = np.clip(valores / maximo_m * 255, 0, 255).astype(np.uint8)
    rgb = _LUT[indice]
    rgb[instantanea >= SIN_RUTA] = (14, 28, 44)
    img = Image.fromarray(rgb, "RGB")
    return img.resize((lado, lado), Image.LANCZOS)


def panel_matriz(lienzo, ctx, indice_foto, panel, fila=None, columna=None,
                 rotulo_fila="sales de aquí", rotulo_columna="llegas aquí"):
    """Dibuja la tabla en un panel cuadrado con rótulos y escala de color.

    Parámetros: lienzo, contexto, instantánea a mostrar, panel destino y
    fila/columna a resaltar. Modifica en sitio.
    """
    lado = min(panel[2] - panel[0], panel[3] - panel[1]) - 92
    x0 = panel[0] + (panel[2] - panel[0] - lado) // 2
    y0 = panel[1] + 92
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle(panel, radius=26, fill=PANEL,
                             outline=(58, 84, 112), width=3)
    texto_en(dibujo, panel[0] + 36, panel[1] + 28,
             "Tabla de distancias · 1 019 × 1 019",
             fuente(34, "ExtraBold"), CREMA)
    img = imagen_matriz(ctx.m["instantaneas"][indice_foto], lado)
    lienzo.paste(img, (x0, y0))
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rectangle([x0, y0, x0 + lado, y0 + lado], outline=GRIS, width=2)
    n = len(ctx.m["ids"])
    if fila is not None:
        y = y0 + fila / n * lado
        dibujo.line([x0, y, x0 + lado, y], fill=CIAN, width=4)
        pastilla(dibujo, x0 + 18, max(y0 + 14, y - 66), rotulo_fila,
                 fuente(27, "Bold"), CIAN, alto=52)
    if columna is not None:
        x = x0 + columna / n * lado
        dibujo.line([x, y0, x, y0 + lado], fill=CORAL, width=4)
        pastilla(dibujo, min(x + 18, panel[2] - 300), y0 + lado - 70,
                 rotulo_columna, fuente(27, "Bold"), CORAL, alto=52)
    # Escala de color con extremos en km (coma decimal).
    ex0, ey = x0, y0 + lado + 58
    for i in range(220):
        color = tuple(_LUT[int(i / 219 * 255)])
        dibujo.line([ex0 + i, ey, ex0 + i, ey + 16], fill=color, width=1)
    texto_en(dibujo, ex0, ey + 24, "0,0 km", fuente(26, "SemiBold"), GRIS)
    texto_en(dibujo, ex0 + 220, ey + 24, "3,4 km", fuente(26, "SemiBold"),
             GRIS, ancla="ra")
    pastilla(dibujo, panel[2] - 36, ey - 12, "oscuro = sin ruta aún",
             fuente(27, "Bold"), GRIS, ancla="ra", alto=52)
    texto_en(dibujo, ANCHO / 2, panel[3] - 62,
             "la diagonal brillante es cero: ya estás ahí",
             fuente(30, "SemiBold"), GRIS, ancla="ma")


# ---------------------------------------------------------------- gráficas

def area_degradada(lienzo, puntos, base_y, color):
    """Área bajo una curva con degradado vertical semitransparente."""
    if len(puntos) < 2:
        return
    x0 = int(min(p[0] for p in puntos))
    x1 = int(max(p[0] for p in puntos)) + 1
    y0 = int(min(p[1] for p in puntos))
    mascara = Image.new("L", (x1 - x0, int(base_y) - y0 + 1), 0)
    poligono = [(p[0] - x0, p[1] - y0) for p in puntos]
    poligono += [(puntos[-1][0] - x0, base_y - y0),
                 (puntos[0][0] - x0, base_y - y0)]
    ImageDraw.Draw(mascara).polygon(poligono, fill=255)
    alto = mascara.height
    degradado = np.linspace(120, 12, alto)[:, None] * np.ones((1, mascara.width))
    alfa = (np.array(mascara, dtype=np.float32) / 255 * degradado).astype(np.uint8)
    capa = Image.new("RGBA", mascara.size, color + (0,))
    capa.putalpha(Image.fromarray(alfa, "L"))
    lienzo.paste(Image.alpha_composite(
        lienzo.crop((x0, y0, x1, y0 + alto)).convert("RGBA"), capa).convert("RGB"),
        (x0, y0))


def marcador(dibujo, x, y, color):
    """Marcador de dato: anillo crema con núcleo de color. Modifica en sitio."""
    dibujo.ellipse([x - 13, y - 13, x + 13, y + 13], fill=CREMA)
    dibujo.ellipse([x - 8, y - 8, x + 8, y + 8], fill=color)


def grafica_resueltos(lienzo, ctx, progreso):
    """Gráfica premium: % de pares resueltos contra rondas (intermedios).

    Parámetros: lienzo, contexto y progreso de dibujo (0–1). Ejes con
    coma decimal y unidades, rejilla, área degradada, halo, marcadores
    anillo+núcleo y etiquetas directas. Modifica en sitio.
    """
    caja = (MARGEN, 316, ANCHO - MARGEN, 1500)
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle(caja, radius=26, fill=PANEL,
                             outline=(58, 84, 112), width=3)
    texto_en(dibujo, MARGEN + 36, 348, "La tabla se llena por rondas",
             fuente(38, "ExtraBold"), CREMA)
    pastilla(dibujo, ANCHO - MARGEN - 36, 342, "96,0 % con ruta",
             fuente(32, "ExtraBold"), DORADO, ancla="ra", alto=58)
    gx0, gy0, gx1, gy1 = 196, 500, 972, 1240
    dibujo.rounded_rectangle([gx0 - 18, gy0 - 18, gx1 + 18, gy1 + 18],
                             radius=18, fill=PANEL_CLARO)
    x_max, y_max = 1019.0, 100.0

    def a_px(x, y):
        """Convierte (ronda, % resuelto) a píxeles de la gráfica."""
        return (gx0 + x / x_max * (gx1 - gx0), gy1 - y / y_max * (gy1 - gy0))

    for xv in (0, 250, 500, 750, 1019):
        px, _ = a_px(xv, 0)
        dibujo.line([px, gy0, px, gy1], fill=(44, 68, 94), width=2)
        texto_en(dibujo, px, gy1 + 26, fmt_numero(xv),
                 fuente(28, "SemiBold"), GRIS, ancla="ma")
    for yv in (0, 25, 50, 75, 100):
        _, py = a_px(0, yv)
        dibujo.line([gx0, py, gx1, py], fill=(44, 68, 94), width=2)
        texto_en(dibujo, gx0 - 24, py - 17, f"{yv},0", fuente(28, "SemiBold"),
                 GRIS, ancla="ra")
    dibujo.line([gx0, gy1, gx1, gy1], fill=GRIS, width=3)
    dibujo.line([gx0, gy0, gx0, gy1], fill=GRIS, width=3)
    texto_en(dibujo, (gx0 + gx1) / 2, gy1 + 68,
             "cruces probados como atajo (rondas)",
             fuente(31, "Bold"), CREMA, ancla="ma")
    rotulo = Image.new("RGBA", (620, 44), (0, 0, 0, 0))
    ImageDraw.Draw(rotulo).text((310, 22), "pares con ruta (%)",
                                font=fuente(31, "Bold"), fill=CREMA,
                                anchor="mm")
    girado = rotulo.rotate(90, expand=True)
    lienzo.paste(girado, (58, (gy0 + gy1) // 2 - 310), girado)
    dibujo = ImageDraw.Draw(lienzo)
    xs, ys = ctx.curva_resueltos
    n = max(2, int(len(xs) * min(1.0, progreso)))
    puntos = [a_px(x, y) for x, y in zip(xs[:n], ys[:n])]
    area_degradada(lienzo, puntos, gy1, CIAN)
    dibujo = ImageDraw.Draw(lienzo)
    if len(puntos) >= 2:
        dibujo.line(puntos, fill=mezclar(CIAN, FONDO, 0.45), width=11,
                    joint="curve")
        dibujo.line(puntos, fill=CIAN, width=5, joint="curve")
    if progreso >= 0.98:
        ex, ey = a_px(xs[-1], ys[-1])
        marcador(dibujo, ex, ey, DORADO)
        pastilla(dibujo, ex - 16, ey - 84, "996 067 pares · 96,0 %",
                 fuente(30, "Bold"), DORADO, ancla="ra", alto=56)
        mx, my = a_px(ctx.ronda_mitad, 50.0)
        marcador(dibujo, mx, my, CORAL)
        dibujo.line([(mx, my), (mx - 130, my + 120)], fill=CORAL, width=3)
        pastilla(dibujo, mx - 130, my + 128,
                 f"mitad en la ronda {fmt_numero(ctx.ronda_mitad)}",
                 fuente(30, "Bold"), CORAL, ancla="ma", alto=56)
        texto_en(dibujo, ANCHO / 2, 1408,
                 "Media 1,41 km · mayor 3,33 km · 0 errores contra Dijkstra",
                 fuente(33, "ExtraBold"), DORADO, ancla="ma")


def barras_trabajo(lienzo, ctx, progreso):
    """Barras premium del trabajo elemental, misma escala lineal.

    Parámetros: lienzo, contexto y progreso de crecimiento (0–1).
    Dijkstra repetido en cian contra Floyd-Warshall en coral, eje en
    millones de operaciones contadas con coma decimal. Modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    texto_en(dibujo, MARGEN + 36, INFERIOR[1] + 28,
             "Trabajo contado (millones de operaciones)",
             fuente(31, "ExtraBold"), CREMA)
    gx0, gx1 = 312, 972
    x_max = 1200.0
    for xv in (0, 300, 600, 900, 1200):
        px = gx0 + xv / x_max * (gx1 - gx0)
        dibujo.line([px, INFERIOR[1] + 96, px, INFERIOR[1] + 268],
                    fill=(44, 68, 94), width=2)
        texto_en(dibujo, px, INFERIOR[1] + 276, f"{xv},0",
                 fuente(26, "SemiBold"), GRIS, ancla="ma")
    filas = [
        ("Dijkstra ×1 019", 1.82, CIAN, "1,82 millones de calles"),
        ("Floyd-Warshall", 1058.09, CORAL, "1 058 millones de comparaciones"),
    ]
    for i, (nombre, valor, color, etiqueta) in enumerate(filas):
        y = INFERIOR[1] + 104 + i * 84
        texto_en(dibujo, gx0 - 20, y + 8, nombre, fuente(27, "Bold"),
                 color, ancla="ra")
        ancho = max(6, valor / x_max * (gx1 - gx0) * suavizar(progreso))
        dibujo.rounded_rectangle([gx0, y, gx0 + ancho, y + 46], radius=12,
                                 fill=mezclar(color, FONDO, 0.35))
        dibujo.rounded_rectangle([gx0, y, gx0 + ancho, y + 46], radius=12,
                                 outline=color, width=3)
        if progreso > 0.85:
            if i == 0:
                pastilla(dibujo, gx0 + 24, y - 8, etiqueta,
                         fuente(28, "Bold"), CIAN, alto=52)
            else:
                pastilla(dibujo, gx0 + ancho - 16, y - 8, etiqueta,
                         fuente(28, "Bold"), CORAL, ancla="ra", alto=52)


# ---------------------------------------------------------------- actos

class Contexto:
    """Estado compartido del render: medición, mundo, cifras y curvas."""

    def __init__(self):
        """Mide el modelo, construye el mundo y precalcula lo animable."""
        self.m = medir()
        self.mundo = Mundo(self.m)
        ids = self.m["ids"]
        pares = len(ids) * (len(ids) - 1)
        resueltos = self.m["resueltos_por_ronda"]
        self.curva_resueltos = (
            list(range(len(resueltos))),
            [100.0 * r / pares for r in resueltos])
        self.ronda_mitad = next(
            i for i, r in enumerate(resueltos) if r >= pares / 2)
        mejoras = self.m["mejoras_por_ronda"]
        self.mejoras_acumuladas = list(np.cumsum([0] + mejoras))
        atajo = self.m["atajo"]
        self.ruta_atajo = [ids[i] for i in atajo["ruta"]]
        self.ruta_ik = [ids[i] for i in reconstruir_ruta(
            self.m["siguiente"], atajo["i"], atajo["k"])]
        self.ruta_kj = [ids[i] for i in reconstruir_ruta(
            self.m["siguiente"], atajo["k"], atajo["j"])]
        self.ruta_mayor = [ids[i] for i in self.m["par_maximo"]["ruta"]]
        self.centro_mundo = (self.mundo.ancho / 2, self.mundo.alto / 2)


def camara(centro_a, centro_b, ancho_a, ancho_b, u):
    """Cámara interpolada con easing entre dos encuadres."""
    s = suavizar(u)
    centro = (interpolar(centro_a[0], centro_b[0], s),
              interpolar(centro_a[1], centro_b[1], s))
    return centro, interpolar(ancho_a, ancho_b, s)


def mapa_en_panel(lienzo, ctx, centro, ancho_vista, capas, leyenda,
                  panel=MAPA, pines=()):
    """Compone el mapa en su panel con pines, etiquetas y adornos.

    Parámetros: lienzo, contexto, cámara, capas mundo, leyenda, panel y
    pines (punto mundo, texto, color, desplazamiento). Modifica en sitio.
    """
    mundo = ctx.mundo
    imagen = mundo.vista(centro, ancho_vista, capas,
                         panel[2] - panel[0], panel[3] - panel[1])
    pegar_panel(lienzo, imagen, panel)
    dibujo = ImageDraw.Draw(lienzo)
    for punto_mundo, texto, color, desplazamiento in pines:
        punto = mundo.a_panel(punto_mundo, centro, ancho_vista, panel)
        if panel[0] + 30 <= punto[0] <= panel[2] - 30 and \
                panel[1] + 70 <= punto[1] <= panel[3] - 30:
            pin(dibujo, *punto, color)
            if texto:
                etiqueta_lugar(dibujo, punto, texto, color, desplazamiento,
                               panel)
    adornos_mapa(lienzo, mundo, centro, ancho_vista, panel, leyenda)


def fotograma(t, ctx):
    """Fotograma completo del vídeo en el instante t (segundos).

    Actos: gancho, problema, tabla casi vacía, atajo k, código, prueba
    medida, uso/veredicto, leyenda DISTANCIAS y tarjeta oficial exacta.
    """
    mundo, m = ctx.mundo, ctx.m
    atajo = m["atajo"]
    ids = m["ids"]
    punto_i = mundo.puntos[ids[atajo["i"]]]
    punto_k = mundo.puntos[ids[atajo["k"]]]
    punto_j = mundo.puntos[ids[atajo["j"]]]

    if t >= 57.2:
        tarjeta = tarjeta_oficial().copy()
        if t < 57.5:
            tarjeta = Image.blend(fotograma_leyenda(ctx), tarjeta,
                                  suavizar((t - 57.2) / 0.3))
        return tarjeta
    if t >= 54.6:
        return fotograma_leyenda(ctx)

    lienzo = Image.new("RGB", (ANCHO, ALTO), CARBON)
    cabecera_serie(lienzo)
    n_fotos = len(m["instantaneas"])

    if t < 3.5:
        # Gancho: la tabla llenándose a toda velocidad + promesa.
        u = t / 3.5
        indice = min(n_fotos - 1, int(suavizar(u) * n_fotos))
        titulo(lienzo, "¿Cuánto hay de aquí", "a cualquier cruce?", DORADO,
               avance=min(1, t / 0.5))
        panel_matriz(lienzo, ctx, indice, MAPA)
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Más de un millón de pares de cruces",
                                "en el centro de Morelia.",
                                "Una sola tabla los resuelve todos."],
                       y=INFERIOR[1] + 52, tamano=40)
    elif t < 10.0:
        # El problema real: 1 019 cruces, 1 037 342 pares ida y vuelta.
        u = (t - 3.5) / 6.5
        centro, ancho = camara(mundo.centro_px, ctx.centro_mundo,
                               1500, 2750, u)
        capas = [mundo.capa_circulo(1100.0)] if t > 5.0 else []
        titulo(lienzo, "El problema: todas", "las distancias", DORADO,
               avance=min(1, (t - 3.5) / 0.5))
        mapa_en_panel(lienzo, ctx, centro, ancho, capas,
                      [("zona · radio 1 100 m", DORADO)],
                      pines=[(mundo.centro_px, "Catedral", DORADO,
                              (-320, 60))])
        panel_inferior(lienzo)
        contador(lienzo, "Pares de cruces (ida y vuelta por separado)",
                 fmt_numero(int(suavizar(u) * 1037342)), "pares", DORADO, u)
        texto_inferior(lienzo, ["1 019 cruces reales a 1 100 m de la Catedral.",
                                "¿Cuánto hay de cada uno a cada otro?"])
    elif t < 21.0:
        # Qué hace A: la tabla empieza casi vacía, solo calle directa.
        u = (t - 10.0) / 11.0
        titulo(lienzo, "Floyd-Warshall: la tabla", "empieza casi vacía", CIAN,
               avance=min(1, (t - 10.0) / 0.5))
        panel_matriz(lienzo, ctx, 0, MAPA,
                     fila=atajo["i"] if t > 13.0 else None,
                     columna=atajo["j"] if t > 15.5 else None)
        panel_inferior(lienzo)
        contador(lienzo, "Pares conocidos al inicio (calle directa)",
                 fmt_numero(int(suavizar(min(1, u * 1.6)) * 1845)),
                 "de 1 037 342", CIAN, 1845 / 1037342)
        if t < 15.5:
            texto_inferior(lienzo, ["Cada fila sale de un cruce y cada",
                                    "columna llega a otro."])
        else:
            texto_inferior(lienzo, ["Solo se anota la calle directa: 1 845 pares.",
                                    "El resto de la tabla está por resolver."])
    elif t < 32.0:
        # Qué hace B: cada cruce prueba ser atajo; rondas aceleradas.
        u = (t - 21.0) / 11.0
        titulo(lienzo, "¿Conviene pasar", "por este cruce?", CORAL,
               avance=min(1, (t - 21.0) / 0.5))
        if t < 26.5:
            # El atajo concreto sobre el mapa: i -> k -> j.
            avance_ruta = suavizar((t - 21.6) / 3.6)
            capas = [mundo.capa_ruta(ctx.ruta_ik, CIAN,
                                     fraccion=min(1, avance_ruta * 2)),
                     mundo.capa_ruta(ctx.ruta_kj, CORAL,
                                     fraccion=max(0, avance_ruta * 2 - 1))]
            centro = ((punto_i[0] + punto_j[0]) / 2,
                      (punto_i[1] + punto_j[1]) / 2)
            mapa_en_panel(lienzo, ctx, centro, 2400, capas,
                          [("hasta el atajo k", CIAN),
                           ("desde el atajo k", CORAL)],
                          pines=[(punto_i, "salida", CIAN, (-260, 56)),
                                 (punto_k, "atajo k", DORADO, (-340, -150)),
                                 (punto_j, "llegada", CORAL, (50, 50))])
            panel_inferior(lienzo)
            if np.isfinite(atajo["antes_m"]):
                texto_inferior(
                    lienzo,
                    ["Si pasar por k acorta el viaje, la",
                     f"casilla mejora: {fmt_km(atajo['antes_m'] / 1000)} km "
                     f"→ {fmt_km(atajo['despues_m'] / 1000)} km."],
                    y=INFERIOR[1] + 84, tamano=40)
            else:
                texto_inferior(
                    lienzo,
                    ["Sin calle directa no había ruta anotada;",
                     f"pasando por k aparecen {fmt_km(atajo['despues_m'] / 1000)} km."],
                    y=INFERIOR[1] + 84, tamano=40)
        else:
            # Rondas aceleradas: la matriz se llena y cuentan las mejoras.
            u2 = (t - 26.5) / 5.5
            indice = min(n_fotos - 1, int(suavizar(u2) * n_fotos))
            ronda = min(1019, int(suavizar(u2) * 1019))
            panel_matriz(lienzo, ctx, indice, MAPA,
                         fila=ronda if ronda < 1019 else None,
                         columna=ronda if ronda < 1019 else None,
                         rotulo_fila="ronda k", rotulo_columna="ronda k")
            panel_inferior(lienzo)
            contador(lienzo, "Mejoras de casillas al probar atajos",
                     fmt_numero(int(ctx.mejoras_acumuladas[ronda])),
                     "mejoras", CORAL, ronda / 1019)
            texto_inferior(lienzo, ["Cada cruce toma su turno como atajo:",
                                    "1 019 rondas y la tabla queda completa."])
    elif t < 38.0:
        # Código breve a mitad, traducido línea a línea.
        titulo(lienzo, "Todo el algoritmo", "en tres líneas", DORADO,
               avance=min(1, (t - 32.0) / 0.5))
        panel_matriz(lienzo, ctx, n_fotos - 1, MAPA)
        velo = Image.new("RGBA", (MAPA[2] - MAPA[0], MAPA[3] - MAPA[1]),
                         (5, 10, 18, 165))
        zona = lienzo.crop(MAPA).convert("RGBA")
        lienzo.paste(Image.alpha_composite(zona, velo).convert("RGB"),
                     (MAPA[0], MAPA[1]))
        dibujo = ImageDraw.Draw(lienzo)
        tarjeta = (MARGEN, 600, ANCHO - MARGEN, 1460)
        dibujo.rounded_rectangle(tarjeta, radius=28, fill=(10, 20, 34),
                                 outline=DORADO, width=3)
        texto_en(dibujo, MARGEN + 40, 676, "La tabla d, ronda a ronda:",
                 fuente(36, "ExtraBold"), CREMA)
        f_mono = fuente_mono(38)
        lineas = [
            ("for k in cruces:", CIAN,
             "«cada cruce prueba ser el atajo»"),
            ("    via_k = d[:, k] + d[k, :]", CREMA,
             "«suma llegar a k más salir de k»"),
            ("    d = minimo(d, via_k)", CREMA,
             "«quédate con lo más corto»"),
        ]
        y = 770
        for codigo, color, traduccion in lineas:
            texto_en(dibujo, MARGEN + 40, y, codigo, f_mono, color)
            texto_en(dibujo, MARGEN + 40, y + 54, traduccion,
                     fuente(33, "SemiBold"), GRIS)
            y += 168
        pastilla(dibujo, ANCHO / 2, 1330,
                 "1 019 rondas · 3 805 220 mejoras",
                 fuente(32, "ExtraBold"), DORADO, ancla="ma", alto=62)
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["Tres líneas y un millón de pares",
                                "quedan resueltos de una vez."],
                       y=INFERIOR[1] + 84, tamano=40)
    elif t < 47.0:
        # Prueba medida: la curva de llenado con sus cifras.
        titulo(lienzo, "La prueba medida", "en el centro real", DORADO,
               avance=min(1, (t - 38.0) / 0.5))
        grafica_resueltos(lienzo, ctx, suavizar((t - 38.6) / 4.2))
        panel_inferior(lienzo)
        texto_inferior(lienzo, ["996 067 pares con ruta (96,0 %); el",
                                "resto queda sin ruta dentro del recorte",
                                "por los sentidos únicos."],
                       y=INFERIOR[1] + 52, tamano=40)
    else:
        # Para qué sirve + veredicto honesto con barras de trabajo.
        u = (t - 47.0) / 7.6
        pulso = (t - 47.4) / 5.6
        capas = [mundo.capa_ruta(ctx.ruta_mayor, DORADO, 1.0,
                                 pulso=pulso if 0 <= pulso <= 1 else None)]
        centro = (ctx.centro_mundo[0] + 70 * math.sin(u * math.pi),
                  ctx.centro_mundo[1])
        titulo(lienzo, "¿Cuándo conviene", "la tabla completa?", DORADO,
               avance=min(1, (t - 47.0) / 0.5))
        mapa_en_panel(lienzo, ctx, centro, 2750, capas,
                      [("ruta mayor · 3,33 km", DORADO),
                       ("tablas así sirven a repartos y redes", CIAN)])
        panel_inferior(lienzo)
        barras_trabajo(lienzo, ctx, (t - 47.4) / 2.4)
    return lienzo


def fotograma_leyenda(ctx):
    """Leyenda grande de palabra clave DISTANCIAS, antes de la tarjeta."""
    lienzo = Image.new("RGB", (ANCHO, ALTO), (24, 10, 16))
    halo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse([-320, 420, ANCHO + 320, 1560],
                                 fill=VINO + (110,))
    halo = halo.filter(ImageFilter.GaussianBlur(160))
    lienzo.paste(Image.alpha_composite(lienzo.convert("RGBA"), halo)
                 .convert("RGB"), (0, 0))
    cabecera_serie(lienzo)
    dibujo = ImageDraw.Draw(lienzo)
    texto_en(dibujo, ANCHO / 2, 560, "Comenta", fuente(104, "ExtraBold"),
             CREMA, ancla="ma")
    pastilla(dibujo, ANCHO / 2, 700, "DISTANCIAS",
             fuente(104, "ExtraBold"), DORADO, fondo=DORADO,
             texto_color=(24, 10, 16), ancla="ma", relleno_x=56, alto=196)
    texto_en(dibujo, ANCHO / 2, 990, "y te compartimos la simulación",
             fuente(56, "ExtraBold"), CREMA, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1076, "y su código público en GitHub",
             fuente(56, "ExtraBold"), CREMA, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1230,
             "Veredicto: tabla completa sí, pero en calles",
             fuente(36, "SemiBold"), GRIS, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1282,
             "dispersas Dijkstra repetido trabaja 582× menos.",
             fuente(36, "SemiBold"), GRIS, ancla="ma")
    return lienzo


# ---------------------------------------------------------------- salidas

def sonido_eventos(ruta):
    """Genera la pista de sonido de eventos (sintetizada, suave) en WAV.

    Blips al fijar el problema, campana al completarse la tabla y golpe
    suave en el veredicto. La música es una pista aparte que se mezcla
    al final; esto no es la pista musical.
    """
    sr = 48_000
    pista = np.zeros(int(DURACION_S * sr), dtype=np.float32)

    def tono(inicio, frecuencia, duracion, volumen, decaimiento=6.0):
        """Suma un tono senoidal con envolvente exponencial a la pista."""
        n = int(duracion * sr)
        tt = np.arange(n) / sr
        envolvente = np.exp(-decaimiento * tt) * np.minimum(1, tt * 200)
        i0 = int(inicio * sr)
        pista[i0:i0 + n] += (volumen * envolvente
                             * np.sin(2 * np.pi * frecuencia * tt)
                             ).astype(np.float32)

    tono(5.2, 880, 0.35, 0.16)           # círculo de la zona
    tono(24.0, 1175, 0.5, 0.16)          # atajo encontrado
    tono(31.6, 1318, 0.7, 0.20)          # tabla completa
    tono(32.0, 1760, 0.7, 0.14)
    tono(44.6, 1568, 0.6, 0.16)          # prueba medida
    tono(52.0, 196, 0.9, 0.22, decaimiento=4.0)   # veredicto
    tono(54.7, 1046, 0.5, 0.14)          # leyenda DISTANCIAS
    pcm = np.clip(pista, -1, 1)
    estereo = np.stack([pcm, pcm], axis=1)
    with open(ruta, "wb") as f:
        datos = (estereo * 32767).astype("<i2").tobytes()
        f.write(b"RIFF" + (36 + len(datos)).to_bytes(4, "little") + b"WAVEfmt ")
        f.write((16).to_bytes(4, "little") + (1).to_bytes(2, "little")
                + (2).to_bytes(2, "little") + sr.to_bytes(4, "little")
                + (sr * 4).to_bytes(4, "little") + (4).to_bytes(2, "little")
                + (16).to_bytes(2, "little") + b"data"
                + len(datos).to_bytes(4, "little") + datos)


def portada(ctx):
    """Portada 1080×1920: tabla llena y cifra héroe."""
    img = fotograma(3.2, ctx)
    dibujo = ImageDraw.Draw(img)
    dibujo.rounded_rectangle([MARGEN, 1560, ANCHO - MARGEN, 1840], radius=28,
                             fill=(8, 18, 30), outline=DORADO, width=3)
    texto_en(dibujo, ANCHO / 2, 1596, "Floyd-Warshall en Morelia",
             fuente(52, "ExtraBold"), CREMA, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1676, "1 037 342 pares de cruces",
             fuente(52, "ExtraBold"), DORADO, ancla="ma")
    texto_en(dibujo, ANCHO / 2, 1756, "todas las distancias de una vez",
             fuente(38, "SemiBold"), GRIS, ancla="ma")
    return img


def mosaico(ctx):
    """Mosaico 4×2 de fotogramas clave para leer el diseño de un vistazo."""
    instantes = [1.5, 6.0, 15.0, 24.0, 35.0, 42.0, 50.0, 56.0]
    hoja = Image.new("RGB", (4 * 540, 2 * 960), CARBON)
    for i, t in enumerate(instantes):
        mini = fotograma(t, ctx).resize((540, 960), Image.LANCZOS)
        hoja.paste(mini, ((i % 4) * 540, (i // 4) * 960))
    return hoja


def renderizar_video(ctx, ruta_video, ruta_eventos):
    """Renderiza los 1 800 fotogramas y los codifica con ffmpeg (H.264)."""
    sonido_eventos(ruta_eventos)
    comando = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ANCHO}x{ALTO}",
        "-r", str(FPS), "-i", "-",
        "-i", str(ruta_eventos),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-t", str(DURACION_S), str(ruta_video),
    ]
    proceso = subprocess.Popen(comando, stdin=subprocess.PIPE)
    total = int(DURACION_S * FPS)
    for i in range(total):
        proceso.stdin.write(fotograma(i / FPS, ctx).tobytes())
        if i % 300 == 0:
            print(f"fotograma {i}/{total}", flush=True)
    proceso.stdin.close()
    proceso.wait()
    if proceso.returncode != 0:
        raise RuntimeError("ffmpeg falló al codificar el vídeo")


def mezclar_musica(ruta_video, ruta_musica, ruta_final):
    """Mezcla música + eventos y normaliza el conjunto a -14 LUFS."""
    filtro = (
        "[1:a]atrim=0:60,afade=t=out:st=57.4:d=2.4,volume=0.92[mus];"
        "[0:a][mus]amix=inputs=2:duration=first:normalize=0,"
        "loudnorm=I=-15.6:TP=-1.5:LRA=11,volume=-0.4dB,"
        "alimiter=limit=0.84:level=false[a]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(ruta_video),
         "-i", str(ruta_musica), "-filter_complex", filtro,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-t", str(DURACION_S),
         str(ruta_final)], check=True)


def main():
    """Punto de entrada: --rapido para diseño, o render completo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rapido", action="store_true",
                        help="solo fotogramas, mosaico y portada")
    parser.add_argument("--musica", type=Path, default=None,
                        help="pista musical WAV para el vídeo final")
    args = parser.parse_args()
    ctx = Contexto()
    print("atajo:", ctx.m["atajo"]["antes_m"], "->",
          ctx.m["atajo"]["despues_m"], "ronda mitad:", ctx.ronda_mitad)
    for t in (1.5, 6.0, 15.0, 24.0, 29.0, 35.0, 42.0, 50.0, 56.0, 58.5):
        fotograma(t, ctx).save(AQUI / f"frame-t{t:04.1f}.png")
    mosaico(ctx).save(AQUI / "floyd-warshall-mosaico-v200.png")
    portada(ctx).save(AQUI / "floyd-warshall-portada-v200.png")
    print("fotogramas, mosaico y portada listos")
    if args.rapido:
        return
    sin_musica = AQUI / "floyd-warshall-9x16-v200-sin-musica.mp4"
    eventos = AQUI / "assets" / "eventos.wav"
    eventos.parent.mkdir(exist_ok=True)
    renderizar_video(ctx, sin_musica, eventos)
    print("vídeo sin música:", sin_musica)
    if args.musica:
        final = AQUI / "floyd-warshall-9x16-v200.mp4"
        mezclar_musica(sin_musica, args.musica, final)
        print("vídeo final:", final)


if __name__ == "__main__":
    main()
