"""
Estrategia 02: Programación dinámica (Floyd-Warshall + Held-Karp)
Proyecto: Optimización del enrutamiento logístico de soporte médico (Trujillo)

Ejecutar:  python estrategia_02_programacion_dinamica.py
En VS Code también se puede ejecutar celda por celda ("Run Cell") gracias a las marcas # %%
"""


# %% [markdown]
# # Estrategia 02: Programación dinámica
# **Proyecto:** Optimización del enrutamiento logístico de soporte médico (Trujillo)
#
# **Idea en una frase:** dividir el problema en subproblemas más pequeños, **guardar** sus respuestas
# en una tabla y **reutilizarlas** para resolver los más grandes, hasta llegar a la mejor solución.
#
# El programa tiene dos pasos:
# 1. **Floyd-Warshall** (PD): calcula la distancia más corta entre todos los pares de puntos.
# 2. **Held-Karp** (PD): calcula la mejor ruta para cada grupo de establecimientos y luego elige el mejor
#    reparto de grupos entre los dos vehículos.


# %% [markdown]
# ## 1. Datos del caso
#
# Todo el problema se describe con datos sencillos:
#
# * **Almacén (A)** y **6 establecimientos de salud (E1 a E6)**.
# * **Pedido** de cada establecimiento en kg (guantes, jeringas y gasas): en total 120 kg.
# * **Reglas:** 2 vehículos de 70 kg, salida a las 8:00 a. m., 10 minutos de descarga,
#   E2 y E5 deben recibir antes de las 11:00 a. m. y todos deben regresar antes de la 1:00 p. m.
#
# Las horas se manejan en **minutos desde las 0:00** (8:00 a. m. = 480) para poder sumarlas fácilmente.
# Toda la información se guarda en un diccionario llamado `CASO`, que luego recibe el algoritmo.


# %%
import math
import time
import networkx as nx
import matplotlib.pyplot as plt

ALMACEN = "A"
ESTABLECIMIENTOS = ["E1", "E2", "E3", "E4", "E5", "E6"]

# Pedido de cada establecimiento en kg: (guantes, jeringas, gasas)
PEDIDOS = {
    "E1": (10, 8, 7),   # 25 kg
    "E2": (7, 6, 5),    # 18 kg  (prioritario)
    "E3": (9, 7, 6),    # 22 kg
    "E4": (6, 5, 4),    # 15 kg
    "E5": (8, 7, 5),    # 20 kg  (prioritario)
    "E6": (8, 6, 6),    # 20 kg
}
PRIORITARIOS = ["E2", "E5"]

CASO = {
    "establecimientos": ESTABLECIMIENTOS,
    "demanda": {e: sum(kg) for e, kg in PEDIDOS.items()},      # kg totales por destino
    "hora_limite": {e: 11 * 60 if e in PRIORITARIOS else 13 * 60
                    for e in ESTABLECIMIENTOS},                 # hora máxima de llegada
    "vehiculos": 2,
    "capacidad": 70,          # kg por vehículo
    "hora_salida": 8 * 60,    # 8:00 a. m.
    "hora_cierre": 13 * 60,   # 1:00 p. m. (todos deben haber regresado)
    "descarga": 10,           # minutos en cada establecimiento
}


# %% [markdown]
# ## 2. Mapa de la ciudad (grafo)
#
# La ciudad se representa como un **grafo**: los puntos son el almacén, los establecimientos y
# 7 cruces de calles (N1 a N7); las líneas son los tramos de calle.
#
# Cada tramo guarda su **distancia en km** y su **tiempo en minutos**. El tiempo depende del tipo de vía:
# vía rápida 40 km/h, avenida 25 km/h y calle 15 km/h. Así se simulan condiciones viales distintas.
# Con `factor_trafico` podemos simular más tráfico (por ejemplo 0.5 = la mitad de velocidad).


# %%
VELOCIDAD = {"via_rapida": 40, "avenida": 25, "calle": 15}   # km/h

