"""
algorithms.py — Módulo de Algoritmos de Búsqueda
Paradigma: Programación Orientada a Objetos

Jerarquía de clases:
    AlgoritmoBusqueda (ABC)
    ├── No Informadas
    │   ├── BFS           (Búsqueda en Amplitud)
    │   ├── DFS           (Búsqueda en Profundidad)
    │   └── CostoUniforme (UCS)
    └── Informadas
        ├── Avara         (Greedy Best-First)
        └── AEstrella     (A*)

Cada algoritmo es un generador que produce:
    (visitados: set, frontera: set, camino: list, nodo_actual: tuple)
en cada paso, permitiendo animación en tiempo real.
"""

from abc import ABC, abstractmethod
from collections import deque
import heapq


# ======================================================================
#  CLASE BASE ABSTRACTA
# ======================================================================

class AlgoritmoBusqueda(ABC):
    """
    Clase base para todos los algoritmos de búsqueda sobre grids 2D.

    El grid usa estos valores:
        0 → calle     (transitable, costo 1)
        1 → muro      (infranqueable)
        2 → taxi      (posición inicial)
        3 → tranca    (transitable, costo 7)   ← costo real = COSTO_TRANCA
        4 → pasajero  (meta intermedia; puede haber varios)
        5 → destino   (meta final)
    """

    COSTO_CALLE  = 1
    COSTO_TRANCA = 7

    def __init__(self, grid: list[list[int]]):
        self.grid     = grid
        self.filas    = len(grid)
        self.columnas = len(grid[0]) if grid else 0
        self.inicio   = self._encontrar(2)            # posición del taxi
        self.pasajeros = self._encontrar_todos(4)     # TODOS los pasajeros
        self.pasajero  = self.pasajeros[0] if self.pasajeros else None  # compat
        self.destino   = self._encontrar(5)           # posición del destino

    # ── Utilidades ────────────────────────────────────────────────────

    def _encontrar(self, valor: int) -> tuple | None:
        """Devuelve la primera celda (fila, col) que contiene `valor`."""
        for r, fila in enumerate(self.grid):
            for c, celda in enumerate(fila):
                if celda == valor:
                    return (r, c)
        return None

    def _encontrar_todos(self, valor: int) -> list[tuple]:
        """Devuelve TODAS las celdas (fila, col) que contienen `valor`."""
        resultado = []
        for r, fila in enumerate(self.grid):
            for c, celda in enumerate(fila):
                if celda == valor:
                    resultado.append((r, c))
        return resultado

    def _vecinos(self, pos: tuple) -> list[tuple]:
        """Devuelve celdas adyacentes (4-conectividad) no bloqueadas."""
        r, c = pos
        resultado = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.filas and 0 <= nc < self.columnas:
                if self.grid[nr][nc] != 1:          # no es muro
                    resultado.append((nr, nc))
        return resultado

    def _costo(self, pos: tuple) -> int:
        """
        Devuelve el costo de entrar a la celda `pos`.
        FIX: trancas tienen valor 3 en el grid, no 7.
        """
        r, c = pos
        return self.COSTO_TRANCA if self.grid[r][c] == 3 else self.COSTO_CALLE

    def _reconstruir_camino(self, vino_de: dict, inicio: tuple, meta: tuple) -> list[tuple]:
        """Reconstruye el camino desde `meta` hasta `inicio` usando vino_de."""
        camino, actual = [], meta
        while actual is not None:
            camino.append(actual)
            actual = vino_de.get(actual)
        camino.reverse()
        return camino

    # ── Interfaz pública ──────────────────────────────────────────────

    @abstractmethod
    def buscar(self, inicio: tuple, meta: tuple):
        """
        Generador principal del algoritmo.

        En cada iteración produce:
            (visitados, frontera, camino, nodo_actual)

        - visitados   : set de nodos ya expandidos
        - frontera    : set de nodos en espera de expansión
        - camino      : lista del camino hallado (vacía si aún buscando)
        - nodo_actual : nodo que se está procesando en este paso
        """
        raise NotImplementedError

    def ejecutar(self):
        """
        Ejecuta la búsqueda completa en múltiples fases:
            Fase 1      : taxi → pasajero[0]
            Fase 2      : pasajero[0] → pasajero[1]   (si existe)
            ...
            Fase N+1    : pasajero[N-1] → destino

        Permite revisitar nodos entre fases (cada búsqueda es independiente).
        """
        pos = self.inicio
        for pasajero in self.pasajeros:
            yield from self.buscar(pos, pasajero)
            pos = pasajero
        yield from self.buscar(pos, self.destino)

    @property
    def nombre(self) -> str:
        return type(self).__name__

    @property
    def tipo(self) -> str:
        """'No Informada' o 'Informada'."""
        return "No Informada"


