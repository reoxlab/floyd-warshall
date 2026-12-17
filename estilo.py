"""Estilo visual compartido de la serie Algoritmos en Morelia (Reox Lab).

Lienzo vertical 1080×1920, colores de marca (vino, dorado, carbón),
Montserrat, logo v2 circuito dorado en cabecera, pastilla de herramientas
y tarjeta final de suscripción. Lo usan los render.py de cada vídeo.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 1080, 1920
FPS = 30
DURACION_S = 45.0

VINO = (128, 0, 30)        # #80001E
VINO_CLARO = (196, 30, 72)
DORADO = (204, 167, 87)    # #CCA757
CARBON = (19, 19, 21)      # #131315
PANEL = (26, 26, 30)
CALLE = (62, 62, 70)
BLANCO = (245, 242, 235)
GRIS = (168, 164, 155)

_RUTAS_FUENTE = [
    "/home/rixuko/.fonts/Montserrat-Variable.ttf",
    "/usr/share/fonts/truetype/montserrat/Montserrat-Regular.ttf",
]
_RUTA_MONO = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
]


def fuente(tamano, peso="Bold"):
    """Carga Montserrat en el tamaño y peso pedidos.

    Parámetros: tamaño en píxeles y peso («Regular», «SemiBold», «Bold»,
    «ExtraBold»). Devuelve: una ImageFont lista para dibujar.
    """
    for ruta in _RUTAS_FUENTE:
        if Path(ruta).exists():
            f = ImageFont.truetype(ruta, tamano)
            try:
                f.set_variation_by_name(peso)
            except Exception:
                pass  # fuente no variable: se usa tal cual
            return f
    return ImageFont.load_default()


def fuente_mono(tamano):
    """Carga una fuente monoespaciada para el fragmento de código.

    Parámetros: tamaño en píxeles. Devuelve: una ImageFont.
    """
    for ruta in _RUTA_MONO:
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tamano)
    return fuente(tamano, "Regular")


def cargar_logo(alto):
    """Carga el logo v2 circuito dorado escalado a la altura pedida.

    Parámetros: alto en píxeles. Devuelve: imagen RGBA con transparencia.
    Busca logo-v2.png junto a este archivo o en la carpeta padre.
    """
    aqui = Path(__file__).resolve().parent
    for candidata in (aqui / "logo-v2.png", aqui.parent / "logo-v2.png"):
        if candidata.exists():
            logo = Image.open(candidata).convert("RGBA")
            ancho = round(logo.width * alto / logo.height)
            logo = logo.resize((ancho, alto), Image.LANCZOS)
            # El asset es vino oscuro, invisible sobre carbón: se tiñe de
            # dorado conservando su canal alfa (circuito dorado v2).
            dorado = Image.new("RGBA", logo.size, DORADO + (255,))
            dorado.putalpha(logo.getchannel("A"))
            return dorado
    raise FileNotFoundError("logo-v2.png no encontrado")


def fmt_numero(n):
    """Formatea un entero con espacio como separador de miles (español).

    Parámetros: número entero. Devuelve: texto, p. ej. «23 560».
    """
    return f"{n:,}".replace(",", " ")


def fmt_km(km, decimales=2):
    """Formatea kilómetros con coma decimal (español).

    Parámetros: valor en km y decimales. Devuelve: texto, p. ej. «4,32».
    """
    return f"{km:.{decimales}f}".replace(".", ",")


def texto_centrado(dibujo, centro_x, y, texto, fnt, color):
    """Dibuja texto centrado horizontalmente en un punto.

    Parámetros: dibujo, x del centro, y superior, texto, fuente y color.
    Devuelve: la y inferior del texto dibujado.
    """
    caja = dibujo.textbbox((0, 0), texto, font=fnt)
    ancho = caja[2] - caja[0]
    dibujo.text((centro_x - ancho / 2 - caja[0], y - caja[1]),
                texto, font=fnt, fill=color)
    return y + (caja[3] - caja[1])


def cabecera(lienzo, pastilla):
    """Dibuja logo v2, «REOX LAB» y la pastilla de herramientas.

    Parámetros: lienzo RGB y texto de la pastilla (herramientas citadas).
    No devuelve nada; modifica el lienzo en sitio.
    """
    logo = cargar_logo(150)
    lienzo.paste(logo, (44, 34), logo)
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.text((44 + logo.width + 26, 52), "REOX LAB",
                font=fuente(58, "ExtraBold"), fill=DORADO)
    dibujo.text((44 + logo.width + 28, 124), "Algoritmos en Morelia",
                font=fuente(34, "SemiBold"), fill=GRIS)
    f_pastilla = fuente(30, "SemiBold")
    caja = dibujo.textbbox((0, 0), pastilla, font=f_pastilla)
    ancho = caja[2] - caja[0] + 44
    x1 = ANCHO - 44 - ancho
    dibujo.rounded_rectangle([x1, 196, ANCHO - 44, 252], radius=28,
                             outline=DORADO, width=2)
    dibujo.text((x1 + 22 - caja[0], 196 + 10 - caja[1]), pastilla,
                font=f_pastilla, fill=BLANCO)


def tarjeta_final(lienzo):
    """Dibuja la tarjeta de suscripción que cierra el vídeo.

    Parámetros: lienzo RGB. Logo grande, lema y cuenta; modifica en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rectangle([0, 0, ANCHO, ALTO], fill=CARBON)
    logo = cargar_logo(520)
    lienzo.paste(logo, ((ANCHO - logo.width) // 2, 330), logo)
    texto_centrado(dibujo, ANCHO // 2, 930, "REOX LAB",
                   fuente(92, "ExtraBold"), DORADO)
    texto_centrado(dibujo, ANCHO // 2, 1060, "Ciencia y tecnología sin humo",
                   fuente(46, "SemiBold"), BLANCO)
    texto_centrado(dibujo, ANCHO // 2, 1160, "@reoxlab",
                   fuente(52, "Bold"), VINO_CLARO)
    texto_centrado(dibujo, ANCHO // 2, 1300, "Suscríbete",
                   fuente(40, "Regular"), GRIS)


def tarjeta_codigo(lienzo, lineas, titulo, y0=680):
    """Dibuja la tarjeta con el fragmento de código (1–6 líneas).

    Parámetros: lienzo, líneas de código ya formateadas y título breve.
    La tarjeta ocupa la franja inferior; modifica el lienzo en sitio.
    """
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rounded_rectangle([44, y0, ANCHO - 44, y0 + 560], radius=28,
                             fill=(16, 16, 20), outline=DORADO, width=3)
    dibujo.text((84, y0 + 36), titulo, font=fuente(36, "Bold"), fill=DORADO)
    f_codigo = fuente_mono(37)
    y = y0 + 116
    for linea in lineas:
        dibujo.text((84, y), linea, font=f_codigo, fill=BLANCO)
        y += 56


class Proyeccion:
    """Proyección equirectangular de lat/lon a píxeles de un panel.

    Corrige la longitud con cos(latitud) para que el mapa no se deforme;
    encaja el recuadro dado en el panel con un margen.
    """

    def __init__(self, lat_min, lat_max, lon_min, lon_max, ancho, alto,
                 margen=36):
        """Prepara la proyección para un recuadro y tamaño de panel.

        Parámetros: límites lat/lon del recuadro, ancho/alto del panel en
        píxeles y margen interior. No devuelve nada.
        """
        self.lat_min, self.lat_max = lat_min, lat_max
        self.lon_min, self.lon_max = lon_min, lon_max
        self.ancho, self.alto = ancho, alto
        kx = math.cos(math.radians((lat_min + lat_max) / 2))
        escala_x = (ancho - 2 * margen) / ((lon_max - lon_min) * kx)
        escala_y = (alto - 2 * margen) / (lat_max - lat_min)
        self.escala = min(escala_x, escala_y)
        self.kx = kx
        self.ox = (ancho - (lon_max - lon_min) * kx * self.escala) / 2
        self.oy = (alto - (lat_max - lat_min) * self.escala) / 2

    def punto(self, lat, lon):
        """Convierte una coordenada a píxel (x, y) dentro del panel.

        Parámetros: latitud y longitud en grados.
        Devuelve: tupla (x, y) en píxeles, con y creciendo hacia abajo.
        """
        x = self.ox + (lon - self.lon_min) * self.kx * self.escala
        y = self.oy + (self.lat_max - lat) * self.escala
        return (x, y)

    def dentro(self, lat, lon):
        """Dice si una coordenada cae dentro del recuadro del panel.

        Parámetros: latitud y longitud. Devuelve: True/False.
        """
        return (self.lat_min <= lat <= self.lat_max
                and self.lon_min <= lon <= self.lon_max)


def mapa_base(nodos, aristas, proyeccion, ancho, alto):
    """Dibuja las calles del recuadro en gris sobre el fondo del panel.

    Parámetros: nodos y aristas del grafo, proyección y tamaño del panel.
    Devuelve: imagen RGB del panel con solo la red vial de fondo.
    """
    imagen = Image.new("RGB", (ancho, alto), PANEL)
    dibujo = ImageDraw.Draw(imagen)
    for a, b, _, _ in aristas:
        lat_a, lon_a = nodos[a]
        lat_b, lon_b = nodos[b]
        if not (proyeccion.dentro(lat_a, lon_a)
                or proyeccion.dentro(lat_b, lon_b)):
            continue
        dibujo.line([proyeccion.punto(lat_a, lon_a),
                     proyeccion.punto(lat_b, lon_b)], fill=CALLE, width=2)
    return imagen


def recuadro_de(nodos, ids, margen_frac=0.12):
    """Calcula el recuadro lat/lon que contiene unos nodos, con margen.

    Parámetros: nodos del grafo, ids a contener y margen como fracción
    del tamaño. Devuelve: (lat_min, lat_max, lon_min, lon_max).
    """
    lats = [nodos[i][0] for i in ids]
    lons = [nodos[i][1] for i in ids]
    lat_min, lat_max = min(lats), max(lats)
    lon_min, lon_max = min(lons), max(lons)
    m_lat = (lat_max - lat_min) * margen_frac + 0.002
    m_lon = (lon_max - lon_min) * margen_frac + 0.002
    return (lat_min - m_lat, lat_max + m_lat,
            lon_min - m_lon, lon_max + m_lon)