COORDENADAS = {   # posición aproximada en km (sirve para dibujar y medir)
    "A": (0.0, 0.0),
    "E1": (3.2, 2.6), "E2": (-2.8, 3.2), "E3": (4.0, -2.3),
    "E4": (-4.0, -2.0), "E5": (1.4, 5.2), "E6": (-0.6, -4.4),
    "N1": (1.6, 1.4), "N2": (-1.6, 1.6), "N3": (1.8, -1.6), "N4": (-1.8, -1.8),
    "N5": (0.2, 3.4), "N6": (3.6, 0.2), "N7": (-3.6, 0.6),
}

TRAMOS = [   # (desde, hasta, tipo de vía)
    ("A", "N1", "avenida"), ("A", "N2", "avenida"), ("A", "N3", "avenida"), ("A", "N4", "calle"),
    ("N1", "N5", "avenida"), ("N1", "N6", "via_rapida"), ("N1", "E1", "calle"),
    ("N2", "N5", "calle"), ("N2", "E2", "avenida"), ("N2", "N7", "avenida"),
    ("N3", "N6", "avenida"), ("N3", "E3", "avenida"), ("N3", "E6", "calle"),
    ("N4", "E4", "avenida"), ("N4", "E6", "avenida"), ("N4", "N7", "calle"),
    ("N5", "E5", "avenida"), ("N5", "E1", "avenida"),
    ("N6", "E1", "avenida"), ("N6", "E3", "via_rapida"),
    ("N7", "E4", "avenida"), ("N7", "E2", "calle"),
    ("E2", "E5", "via_rapida"), ("E3", "E6", "via_rapida"),
]


def crear_mapa(factor_trafico=1.0):
    """Construye el grafo de la ciudad con distancia (km) y tiempo (min) en cada tramo."""
    G = nx.Graph()
    for punto, posicion in COORDENADAS.items():
        G.add_node(punto, pos=posicion)
    for desde, hasta, tipo in TRAMOS:
        km = round(math.dist(COORDENADAS[desde], COORDENADAS[hasta]) * 1.25, 2)  # las calles no son rectas
        minutos = km / (VELOCIDAD[tipo] * factor_trafico) * 60
        G.add_edge(desde, hasta, km=km, minutos=minutos, tipo=tipo)
    return G


# %% [markdown]
# ## 3. Funciones de apoyo
#
# * `hora(515)` convierte minutos en texto: `'08:35'`.
# * `revisar_rutas(...)` recorre cada ruta y calcula los km, la carga, la hora de llegada a cada
#   establecimiento y si se cumplen **todas** las reglas. Las dos estrategias se revisan con la misma función,
#   así la comparación es justa.


# %%
def hora(minutos):
    """Convierte minutos desde las 0:00 en texto HH:MM (ej. 515 -> '08:35')."""
    minutos = round(minutos)
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def revisar_rutas(caso, rutas, no_atendidos, distancia, tiempo):
    """Calcula km, carga, llegadas y regreso de cada ruta, y revisa si cumple las reglas."""
    detalle, km_total = [], 0
    cumple = len(no_atendidos) == 0                     # nadie debe quedar sin insumos
    for ruta in rutas:
        reloj, carga, km, llegadas = caso["hora_salida"], 0, 0, []
        for desde, hasta in zip(ruta, ruta[1:]):        # tramo por tramo
            km += distancia[desde][hasta]
            reloj += tiempo[desde][hasta]
            if hasta != ALMACEN:
                carga += caso["demanda"][hasta]
                llegadas.append((hasta, reloj))
                cumple = cumple and reloj <= caso["hora_limite"][hasta]
                reloj += caso["descarga"]
        cumple = cumple and carga <= caso["capacidad"] and reloj <= caso["hora_cierre"]
        km_total += km
        detalle.append({"ruta": ruta, "km": km, "carga": carga, "llegadas": llegadas, "regreso": reloj})
    return {"km_total": km_total, "cumple": cumple, "rutas": detalle, "no_atendidos": no_atendidos}


