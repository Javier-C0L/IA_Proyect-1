"""
proyect.py — Simulación Visual de Algoritmos de Búsqueda
=========================================================
Flujo de la aplicación:
    Menú Principal
    ├── No Informada → [Amplitud | Profundidad | Costo Uniforme]
    │                     └── Selector de Mundo (0-9)
    │                              └── Visualización animada
    └── Informada    → [Avara | A*]
                          └── Selector de Mundo (0-9)
                                   └── Visualización animada

Controles durante la visualización:
    SPACE / Botón Pausa → pausar/reanudar
    ← → flechas         → cambiar velocidad
    ESC / Botón Regresar → volver al menú

Correcciones aplicadas:
    - Costo de trancas ahora funciona correctamente (valor 3 en grid → costo 7)
    - Soporte para múltiples pasajeros (valor 4 puede aparecer N veces)
    - Botones de velocidad visibles (se dibujan sobre el panel, no debajo)
    - Reporte final: nodos expandidos, longitud, costo real, tiempo de cómputo
    - Costo total calculado con pesos reales del grid
"""

import pygame
import sys
import os
import shutil

from Algorithms import crear_algoritmo, AlgoritmoBusqueda

# ======================================================================
#  CONFIGURACIÓN GLOBAL
# ======================================================================

ANCHO, ALTO = 1100, 680
FPS         = 60
CELDA       = 56          # px por celda del grid 10×10

# Intervalo inicial entre pasos (ms) — ajustable con ← →
VELOCIDADES  = [2000, 1000, 500, 250, 100]
VEL_DEFAULT  = 1          # índice en VELOCIDADES → 1000 ms = 1 s

# Paleta de colores
C_FONDO      = ( 18,  20,  35)
C_PANEL      = ( 35,  38,  58)
C_PANEL2     = ( 45,  48,  70)
C_AZUL       = ( 65, 125, 185)
C_AZUL_H     = (100, 160, 215)
C_VERDE      = ( 55, 165,  90)
C_VERDE_H    = ( 80, 200, 120)
C_ROJO       = (190,  55,  55)
C_ROJO_H     = (220,  85,  85)
C_AMARILLO   = (230, 200,  50)
C_BLANCO     = (255, 255, 255)
C_GRIS       = (140, 145, 170)
C_GRIS2      = ( 90,  95, 120)

# Overlays semitransparentes (RGBA)
OV_VISITADO  = ( 80, 130, 220, 110)
OV_FRONTERA  = (230, 190,  40, 130)
OV_CAMINO    = ( 50, 210,  80, 150)
OV_ACTUAL    = (255, 255, 255, 180)

pygame.init()
screen = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("Simulación de Búsqueda — IA")
clock  = pygame.time.Clock()

FONT_XS  = pygame.font.SysFont("Arial", 15)
FONT_SM  = pygame.font.SysFont("Arial", 18)
FONT_MD  = pygame.font.SysFont("Arial", 22)
FONT_LG  = pygame.font.SysFont("Arial", 30, bold=True)
FONT_XL  = pygame.font.SysFont("Arial", 42, bold=True)


# ======================================================================
#  BOTÓN
# ======================================================================

class Boton:
    def __init__(self, texto: str, x: int, y: int, w: int, h: int,
                 color=C_AZUL, hover=C_AZUL_H, font=None):
        self.rect  = pygame.Rect(x, y, w, h)
        self.texto = texto
        self.color = color
        self.hover = hover
        self.font  = font or FONT_MD

    def dibujar(self, activo: bool = False):
        mouse = pygame.mouse.get_pos()
        sobre = self.rect.collidepoint(mouse)
        col   = self.hover if (sobre or activo) else self.color
        pygame.draw.rect(screen, col,      self.rect, border_radius=8)
        pygame.draw.rect(screen, C_BLANCO, self.rect, 1, border_radius=8)
        txt = self.font.render(self.texto, True, C_BLANCO)
        screen.blit(txt, txt.get_rect(center=self.rect.center))

    def clic(self, pos) -> bool:
        return self.rect.collidepoint(pos)