# ======================================================================
#  BÚSQUEDAS NO INFORMADAS
# ======================================================================

class BFS(AlgoritmoBusqueda):
    """
    Búsqueda en Amplitud (Breadth-First Search).

    Estrategia : FIFO — explora nivel por nivel.
    Garantías  : camino óptimo en grafos no ponderados.
    Complejidad: O(b^d) tiempo y espacio, donde b=ramificación, d=profundidad.
    """

    def buscar(self, inicio: tuple, meta: tuple):
        cola      = deque([inicio])
        visitados = {inicio}
        vino_de   = {inicio: None}

        while cola:
            actual   = cola.popleft()
            frontera = set(cola)

            if actual == meta:
                camino = self._reconstruir_camino(vino_de, inicio, meta)
                yield visitados.copy(), frontera, camino, actual
                return

            for vecino in self._vecinos(actual):
                if vecino not in visitados:
                    visitados.add(vecino)
                    vino_de[vecino] = actual
                    cola.append(vecino)

            yield visitados.copy(), frontera, [], actual


class DFS(AlgoritmoBusqueda):
    """
    Búsqueda en Profundidad (Depth-First Search).

    Estrategia : LIFO — explora ramas hasta el fondo antes de retroceder.
    Garantías  : encuentra solución si existe; NO garantiza optimalidad.
    Complejidad: O(b^m) tiempo, O(bm) espacio (m = profundidad máxima).
    """

    def buscar(self, inicio: tuple, meta: tuple):
        pila      = [inicio]
        visitados = set()
        vino_de   = {inicio: None}

        while pila:
            actual = pila.pop()

            if actual in visitados:
                continue
            visitados.add(actual)
            frontera = set(pila)

            if actual == meta:
                camino = self._reconstruir_camino(vino_de, inicio, meta)
                yield visitados.copy(), frontera, camino, actual
                return

            for vecino in self._vecinos(actual):
                if vecino not in visitados:
                    vino_de.setdefault(vecino, actual)
                    pila.append(vecino)

            yield visitados.copy(), frontera, [], actual


class CostoUniforme(AlgoritmoBusqueda):
    """
    Búsqueda de Costo Uniforme (Uniform Cost Search / Dijkstra).

    Estrategia : cola de prioridad por costo acumulado g(n).
    Garantías  : camino de costo mínimo en grafos ponderados positivos.
    Complejidad: O((V + E) log V) con heap binario.
    """

    def buscar(self, inicio: tuple, meta: tuple):
        heap       = [(0, inicio)]
        visitados  = set()
        vino_de    = {inicio: None}
        costo_acum = {inicio: 0}

        while heap:
            costo, actual = heapq.heappop(heap)

            if actual in visitados:
                continue
            visitados.add(actual)
            frontera = {pos for _, pos in heap}

            if actual == meta:
                camino = self._reconstruir_camino(vino_de, inicio, meta)
                yield visitados.copy(), frontera, camino, actual
                return

            for vecino in self._vecinos(actual):
                nuevo_costo = costo_acum[actual] + self._costo(vecino)
                if vecino not in costo_acum or nuevo_costo < costo_acum[vecino]:
                    costo_acum[vecino] = nuevo_costo
                    vino_de[vecino]    = actual
                    heapq.heappush(heap, (nuevo_costo, vecino))

            yield visitados.copy(), frontera, [], actual