def mostrar(titulo, resultado):
    """Imprime el resultado de forma ordenada."""
    print(titulo)
    for i, r in enumerate(resultado["rutas"], 1):
        llegadas = ", ".join(f"{e} {hora(h)}" for e, h in r["llegadas"])
        print(f"  Vehículo {i}: {' -> '.join(r['ruta'])}")
        print(f"     {r['carga']} kg | {r['km']:.2f} km | llegadas: {llegadas} | regreso {hora(r['regreso'])}")
    if resultado["no_atendidos"]:
        print("  SIN ATENDER:", ", ".join(resultado["no_atendidos"]))
    print(f"  DISTANCIA TOTAL: {resultado['km_total']:.2f} km | "
          f"¿Cumple todas las reglas? {'SÍ' if resultado['cumple'] else 'NO'}")


def dibujar_rutas(G, resultado, titulo):
    """Dibuja el mapa y encima las rutas (cada vehículo con un color)."""
    pos = nx.get_node_attributes(G, "pos")
    plt.figure(figsize=(6, 5.5))
    nx.draw_networkx_edges(G, pos, edge_color="#cccccc", width=1.5)
    colores = ["#00b894", "#6a4ce2"]
    for i, r in enumerate(resultado["rutas"]):
        tramos = []
        for desde, hasta in zip(r["ruta"], r["ruta"][1:]):
            camino = nx.shortest_path(G, desde, hasta, weight="km")   # solo para dibujar
            tramos += list(zip(camino, camino[1:]))
        nx.draw_networkx_edges(G, pos, edgelist=tramos, edge_color=colores[i], width=3.5,
                               arrows=True, arrowstyle="-|>", arrowsize=12, node_size=400)
        plt.plot([], [], color=colores[i], lw=3, label=f"Vehículo {i + 1}: {r['km']:.2f} km")
    puntos = [ALMACEN] + list(PEDIDOS)
    nx.draw_networkx_nodes(G, pos, nodelist=puntos, node_size=400, node_color="white", edgecolors="black")
    nx.draw_networkx_nodes(G, pos, nodelist=PRIORITARIOS, node_size=400, node_color="#fde9e9",
                           edgecolors="#c62828", linewidths=2)
    nx.draw_networkx_labels(G, pos, labels={p: p for p in puntos}, font_size=8, font_weight="bold")
    plt.title(f"{titulo}\nDistancia total: {resultado['km_total']:.2f} km", loc="left")
    plt.legend(loc="lower left", fontsize=8)
    plt.axis("off")
    plt.tight_layout()


# %% [markdown]
# ## 4. Paso 1: Floyd-Warshall (camino más corto entre todos los pares)
#
# Se arma una tabla con la distancia directa entre cada par de puntos (infinito si no hay calle directa).
# Luego, para cada punto intermedio `k`, se pregunta:
#
# > ¿Es más corto ir de `i` a `j` pasando por `k`?  Es decir, ¿`d[i][k] + d[k][j] < d[i][j]`?
#
# Si la respuesta es sí, se actualiza la tabla. Cada respuesta queda **guardada** y se **reutiliza** en las
# siguientes preguntas: eso es programación dinámica.


# %%
def floyd_warshall(G, puntos):
    """Tabla de distancias (km) y tiempos (min) más cortos entre todos los pares de puntos."""
    nodos = list(G.nodes)
    d = {i: {j: math.inf for j in nodos} for i in nodos}
    t = {i: {j: math.inf for j in nodos} for i in nodos}
    for i in nodos:
        d[i][i], t[i][i] = 0, 0
    for i, j, tramo in G.edges(data=True):              # distancias directas
        d[i][j] = d[j][i] = tramo["km"]
        t[i][j] = t[j][i] = tramo["minutos"]
    for k in nodos:                                     # punto intermedio
        for i in nodos:
            for j in nodos:
                if d[i][k] + d[k][j] < d[i][j] - 1e-9:  # ¿es más corto pasando por k?
                    d[i][j] = d[i][k] + d[k][j]
                    t[i][j] = t[i][k] + t[k][j]
    distancia = {p: {q: d[p][q] for q in puntos} for p in puntos}
    tiempo = {p: {q: t[p][q] for q in puntos} for p in puntos}
    return distancia, tiempo