# ======================================================================
#  MAPA — carga, imágenes y dibujo
# ======================================================================

IMAGENES_RUTAS = {
    0: "img/calle.png",
    1: "img/muro.png",
    2: "img/taxi.png",
    3: "img/tranca.png",
    4: "img/pasajero.png",
    5: "img/destino.png",
}

_img_cache: dict = {}


def cargar_imagenes(celda: int) -> dict:
    imgs = {}
    for num, ruta in IMAGENES_RUTAS.items():
        clave = (num, celda)
        if clave in _img_cache:
            imgs[num] = _img_cache[clave]
            continue
        try:
            img = pygame.image.load(ruta).convert_alpha()
            img = pygame.transform.smoothscale(img, (celda, celda))
        except Exception:
            surf = pygame.Surface((celda, celda), pygame.SRCALPHA)
            colores = {
                0: ( 60,  60,  80, 255),
                1: ( 30,  30,  40, 255),
                2: ( 50, 150, 220, 255),
                3: (180, 100,  30, 255),
                4: (220, 190,  50, 255),
                5: ( 50, 200,  80, 255),
            }
            surf.fill(colores.get(num, (100, 100, 100, 255)))
            img = surf
        imgs[num] = img
        _img_cache[clave] = img
    return imgs


def cargar_mapa(ruta: str) -> list[list[int]]:
    grid = []
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea:
                grid.append(list(map(int, linea.split())))
    return grid


def dibujar_mapa(grid, imagenes, celda, ox, oy,
                 visitados=None, frontera=None, camino=None,
                 nodo_actual=None, taxi_pos=None,
                 pasajeros_recogidos=None):
    """
    Dibuja el mapa base y los overlays de la búsqueda.
    Orden de capas: celda base → visitados → frontera → camino → nodo_actual → taxi.

    pasajeros_recogidos: set de posiciones de pasajeros ya recogidos (se ocultan).
    """
    visitados          = visitados          or set()
    frontera           = frontera           or set()
    camino_set         = set(camino)        if camino else set()
    pasajeros_recogidos = pasajeros_recogidos or set()

    # --- Celdas base ---
    for r, fila in enumerate(grid):
        for c, num in enumerate(fila):
            x, y = c * celda + ox, r * celda + oy
            # Ocultar pasajeros ya recogidos (reemplazar con calle)
            if num == 4 and (r, c) in pasajeros_recogidos:
                if 0 in imagenes:
                    screen.blit(imagenes[0], (x, y))
            elif num in imagenes:
                screen.blit(imagenes[num], (x, y))

    # --- Overlays ---
    def overlay_celda(r, c, rgba):
        surf = pygame.Surface((celda, celda), pygame.SRCALPHA)
        surf.fill(rgba)
        screen.blit(surf, (c * celda + ox, r * celda + oy))

    for (r, c) in visitados - camino_set:
        overlay_celda(r, c, OV_VISITADO)

    for (r, c) in frontera:
        overlay_celda(r, c, OV_FRONTERA)

    for (r, c) in camino_set:
        overlay_celda(r, c, OV_CAMINO)

    if nodo_actual and nodo_actual not in camino_set:
        overlay_celda(*nodo_actual, OV_ACTUAL)

    # --- Taxi animado ---
    if taxi_pos is not None and 2 in imagenes:
        r, c = taxi_pos
        screen.blit(imagenes[2], (c * celda + ox, r * celda + oy))


# ======================================================================
#  SELECTOR DE MUNDO
# ======================================================================

