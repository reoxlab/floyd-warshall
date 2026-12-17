# SPEC — floyd-warshall (vídeo corto Reox Lab, serie Algoritmos en Morelia)

- **Publicación:** sábado 24 de abril de 2027, 19:00 CST, 5 redes (Facebook en la
  Página «Reox Lab», Instagram, Threads, YouTube, X) + TikTok en tanda
  posterior. FB/YT se programan sáb 27 mar 2027 19:00; X sáb 27 mar 19:15.
- **Serie:** Algoritmos en Morelia, sábados de la cadencia 6/semana.
  Aprobada completa por Francisco el 2026-12-14 23:34 («todos los
  algoritmos de ese tipo»). Sin leyenda de crédito en vídeo ni textos.

## Concepto

Floyd-Warshall: la distancia más corta entre todos los pares de colonias de Morelia de una sola vez, la matriz llenándose y mejorando paso a paso.

## Simulación (Python en Magi)

- Grafo vial real de Morelia desde OpenStreetMap (el mismo de
  dijkstra-vs-astar; datos ODbL, atribución en README). Nodos =
  intersecciones, aristas = calles con longitud en metros.
- Cifras medidas, nunca copiadas: pares calculados, mejoras registradas al añadir cada colonia intermedia, distancia mayor de la matriz.
- Mapa en tonos de la marca sobre carbón; contadores en español, km y m.

## Formato (esqueleto maestro §2.3)

- 45,0 s, 1080×1920, 30 fps, español.
- Logo v2 circuito dorado en cabecera; pastilla «Simulado con Python».
- Tema musical propio CC0, variante derivada del slug (hash módulo 3).
- Gancho 0–3 s con el fenómeno en movimiento + pregunta breve; cero
  código en la apertura.
- Fragmento de código fijo de 1–6 líneas a mitad del vídeo, letra
  grande; archivo completo en el repo.
- Una cifra por plano; tarjeta de suscripción solo al final.
- Toda función comentada en español.

## Repos y verificación

- Gitea privado fpena/floyd-warshall + GitHub público reoxlab/floyd-warshall, rama dev;
  crear cuando llegue su turno, cada repo con su sí tras su aviso.
- Verificación completa: tests en verde, HEAD = origin/dev, 45,0 s,
  1080×1920, audio real, fotogramas leídos, cifras en pantalla idénticas
  a las medidas.
- Crons solo tras verificar y con textos aprobados por Francisco; el cron
  de Facebook ordena actuar como la Página «Reox Lab».