# %% [markdown]
# ## 5. Paso 2a: Held-Karp (mejor ruta para cada grupo)
#
# Un **subproblema** es: *"¿cuál es la mejor forma de salir del almacén, visitar exactamente este grupo
# de establecimientos y terminar en este último?"*
#
# * Primero se resuelven los grupos de **1** establecimiento (salir del almacén e ir directo).
# * Con ellos se arman los grupos de **2**, con estos los de **3**, y así sucesivamente.
#   Para extender una ruta solo se le agrega un establecimiento más: **se reutiliza lo ya calculado**.
# * Solo se guardan rutas que cumplen la capacidad (70 kg) y las horas límite.
#
# Como también importan los horarios, para cada subproblema se guardan las opciones que no son peores que
# otra en distancia **y** en hora a la vez (por ejemplo, una ruta un poco más larga pero que llega antes puede
# servir después para alcanzar a un prioritario).
#
# Al final, a cada grupo se le suma el regreso al almacén y se guarda su **mejor ruta**.


# %%
def agregar_opcion(opciones, nueva):
    """Guarda (km, hora, ruta) solo si ninguna otra opción es mejor o igual en km Y en hora."""
    km, reloj = nueva[0], nueva[1]
    for otra in opciones:
        if otra[0] <= km and otra[1] <= reloj:
            return                                       # 'nueva' no aporta nada
    opciones[:] = [o for o in opciones if not (km <= o[0] and reloj <= o[1])]
    opciones.append(nueva)


def mejores_rutas_por_grupo(caso, distancia, tiempo):
    """Held-Karp: mejor ruta (ida y vuelta al almacén) para cada grupo de establecimientos."""
    destinos, demanda = caso["establecimientos"], caso["demanda"]
    tabla = {}          # tabla[(grupo, ultimo)] = lista de opciones (km, hora_llegada, ruta)

    # Subproblemas más pequeños: grupos de un solo establecimiento
    for e in destinos:
        llegada = caso["hora_salida"] + tiempo[ALMACEN][e]
        if demanda[e] <= caso["capacidad"] and llegada <= caso["hora_limite"][e]:
            tabla[(frozenset([e]), e)] = [(distancia[ALMACEN][e], llegada, [ALMACEN, e])]

    # Grupos de tamaño 2, 3, ... construidos a partir de los anteriores
    for tamano in range(1, len(destinos)):
        for (grupo, ultimo), opciones in list(tabla.items()):
            if len(grupo) != tamano:
                continue
            for km, reloj, ruta in opciones:
                for siguiente in destinos:
                    if siguiente in grupo:
                        continue
                    nuevo_grupo = grupo | {siguiente}
                    if sum(demanda[e] for e in nuevo_grupo) > caso["capacidad"]:
                        continue                                          # no entra en el vehículo
                    llegada = reloj + caso["descarga"] + tiempo[ultimo][siguiente]
                    if llegada > caso["hora_limite"][siguiente]:
                        continue                                          # llegaría tarde
                    nueva = (km + distancia[ultimo][siguiente], llegada, ruta + [siguiente])
                    agregar_opcion(tabla.setdefault((nuevo_grupo, siguiente), []), nueva)

    # Cerrar cada ruta volviendo al almacén y quedarse con la mejor de cada grupo
    mejor = {frozenset(): (0, [ALMACEN, ALMACEN])}       # vehículo que no sale
    for (grupo, ultimo), opciones in tabla.items():
        for km, reloj, ruta in opciones:
            regreso = reloj + caso["descarga"] + tiempo[ultimo][ALMACEN]
            km_total = km + distancia[ultimo][ALMACEN]
            if regreso <= caso["hora_cierre"] and km_total < mejor.get(grupo, (math.inf,))[0]:
                mejor[grupo] = (km_total, ruta + [ALMACEN])
    return mejor