def seleccionar_mundo() -> int | None:
    """
    Pantalla interactiva para elegir un mundo (0-9).
    Retorna el número elegido o None si se cancela.
    Al cargar, copia el archivo find/mundo_N.txt → mundo.txt.
    """
    seleccion = ""
    mensaje   = ""

    btn_cargar = Boton("Cargar",  ANCHO // 2 - 60, 450, 120, 44, C_VERDE, C_VERDE_H)
    btn_volver = Boton("Volver",  20, 20, 100, 38, C_ROJO, C_ROJO_H, FONT_SM)

    def rect_num(i):
        col, fila = i % 5, i // 5
        return pygame.Rect(ANCHO // 2 - 255 + col * 105, 280 + fila * 85, 92, 65)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.unicode in "0123456789":
                    seleccion = event.unicode
                    mensaje   = ""
                if event.key == pygame.K_BACKSPACE:
                    seleccion = ""
                if event.key == pygame.K_RETURN and seleccion:
                    resultado = _intentar_cargar(seleccion)
                    if resultado is not None:
                        return resultado
                    mensaje = f"No se encontró: find/mundo_{seleccion}.txt"

            if event.type == pygame.MOUSEBUTTONDOWN:
                if btn_volver.clic(event.pos):
                    return None

                for i in range(10):
                    if rect_num(i).collidepoint(event.pos):
                        seleccion = str(i)
                        mensaje   = ""

                if btn_cargar.clic(event.pos) and seleccion:
                    resultado = _intentar_cargar(seleccion)
                    if resultado is not None:
                        return resultado
                    mensaje = f"No se encontró: find/mundo_{seleccion}.txt"

        # ── Dibujado ──────────────────────────────────────────────────
        screen.fill(C_FONDO)

        t = FONT_LG.render("Seleccionar Mundo", True, C_BLANCO)
        screen.blit(t, t.get_rect(center=(ANCHO // 2, 155)))

        sub = FONT_SM.render("Haz clic en un número o presiona la tecla correspondiente",
                             True, C_GRIS)
        screen.blit(sub, sub.get_rect(center=(ANCHO // 2, 200)))

        for i in range(10):
            rr    = rect_num(i)
            activo = str(i) == seleccion
            existe = os.path.exists(f"find/mundo_{i}.txt")
            col_bg = C_VERDE if activo else (C_PANEL2 if existe else C_PANEL)
            pygame.draw.rect(screen, col_bg, rr, border_radius=10)
            pygame.draw.rect(screen, C_BLANCO, rr, 1, border_radius=10)

            num_txt = FONT_LG.render(str(i), True, C_BLANCO)
            screen.blit(num_txt, num_txt.get_rect(center=rr.center))

            if existe:
                dot = FONT_XS.render("●", True, C_VERDE if not activo else C_BLANCO)
                screen.blit(dot, (rr.right - 14, rr.top + 5))
            else:
                dot = FONT_XS.render("○", True, C_GRIS2)
                screen.blit(dot, (rr.right - 14, rr.top + 5))

        campo = pygame.Rect(ANCHO // 2 - 30, 410, 60, 38)
        pygame.draw.rect(screen, C_PANEL, campo, border_radius=6)
        pygame.draw.rect(screen, C_AZUL,  campo, 2, border_radius=6)
        val = FONT_LG.render(seleccion if seleccion else "—", True, C_BLANCO)
        screen.blit(val, val.get_rect(center=campo.center))

        btn_cargar.dibujar()
        btn_volver.dibujar()

        if mensaje:
            err = FONT_SM.render(mensaje, True, C_ROJO)
            screen.blit(err, err.get_rect(center=(ANCHO // 2, 510)))

        leyenda = FONT_XS.render(
            "● = archivo disponible   ○ = no encontrado", True, C_GRIS2)
        screen.blit(leyenda, leyenda.get_rect(center=(ANCHO // 2, 570)))

        pygame.display.flip()
        clock.tick(FPS)


def _intentar_cargar(num_str: str) -> int | None:
    ruta = f"find/mundo_{num_str}.txt"
    if os.path.exists(ruta):
        shutil.copy(ruta, "mundo.txt")
        return int(num_str)
    return None


# ======================================================================
#  PANTALLA DE REPORTE FINAL
# ======================================================================

def pantalla_reporte(metodo: str, tipo: str, num_mundo: int,
                     nodos_expandidos: int, longitud_total: int,
                     costo_total: int, tiempo_ms: int,
                     num_pasajeros: int):
    """
    Pantalla separada que muestra el reporte tras completar la búsqueda.

    Muestra:
        - Algoritmo, tipo, mundo
        - Nodos expandidos (total de estados procesados)
        - Longitud del camino (total de celdas recorridas)
        - Costo de la solución (suma ponderada: trancas=7, calles=1)
        - Tiempo de cómputo en ms
    """
    btn_volver = Boton("← Volver a la simulación",
                       ANCHO // 2 - 140, 570, 280, 48, C_AZUL, C_AZUL_H)

    # Determinar si el costo es óptimo (solo UCS y A* garantizan optimalidad)
    es_optimo = metodo in ("Costo Uniforme", "A*")

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                    return
            if event.type == pygame.MOUSEBUTTONDOWN:
                if btn_volver.clic(event.pos):
                    return

        screen.fill(C_FONDO)

        # ── Encabezado ────────────────────────────────────────────────
        titulo = FONT_LG.render("📊  Reporte Final de Búsqueda", True, C_BLANCO)
        screen.blit(titulo, titulo.get_rect(center=(ANCHO // 2, 65)))

        # ── Tarjeta central ───────────────────────────────────────────
        card = pygame.Rect(ANCHO // 2 - 290, 100, 580, 450)
        pygame.draw.rect(screen, C_PANEL,  card, border_radius=14)
        pygame.draw.rect(screen, C_AZUL_H, card, 2, border_radius=14)

        # ── Icono de éxito ────────────────────────────────────────────
        ok_txt = FONT_LG.render("✓  Búsqueda completada con éxito", True, C_VERDE)
        screen.blit(ok_txt, ok_txt.get_rect(center=(ANCHO // 2, 135)))

        # Separador
        pygame.draw.line(screen, C_GRIS2,
                         (card.left + 20, 160), (card.right - 20, 160))

        # ── Filas de datos ────────────────────────────────────────────
        costo_label = "Costo óptimo" if es_optimo else "Costo del camino"
        filas = [
            # (etiqueta, valor, color_valor)
            ("Algoritmo",      metodo,                       C_AZUL_H),
            ("Tipo",           tipo,                         C_GRIS),
            ("Mundo",          f"Mundo {num_mundo}",         C_GRIS),
            ("Pasajeros recogidos", str(num_pasajeros),      C_AMARILLO),
            ("SEP", "", C_GRIS2),
            ("Nodos expandidos",  f"{nodos_expandidos}",     C_BLANCO),
            ("Longitud camino",   f"{longitud_total} celdas", C_VERDE_H),
            (costo_label,         f"{costo_total}",           C_VERDE_H),
            ("SEP", "", C_GRIS2),
            ("Tiempo de cómputo", f"{tiempo_ms} ms",          C_BLANCO),
        ]

        y = 178
        for etiqueta, valor, color in filas:
            if etiqueta == "SEP":
                pygame.draw.line(screen, C_GRIS2,
                                 (card.left + 20, y + 4), (card.right - 20, y + 4))
                y += 18
                continue
            lbl = FONT_SM.render(f"{etiqueta}:", True, C_GRIS)
            val = FONT_MD.render(valor, True, color)
            screen.blit(lbl, (card.left + 30, y))
            screen.blit(val, (card.right - 30 - val.get_width(), y))
            y += 36

        # Nota de optimalidad (solo para UCS / A*)
        if es_optimo:
            nota = FONT_XS.render(
                "★ Este algoritmo garantiza el camino de menor costo",
                True, C_AMARILLO)
            screen.blit(nota, nota.get_rect(center=(ANCHO // 2, card.bottom - 20)))

        # ── Botón ─────────────────────────────────────────────────────
        btn_volver.dibujar()

        tip = FONT_XS.render("[ESC / ENTER / SPACE] para volver", True, C_GRIS2)
        screen.blit(tip, tip.get_rect(center=(ANCHO // 2, 632)))

        pygame.display.flip()
        clock.tick(FPS)


# ======================================================================
#  VISUALIZACIÓN — corazón de la simulación
# ======================================================================

def _calcular_costo_segmento(grid: list[list[int]], camino: list[tuple]) -> int:
    """
    Suma el costo real de cada celda del camino (excluyendo la de inicio).
    Trancas (valor 3) cuestan 7; el resto cuesta 1.
    """
    total = 0
    for row, col in camino[1:]:
        total += AlgoritmoBusqueda.COSTO_TRANCA if grid[row][col] == 3 \
                 else AlgoritmoBusqueda.COSTO_CALLE
    return total


def visualizar(metodo: str, num_mundo: int):
    """
    Carga el mundo activo (mundo.txt), instancia el algoritmo `metodo`
    y anima la búsqueda paso a paso.
    """
    # ── Preparar datos ────────────────────────────────────────────────
    grid      = cargar_mapa("mundo.txt")
    imagenes  = cargar_imagenes(CELDA)
    algoritmo = crear_algoritmo(metodo, grid)
    generador = algoritmo.ejecutar()

    filas, cols = len(grid), len(grid[0])
    ancho_mapa  = cols * CELDA
    alto_mapa   = filas * CELDA
    ox, oy      = 28, 78

    # ── Geometría del panel derecho ───────────────────────────────────
    panel_x = ox + ancho_mapa + 28        # x donde empieza el panel
    panel_w = ANCHO - panel_x - 18
    panel_h = alto_mapa + 16

    # ── Botones — todos se dibujan DESPUÉS del panel para no quedar tapados ──
    # Fila superior (y=22): Regresar | Pausa | Salir
    btn_regresar = Boton("Regresar",   panel_x,        22, 105, 36, C_AZUL,   C_AZUL_H,  FONT_SM)
    btn_pausa    = Boton("⏸ Pausa",   panel_x + 113,  22, 115, 36, C_VERDE,  C_VERDE_H, FONT_SM)
    btn_salir    = Boton("Salir",      panel_x + 236,  22,  75, 36, C_ROJO,   C_ROJO_H,  FONT_SM)
    # Fila velocidad (y=62): Lento | Rápido
    btn_lento    = Boton("+ ms",   panel_x,        62, 100, 30, C_PANEL2, C_AZUL_H,  FONT_XS)
    btn_rapido   = Boton("- ms",  panel_x + 108,  62, 100, 30, C_PANEL2, C_AZUL_H,  FONT_XS)
    # Botón reporte (aparece al finalizar, al fondo del panel)
    btn_reporte  = Boton("📊 Ver Reporte",
                         panel_x, oy + panel_h - 50, panel_w, 38, C_AZUL, C_AZUL_H, FONT_SM)

    # ── Fases dinámicas (soporte para N pasajeros) ────────────────────
    num_pasajeros = len(algoritmo.pasajeros)
    fase_labels = []
    if num_pasajeros == 0:
        fase_labels = ["Taxi → Destino", "Completado"]
    else:
        fase_labels.append("Taxi → Pasajero 1")
        for i in range(1, num_pasajeros):
            fase_labels.append(f"Pasajero {i} → P.{i + 1}")
        fase_labels.append(f"Pasajero {num_pasajeros} → Destino")
        fase_labels.append("Completado")

    total_fases = len(fase_labels) - 1   # fases de búsqueda (sin "Completado")

    # ── Estado de la simulación ───────────────────────────────────────
    vel_idx     = VEL_DEFAULT
    pausado     = False
    finalizado  = False
    fase        = 1
    pasos       = 0              # nodos expandidos total

    longitud_total    = 0        # celdas recorridas (sin contar inicio de cada fase)
    costo_total       = 0        # costo ponderado acumulado
    tiempo_inicio     = pygame.time.get_ticks()
    tiempo_fin        = 0

    visitados: set = set()
    frontera:  set = set()
    camino:   list = []
    nodo_actual    = algoritmo.inicio
    taxi_pos       = algoritmo.inicio
    pasajeros_recogidos: set = set()     # pasajeros ya recogidos (para dibujarlos ocultos)
    log: list[tuple[str, tuple]] = []

    ultimo_t = pygame.time.get_ticks()

    # ── Helpers de dibujo ─────────────────────────────────────────────
    def panel_label(texto: str, color=C_BLANCO, font=FONT_SM, *, py_ref: list):
        s = font.render(texto, True, color)
        screen.blit(s, (panel_x + 8, py_ref[0]))
        py_ref[0] += s.get_height() + 5

    # ── Loop principal ────────────────────────────────────────────────
    while True:
        now = pygame.time.get_ticks()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if btn_regresar.clic(event.pos):
                    return
                if btn_salir.clic(event.pos):
                    pygame.quit(); sys.exit()
                if btn_pausa.clic(event.pos):
                    pausado = not pausado
                    btn_pausa.texto = "▶ Reanudar" if pausado else "⏸ Pausa"
                if btn_rapido.clic(event.pos) and vel_idx < len(VELOCIDADES) - 1:
                    vel_idx += 1   
                if btn_lento.clic(event.pos) and vel_idx > 0:
                    vel_idx -= 1
                if finalizado and btn_reporte.clic(event.pos):
                    pantalla_reporte(
                        metodo, algoritmo.tipo, num_mundo,
                        pasos, longitud_total, costo_total,
                        tiempo_fin - tiempo_inicio,
                        num_pasajeros
                    )

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
                if event.key == pygame.K_SPACE:
                    pausado = not pausado
                    btn_pausa.texto = "▶ Reanudar" if pausado else "⏸ Pausa"
                if event.key == pygame.K_RIGHT and vel_idx < len(VELOCIDADES) - 1:
                    vel_idx += 1
                if event.key == pygame.K_LEFT and vel_idx > 0: 
                    vel_idx -= 1

        # ── Avanzar un paso si corresponde ────────────────────────────
        intervalo = VELOCIDADES[vel_idx]
        if not pausado and not finalizado and now - ultimo_t >= intervalo:
            try:
                v, f, c, actual = next(generador)
                visitados   = v
                frontera    = f
                nodo_actual = actual
                taxi_pos    = actual
                pasos      += 1
                ultimo_t    = now

                if c:                               # camino hallado en esta fase
                    camino      = c
                    taxi_pos    = c[-1]
                    nodo_actual = None

                    # Calcular costo real ponderado del segmento
                    seg_costo    = _calcular_costo_segmento(grid, c)
                    costo_total += seg_costo
                    longitud_total += len(c) - 1    # aristas, no nodos

                    # Marcar pasajeros recogidos según la fase que acaba de terminar
                    # fase 1 = recogió pasajero[0], fase 2 = pasajero[1], etc.
                    idx_pasajero = fase - 1
                    if 0 <= idx_pasajero < num_pasajeros:
                        pasajeros_recogidos.add(algoritmo.pasajeros[idx_pasajero])
                    
                    """
                    log.append((
                        f"Fase {fase}/{total_fases} — {len(c)} celdas, costo {seg_costo}",
                        C_VERDE
                    )) """

                    fase = min(fase + 1, len(fase_labels))

                    # Limpiar overlays para la siguiente fase
                    visitados = set()
                    frontera  = set()

            except StopIteration:
                finalizado = True
                nodo_actual = None
                if not tiempo_fin:
                    tiempo_fin = pygame.time.get_ticks()
                log.append(("✓ Búsqueda completada", C_AMARILLO))

        # ══════════════════════════════════════════════════════════════
        #  DIBUJO  (orden: fondo → mapa → panel → botones)
        # ══════════════════════════════════════════════════════════════
        screen.fill(C_FONDO)

        # Título
        titulo = FONT_LG.render(
            f"{metodo}  │  Mundo {num_mundo}  │  {algoritmo.tipo}", True, C_BLANCO)
        screen.blit(titulo, (ox, 24))

        # Borde del mapa
        pygame.draw.rect(screen, C_PANEL,
                         (ox - 8, oy - 8, ancho_mapa + 16, alto_mapa + 16),
                         border_radius=10)

        # Mapa + overlays
        dibujar_mapa(grid, imagenes, CELDA, ox, oy,
                     visitados, frontera, camino, nodo_actual, taxi_pos,
                     pasajeros_recogidos)

        # ── Panel de información (fondo, dibujado ANTES de botones) ───
        pygame.draw.rect(screen, C_PANEL,
                         (panel_x - 8, oy - 8, panel_w + 8, panel_h),
                         border_radius=10)

        py = [oy + 8]

        panel_label(f"Algoritmo : {metodo}",         C_AZUL_H, FONT_MD, py_ref=py)
        panel_label(f"Mundo     : {num_mundo}",      C_GRIS,            py_ref=py)
        panel_label(f"Tipo      : {algoritmo.tipo}", C_GRIS,            py_ref=py)
        panel_label(f"Pasajeros : {num_pasajeros}",  C_AMARILLO,        py_ref=py)
        py[0] += 4

        pygame.draw.line(screen, C_GRIS2,
                         (panel_x - 4, py[0]), (panel_x + panel_w, py[0]))
        py[0] += 8
        panel_label("─ Estado ─", C_GRIS2, FONT_XS, py_ref=py)

        fase_str = fase_labels[min(fase - 1, len(fase_labels) - 1)]
        panel_label(f"Fase    : {fase_str}",          C_BLANCO,    py_ref=py)
        panel_label(f"Pasos   : {pasos}",             C_BLANCO,    py_ref=py)
        panel_label(f"Visitados: {len(visitados)}",   C_BLANCO,    py_ref=py)
        panel_label(f"Frontera : {len(frontera)}",    C_AMARILLO,  py_ref=py)
        panel_label(f"Velocidad: {VELOCIDADES[vel_idx]} ms", C_GRIS, FONT_XS, py_ref=py)

        if camino:
            panel_label(f"Camino  : {len(camino)} celdas", C_VERDE, py_ref=py)
        if finalizado:
            panel_label(f"Costo total: {costo_total}",     C_VERDE_H, py_ref=py)
            panel_label(f"Tiempo: {tiempo_fin - tiempo_inicio} ms", C_BLANCO, FONT_XS, py_ref=py)

        estado_col = C_GRIS if pausado else (C_AMARILLO if not finalizado else C_VERDE)
        estado_txt = ("⏸ Pausado" if pausado
                      else ("✓ Listo" if finalizado else "🔍 Explorando..."))
        panel_label(estado_txt, estado_col, FONT_SM, py_ref=py)

        py[0] += 6
        pygame.draw.line(screen, C_GRIS2,
                         (panel_x - 4, py[0]), (panel_x + panel_w, py[0]))
        py[0] += 8
        panel_label("─ Leyenda ─", C_GRIS2, FONT_XS, py_ref=py)

        for txt, col in [
            ("■ Visitado (explorado)",  (100, 140, 230)),
            ("■ Frontera (en espera)",  C_AMARILLO),
            ("■ Camino encontrado",     ( 50, 210,  80)),
            ("■ Nodo actual",           (230, 230, 230)),
        ]:
            s = FONT_XS.render(txt, True, col)
            screen.blit(s, (panel_x + 8, py[0]))
            py[0] += s.get_height() + 4

        py[0] += 6
        pygame.draw.line(screen, C_GRIS2,
                         (panel_x - 4, py[0]), (panel_x + panel_w, py[0]))
        py[0] += 8
        #panel_label("─ Log ─", C_GRIS2, FONT_XS, py_ref=py)

        for msg, col in log[-6:]:
            s = FONT_XS.render(msg, True, col)
            screen.blit(s, (panel_x + 8, py[0]))
            py[0] += s.get_height() + 4

        tip = FONT_XS.render("[SPACE] pausa  [←→] vel  [ESC] volver",
                             True, C_GRIS2)
        screen.blit(tip, (panel_x + 4, oy + panel_h - 60))

        # ── Botones (dibujados AL FINAL para quedar encima del panel) ─
        btn_regresar.dibujar()
        btn_pausa.dibujar()
        btn_salir.dibujar()
        btn_lento.dibujar()
        btn_rapido.dibujar()

        # Botón de reporte: solo visible al finalizar
        if finalizado:
            btn_reporte.dibujar()

        pygame.display.flip()
        clock.tick(FPS)


# ======================================================================
#  MENÚS
# ======================================================================

def menu_principal():
    botones = [
        Boton("No Informada", ANCHO // 2 - 120, 270, 240, 55, C_AZUL,  C_AZUL_H),
        Boton("Informada",    ANCHO // 2 - 120, 345, 240, 55, C_AZUL,  C_AZUL_H),
        Boton("Salir",        ANCHO // 2 - 120, 435, 240, 55, C_ROJO,  C_ROJO_H),
    ]

    while True:
        screen.fill(C_FONDO)

        t1 = FONT_XL.render("Simulación de Búsqueda", True, C_BLANCO)
        t2 = FONT_MD.render("Inteligencia Artificial — Algoritmos Clásicos", True, C_GRIS)
        screen.blit(t1, t1.get_rect(center=(ANCHO // 2, 170)))
        screen.blit(t2, t2.get_rect(center=(ANCHO // 2, 225)))

        for b in botones:
            b.dibujar()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN:
                if botones[0].clic(event.pos):
                    menu_no_informada()
                elif botones[1].clic(event.pos):
                    menu_informada()
                elif botones[2].clic(event.pos):
                    pygame.quit(); sys.exit()

        pygame.display.flip()
        clock.tick(FPS)


def _menu_algoritmo(titulo: str, opciones: list[str]):
    """Menú genérico para seleccionar un algoritmo → mundo → visualizar."""
    botones_alg = [
        Boton(op, ANCHO // 2 - 115, 240 + i * 72, 230, 54, C_AZUL, C_AZUL_H)
        for i, op in enumerate(opciones)
    ]
    btn_volver = Boton("← Volver", 20, 20, 110, 38, C_ROJO, C_ROJO_H, FONT_SM)

    while True:
        screen.fill(C_FONDO)

        t = FONT_LG.render(titulo, True, C_BLANCO)
        screen.blit(t, t.get_rect(center=(ANCHO // 2, 165)))

        sub = FONT_SM.render("Selecciona el algoritmo que deseas visualizar", True, C_GRIS)
        screen.blit(sub, sub.get_rect(center=(ANCHO // 2, 205)))

        for b in botones_alg:
            b.dibujar()
        btn_volver.dibujar()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return
            if event.type == pygame.MOUSEBUTTONDOWN:
                if btn_volver.clic(event.pos):
                    return
                for i, b in enumerate(botones_alg):
                    if b.clic(event.pos):
                        num = seleccionar_mundo()
                        if num is not None:
                            visualizar(opciones[i], num)

        pygame.display.flip()
        clock.tick(FPS)


def menu_no_informada():
    _menu_algoritmo(
        "Búsqueda No Informada",
        ["Amplitud", "Profundidad", "Costo Uniforme"]
    )


def menu_informada():
    _menu_algoritmo(
        "Búsqueda Informada",
        ["Avara", "A*"]
    )


# ======================================================================
#  PUNTO DE ENTRADA
# ======================================================================

if __name__ == "__main__":
    menu_principal()