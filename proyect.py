import pygame
import sys

pygame.init()

# ---------------- CONFIG ----------------
ANCHO, ALTO = 1000, 650
screen = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("Simulación Búsqueda")

FONT = pygame.font.SysFont("Arial", 22)
FONT_TITULO = pygame.font.SysFont("Arial", 36, bold=True)

# Colores
FONDO = (30, 30, 40)
AZUL = (70, 130, 180)
AZUL_HOVER = (100, 160, 210)
ROJO = (200, 60, 60)
ROJO_HOVER = (230, 80, 80)
VERDE = (60, 160, 90)
VERDE_HOVER = (80, 190, 110)
BLANCO = (255, 255, 255)
PANEL = (50, 50, 70)

# ---------------- BOTON ----------------
class Boton:
    def __init__(self, texto, x, y, w, h, color, color_hover):
        self.rect = pygame.Rect(x, y, w, h)
        self.texto = texto
        self.color = color
        self.color_hover = color_hover

    def dibujar(self, screen):
        mouse = pygame.mouse.get_pos()
        color = self.color_hover if self.rect.collidepoint(mouse) else self.color

        pygame.draw.rect(screen, color, self.rect, border_radius=10)

        texto_render = FONT.render(self.texto, True, BLANCO)
        text_rect = texto_render.get_rect(center=self.rect.center)
        screen.blit(texto_render, text_rect)

    def clic(self, pos):
        return self.rect.collidepoint(pos)

# ---------------- MAPA ----------------
IMAGENES = {
    0: "img/calle.png",
    1: "img/muro.png",
    2: "img/taxi.png",
    3: "img/tranca.png",
    4: "img/pasajero.png",
    5: "img/destino.png",
}

def cargar_mapa(ruta):
    grid = []
    with open(ruta) as f:
        for linea in f:
            linea = linea.strip()
            if linea:
                grid.append(list(map(int, linea.split())))
    return grid

def cargar_imagenes(celda):
    imgs = {}
    for num, ruta in IMAGENES.items():
        try:
            img = pygame.image.load(ruta)
            imgs[num] = pygame.transform.scale(img, (celda, celda))
        except:
            print(f"Error cargando imagen: {ruta}")
    return imgs

def dibujar_mapa(screen, mapa, imagenes, celda, offset_x, offset_y):
    for r, fila in enumerate(mapa):
        for c, num in enumerate(fila):
            if num in imagenes:
                screen.blit(
                    imagenes[num],
                    (c * celda + offset_x, r * celda + offset_y)
                )