# ======================================================================
#  BÚSQUEDAS INFORMADAS (heurísticas)
# ======================================================================

class _Heuristica:
    """Mixin con métodos heurísticos reutilizables."""

    @staticmethod
    def manhattan(pos: tuple, meta: tuple) -> int:
        """Distancia Manhattan — admisible en grids 4-conectados."""
        return abs(pos[0] - meta[0]) + abs(pos[1] - meta[1])


class Avara(_Heuristica, AlgoritmoBusqueda):
    """
    Búsqueda Avara / Greedy Best-First Search.

    Estrategia : cola de prioridad por heurística h(n) únicamente.
    Garantías  : rápida pero NO garantiza optimalidad.
    Heurística : distancia Manhattan al objetivo.
    """

    @property
    def tipo(self) -> str:
        return "Informada"

    def buscar(self, inicio: tuple, meta: tuple):
        heap      = [(self.manhattan(inicio, meta), inicio)]
        visitados = set()
        vino_de   = {inicio: None}

        while heap:
            _, actual = heapq.heappop(heap)

            if actual in visitados:
                continue
            visitados.add(actual)
            frontera = {pos for _, pos in heap}

            if actual == meta:
                camino = self._reconstruir_camino(vino_de, inicio, meta)
                yield visitados.copy(), frontera, camino, actual
                return

            for vecino in self._vecinos(actual):
                if vecino not in visitados:
                    vino_de.setdefault(vecino, actual)
                    h = self.manhattan(vecino, meta)
                    heapq.heappush(heap, (h, vecino))

            yield visitados.copy(), frontera, [], actual


class AEstrella(_Heuristica, AlgoritmoBusqueda):
    """
    Búsqueda A* (A-Star).

    Estrategia : cola de prioridad por f(n) = g(n) + h(n).
    Garantías  : camino óptimo si h(n) es admisible (Manhattan lo es).
    Heurística : distancia Manhattan al objetivo.
    """

    @property
    def tipo(self) -> str:
        return "Informada"

    def buscar(self, inicio: tuple, meta: tuple):
        heap      = [(0, inicio)]
        visitados = set()
        vino_de   = {inicio: None}
        g_score   = {inicio: 0}

        while heap:
            f, actual = heapq.heappop(heap)

            if actual in visitados:
                continue
            visitados.add(actual)
            frontera = {pos for _, pos in heap}

            if actual == meta:
                camino = self._reconstruir_camino(vino_de, inicio, meta)
                yield visitados.copy(), frontera, camino, actual
                return

            for vecino in self._vecinos(actual):
                nuevo_g = g_score[actual] + self._costo(vecino)
                if vecino not in g_score or nuevo_g < g_score[vecino]:
                    g_score[vecino] = nuevo_g
                    h = self.manhattan(vecino, meta)
                    vino_de[vecino] = actual
                    heapq.heappush(heap, (nuevo_g + h, vecino))

            yield visitados.copy(), frontera, [], actual


# ======================================================================
#  FACTORY
# ======================================================================

ALGORITMOS: dict[str, type] = {
    "Amplitud"      : BFS,
    "Profundidad"   : DFS,
    "Costo Uniforme": CostoUniforme,
    "Avara"         : Avara,
    "A*"            : AEstrella,
}

def crear_algoritmo(nombre: str, grid: list[list[int]]) -> AlgoritmoBusqueda:
    """
    Fábrica: instancia el algoritmo `nombre` con el `grid` dado.

    Uso:
        algo = crear_algoritmo("A*", grid)
        for visitados, frontera, camino, actual in algo.ejecutar():
            ...
    """
    cls = ALGORITMOS.get(nombre)
    if cls is None:
        opciones = ", ".join(ALGORITMOS.keys())
        raise ValueError(f"Algoritmo '{nombre}' no existe. Opciones: {opciones}")
    return cls(grid)