# %% [markdown]
# ## 6. Paso 2b: repartir los grupos entre los dos vehículos
#
# Ya conocemos la mejor ruta de cada grupo. Ahora se prueba cada forma de dividir los 6 establecimientos
# en dos grupos (uno por vehículo) y se elige la división con **menor distancia total**.
# Si ninguna división es posible, no existe solución que cumpla todas las reglas.


# %%
def repartir_entre_vehiculos(caso, mejor):
    """Elige cómo dividir los establecimientos entre los 2 vehículos con menor distancia total."""
    todos = frozenset(caso["establecimientos"])
    mejor_km, mejor_rutas = math.inf, None
    for grupo1, (km1, ruta1) in mejor.items():
        grupo2 = todos - grupo1                       # lo que no lleva el vehículo 1
        if grupo2 in mejor:
            km2, ruta2 = mejor[grupo2]
            if km1 + km2 < mejor_km:
                mejor_km, mejor_rutas = km1 + km2, [ruta1, ruta2]
    return mejor_rutas


def estrategia_programacion_dinamica(G, caso):
    """Estrategia completa: Paso 1 (Floyd-Warshall) + Paso 2 (Held-Karp + reparto)."""
    puntos = [ALMACEN] + list(caso["establecimientos"])
    distancia, tiempo = floyd_warshall(G, puntos)
    mejor = mejores_rutas_por_grupo(caso, distancia, tiempo)
    rutas = repartir_entre_vehiculos(caso, mejor)
    if rutas is None:                                 # no hay solución posible
        return revisar_rutas(caso, [], list(caso["establecimientos"]), distancia, tiempo)
    rutas.sort(key=len, reverse=True)                 # primero la ruta con más paradas
    return revisar_rutas(caso, rutas, [], distancia, tiempo)


# %% [markdown]
# ## 7. Ejecución
#
# Se crea el mapa, se ejecuta la estrategia y se mide cuánto tarda (promedio de 1000 ejecuciones).


# %%
if __name__ == "__main__":
    G = crear_mapa()
    resultado = estrategia_programacion_dinamica(G, CASO)
    mostrar("ESTRATEGIA 02 - PROGRAMACIÓN DINÁMICA (Floyd-Warshall + Held-Karp)", resultado)

    inicio = time.perf_counter()
    for _ in range(1000):
        estrategia_programacion_dinamica(G, CASO)
    milisegundos = (time.perf_counter() - inicio) / 1000 * 1000
    print(f"  Tiempo de ejecución: {milisegundos:.3f} ms")


# %% [markdown]
# ### ¿Cuántos subproblemas se guardaron?
# Así se ve la "tabla" de la programación dinámica: cada grupo con su mejor ruta.


# %%
if __name__ == "__main__":
    puntos = [ALMACEN] + ESTABLECIMIENTOS
    distancia, tiempo = floyd_warshall(G, puntos)
    mejor = mejores_rutas_por_grupo(CASO, distancia, tiempo)
    print(f"Grupos con una ruta válida: {len(mejor) - 1}")
    for grupo in sorted(mejor, key=lambda g: (len(g), sorted(g)))[1:8]:
        km, ruta = mejor[grupo]
        print(f"  {{{', '.join(sorted(grupo))}}}: {' -> '.join(ruta)} = {km:.2f} km")
    print("  ...")


# %% [markdown]
# ### Rutas en el mapa
# La programación dinámica agrupa los establecimientos del norte (E1, E5, E2) en un vehículo y los del
# sur (E3, E6, E4) en el otro: es la ruta más corta posible.


# %%
if __name__ == "__main__":
    dibujar_rutas(G, resultado, "Programación dinámica")
    plt.savefig("rutas_programacion_dinamica.png", dpi=150)
    plt.show()