# ---------------- MAPA + CONTROLES ----------------
def mostrar_mapa(screen, metodo):
    CELDA = 40
    margen_x = 40
    margen_y = 100

    mapa = cargar_mapa("mundo.txt")

    filas = len(mapa)
    columnas = len(mapa[0])

    imagenes = cargar_imagenes(CELDA)

    ancho_mapa = columnas * CELDA
    alto_mapa = filas * CELDA

    panel_x = margen_x + ancho_mapa + 40

    # ---- BOTONES (centrados sobre el panel) ----
    panel_ancho = 260
    total_botones_ancho = 90 + 10 + 90 + 10 + 80  # suma botones + espacios

    inicio_x = panel_x + (panel_ancho // 2) - (total_botones_ancho // 2)

    btn_regresar = Boton("Regresar", inicio_x, 40, 90, 35, AZUL, AZUL_HOVER)
    btn_pausa = Boton("Pausa", inicio_x + 100, 40, 90, 35, VERDE, VERDE_HOVER)
    btn_salir = Boton("Salir", inicio_x + 200, 40, 80, 35, ROJO, ROJO_HOVER)

    pausado = False

    pasos = [
        "Inicio",
        "Explorando nodos...",
        "Buscando solución..."
    ]

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if btn_regresar.clic(event.pos):
                    return

                if btn_pausa.clic(event.pos):
                    pausado = not pausado
                    btn_pausa.texto = "Reanudar" if pausado else "Pausa"

                if btn_salir.clic(event.pos):
                    pygame.quit()
                    sys.exit()

        screen.fill(FONDO)

        # -------- TITULO --------
        titulo = FONT_TITULO.render(f"Algoritmo: {metodo}", True, BLANCO)
        screen.blit(titulo, (margen_x, 30))

        # -------- BOTONES --------
        btn_regresar.dibujar(screen)
        btn_pausa.dibujar(screen)
        btn_salir.dibujar(screen)

        # -------- PANEL DERECHO --------
        pygame.draw.rect(
            screen,
            (60, 60, 80),
            (margen_x - 10, margen_y - 10, ancho_mapa + 20, alto_mapa + 20),
            border_radius=10
        )

        # -------- MAPA (con margen) --------
        if not pausado:
            dibujar_mapa(screen, mapa, imagenes, CELDA, margen_x, margen_y)

        # ---- PASOS ----
        pasos_titulo = FONT.render("Pasos", True, BLANCO)
        screen.blit(pasos_titulo, (panel_x + 20, margen_y + 20))

        for i, paso in enumerate(pasos):
            texto = FONT.render(paso, True, BLANCO)
            screen.blit(texto, (panel_x + 20, margen_y + 60 + i * 30))

        # ---- INFO ----
        info_titulo = FONT.render("Información", True, BLANCO)
        screen.blit(info_titulo, (panel_x + 20, margen_y + 180))

        estado = "Pausado" if pausado else "Ejecutando..."
        info_texto = FONT.render(estado, True, BLANCO)
        screen.blit(info_texto, (panel_x + 20, margen_y + 220))

        pygame.display.flip()

# ---------------- MENUS ----------------
def menu_principal(screen):
    botones = [
        Boton("No informada", ANCHO//2 - 100, 250, 200, 50, AZUL, AZUL_HOVER),
        Boton("Informada", ANCHO//2 - 100, 320, 200, 50, AZUL, AZUL_HOVER),
        Boton("Salir", ANCHO//2 - 100, 390, 200, 50, ROJO, ROJO_HOVER),
    ]

    while True:
        screen.fill(FONDO)

        titulo = FONT_TITULO.render("Simulación Búsqueda", True, BLANCO)
        screen.blit(titulo, (ANCHO//2 - titulo.get_width()//2, 150))

        for b in botones:
            b.dibujar(screen)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if botones[0].clic(event.pos):
                    menu_no_informada(screen)
                if botones[1].clic(event.pos):
                    menu_informada(screen)
                if botones[2].clic(event.pos):
                    pygame.quit()
                    sys.exit()

        pygame.display.flip()

def menu_no_informada(screen):
    botones = [
        Boton("Amplitud", ANCHO//2 - 100, 250, 200, 50, AZUL, AZUL_HOVER),
        Boton("Costo Uniforme", ANCHO//2 - 100, 320, 200, 50, AZUL, AZUL_HOVER),
        Boton("Profundidad", ANCHO//2 - 100, 390, 200, 50, AZUL, AZUL_HOVER),
        Boton("Volver", 20, 20, 100, 40, ROJO, ROJO_HOVER),
    ]

    while True:
        screen.fill(FONDO)

        titulo = FONT_TITULO.render("No informada", True, BLANCO)
        screen.blit(titulo, (ANCHO//2 - titulo.get_width()//2, 150))

        for b in botones:
            b.dibujar(screen)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if botones[0].clic(event.pos):
                    print("Amplitud")
                    mostrar_mapa(screen, "Amplitud")

                if botones[1].clic(event.pos):
                    print("Costo Uniforme")
                    mostrar_mapa(screen, "Costo Uniforme")

                if botones[2].clic(event.pos):
                    print("Profundidad")
                    mostrar_mapa(screen, "Profundidad")

                if botones[3].clic(event.pos):
                    return


            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return

        pygame.display.flip()

def menu_informada(screen):
    botones = [
        Boton("Avara", ANCHO//2 - 100, 280, 200, 50, AZUL, AZUL_HOVER),
        Boton("A*", ANCHO//2 - 100, 350, 200, 50, AZUL, AZUL_HOVER),
        Boton("Volver", 20, 20, 100, 40, ROJO, ROJO_HOVER),
    ]

    while True:
        screen.fill(FONDO)

        titulo = FONT_TITULO.render("Informada", True, BLANCO)
        screen.blit(titulo, (ANCHO//2 - titulo.get_width()//2, 170))

        for b in botones:
            b.dibujar(screen)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if botones[0].clic(event.pos):
                    print("Avara")
                    mostrar_mapa(screen, "Avara")

                if botones[1].clic(event.pos):
                    print("A*")
                    mostrar_mapa(screen, "A*")

                if botones[2].clic(event.pos):
                    return

            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return

        pygame.display.flip()

# ---------------- START ----------------
menu_principal(screen)