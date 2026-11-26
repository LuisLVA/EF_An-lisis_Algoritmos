"""
Estrategia 01: Algoritmo voraz (Dijkstra + vecino más cercano)
Proyecto: Optimización del enrutamiento logístico de soporte médico (Trujillo)

Ejecutar:  python estrategia_01_voraz.py
En VS Code también se puede ejecutar celda por celda ("Run Cell") gracias a las marcas # %%
"""


# %% [markdown]
# # Estrategia 01: Algoritmo voraz
# **Proyecto:** Optimización del enrutamiento logístico de soporte médico (Trujillo)
#
# **Idea en una frase:** en cada paso se toma la decisión que *parece* mejor en ese momento
# (ir al lugar más cercano) y nunca se vuelve atrás.
#
# El programa tiene dos pasos:
# 1. **Dijkstra** (voraz): calcula la distancia más corta entre todos los puntos importantes del mapa.
# 2. **Vecino más cercano** (voraz): cada vehículo va siempre al establecimiento más cercano que todavía
#    pueda atender sin romper ninguna regla.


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
# ## 4. Paso 1: Dijkstra (camino más corto)
#
# Desde un punto de origen, Dijkstra repite lo siguiente:
# 1. Elige el punto **no visitado más cercano** (esta es la elección voraz).
# 2. Lo marca como visitado.
# 3. Revisa sus vecinos: si pasando por él se llega más rápido a un vecino, actualiza esa distancia.
#
# Se ejecuta una vez desde el almacén y desde cada establecimiento (7 veces) para armar la tabla de
# distancias y tiempos entre todos ellos.


# %%
def dijkstra(G, origen):
    """Distancia (km) y tiempo (min) más cortos desde 'origen' hasta todos los puntos."""
    distancia = {p: math.inf for p in G.nodes}
    tiempo = {p: math.inf for p in G.nodes}
    distancia[origen], tiempo[origen] = 0, 0
    visitados = set()
    while len(visitados) < len(G.nodes):
        # ELECCIÓN VORAZ: el punto no visitado con menor distancia acumulada
        actual = min((p for p in G.nodes if p not in visitados), key=lambda p: distancia[p])
        visitados.add(actual)
        for vecino in G.neighbors(actual):
            tramo = G[actual][vecino]
            nueva = distancia[actual] + tramo["km"]
            if nueva < distancia[vecino] - 1e-9:          # ¿llego más corto pasando por 'actual'?
                distancia[vecino] = nueva
                tiempo[vecino] = tiempo[actual] + tramo["minutos"]
    return distancia, tiempo


def tabla_con_dijkstra(G, puntos):
    """Ejecuta Dijkstra desde cada punto y arma las tablas distancia[a][b] y tiempo[a][b]."""
    distancia, tiempo = {}, {}
    for p in puntos:
        d, t = dijkstra(G, p)
        distancia[p] = {q: d[q] for q in puntos}
        tiempo[p] = {q: t[q] for q in puntos}
    return distancia, tiempo


# %% [markdown]
# ## 5. Paso 2: Vecino más cercano (armar las rutas)
#
# Para cada vehículo:
# 1. Sale del almacén a las 8:00 a. m. con carga 0.
# 2. Mira los establecimientos pendientes y se queda solo con los que **sí puede atender**:
#    le alcanza la capacidad, llega antes de su hora límite y todavía puede regresar antes de la 1:00 p. m.
# 3. De esos, va al **más cercano** (elección voraz), descarga 10 minutos y repite.
# 4. Cuando ya no puede atender a nadie más, regresa al almacén.
#
# Si al final queda algún establecimiento pendiente, la solución **no cumple** (alguien se quedó sin insumos).


# %%
def puede_atender(caso, actual, destino, reloj, carga, tiempo):
    """¿El vehículo puede ir de 'actual' a 'destino' sin romper ninguna regla?"""
    llegada = reloj + tiempo[actual][destino]
    regreso = llegada + caso["descarga"] + tiempo[destino][ALMACEN]
    return (carga + caso["demanda"][destino] <= caso["capacidad"]     # entra en el vehículo
            and llegada <= caso["hora_limite"][destino]               # llega a tiempo
            and regreso <= caso["hora_cierre"])                       # puede volver a tiempo


def vecino_mas_cercano(caso, distancia, tiempo):
    """Arma las rutas eligiendo siempre el establecimiento factible más cercano."""
    pendientes = list(caso["establecimientos"])
    rutas = []
    for _ in range(caso["vehiculos"]):
        ruta, actual = [ALMACEN], ALMACEN
        reloj, carga = caso["hora_salida"], 0
        while True:
            posibles = [d for d in pendientes if puede_atender(caso, actual, d, reloj, carga, tiempo)]
            if not posibles:
                break                                          # ya no puede atender a nadie más
            siguiente = min(posibles, key=lambda d: distancia[actual][d])   # ELECCIÓN VORAZ
            reloj += tiempo[actual][siguiente] + caso["descarga"]
            carga += caso["demanda"][siguiente]
            ruta.append(siguiente)
            pendientes.remove(siguiente)
            actual = siguiente
        ruta.append(ALMACEN)                                   # regresa al almacén
        rutas.append(ruta)
    return rutas, pendientes                                   # pendientes = sin atender


def estrategia_voraz(G, caso):
    """Estrategia completa: Paso 1 (Dijkstra) + Paso 2 (vecino más cercano)."""
    puntos = [ALMACEN] + list(caso["establecimientos"])
    distancia, tiempo = tabla_con_dijkstra(G, puntos)
    rutas, no_atendidos = vecino_mas_cercano(caso, distancia, tiempo)
    return revisar_rutas(caso, rutas, no_atendidos, distancia, tiempo)


# %% [markdown]
# ## 6. Ejecución
#
# Se crea el mapa, se ejecuta la estrategia y se mide cuánto tarda (promedio de 1000 ejecuciones,
# porque una sola es demasiado rápida para medirla bien).


# %%
if __name__ == "__main__":
    G = crear_mapa()
    resultado = estrategia_voraz(G, CASO)
    mostrar("ESTRATEGIA 01 - ALGORITMO VORAZ (Dijkstra + vecino más cercano)", resultado)

    inicio = time.perf_counter()
    for _ in range(1000):
        estrategia_voraz(G, CASO)
    milisegundos = (time.perf_counter() - inicio) / 1000 * 1000
    print(f"  Tiempo de ejecución: {milisegundos:.3f} ms")


# %% [markdown]
# ### Tabla de distancias más cortas (km)
# Resultado del Paso 1. Por ejemplo, del almacén (A) a E1 hay 5.16 km por el camino más corto.


# %%
if __name__ == "__main__":
    puntos = [ALMACEN] + ESTABLECIMIENTOS
    distancia, tiempo = tabla_con_dijkstra(G, puntos)
    print("      " + "".join(f"{q:>7}" for q in puntos))
    for p in puntos:
        print(f"{p:>5} " + "".join(f"{distancia[p][q]:7.2f}" for q in puntos))


# %% [markdown]
# ### Rutas en el mapa
# Observa el error típico del voraz: el vehículo 1 toma los destinos más cercanos (E1, E3, E6) y al
# vehículo 2 le quedan E2, E5 y E4, que están en lados opuestos de la ciudad.


# %%
if __name__ == "__main__":
    dibujar_rutas(G, resultado, "Algoritmo voraz")
    plt.savefig("rutas_voraz.png", dpi=150)
    plt.show()
