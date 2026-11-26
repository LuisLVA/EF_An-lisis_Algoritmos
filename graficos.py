"""
Genera las figuras del informe a partir de resultados/resultados.json.
Ejecutar después de analisis_empirico.py:   python graficos.py
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.lines import Line2D

import estrategia_01_voraz as voraz
import estrategia_02_programacion_dinamica as pd

AZUL, NARANJA, AQUA, VIOLETA = "#257de0", "#f47230", "#00b894", "#6a4ce2"
GRIS, TEXTO, TEXTO2 = "#c9c9c9", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#ececec", "axes.axisbelow": True,
                     "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TEXTO2,
                     "xtick.color": TEXTO2, "ytick.color": TEXTO2,
                     "savefig.dpi": 200, "savefig.bbox": "tight"})
R = json.load(open("resultados/resultados.json", encoding="utf-8"))
PRIOR = voraz.PRIORITARIOS


def base_mapa(ax, G, etiquetas_km=False):
    pos = nx.get_node_attributes(G, "pos")
    for tipo, (ancho, linea) in {"via_rapida": (2.6, "-"), "avenida": (1.8, "-"),
                                 "calle": (1.2, (0, (3, 2)))}.items():
        nx.draw_networkx_edges(G, pos, ax=ax, edge_color=GRIS, width=ancho, style=linea,
                               edgelist=[(u, v) for u, v, t in G.edges(data="tipo") if t == tipo])
    if etiquetas_km:
        nx.draw_networkx_edge_labels(G, pos, ax=ax, font_size=6.5, font_color=TEXTO2, rotate=False,
                                     bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85),
                                     edge_labels={(u, v): f"{a['km']:.2f}" for u, v, a in G.edges(data=True)})
    cruces = [n for n in G if n.startswith("N")]
    normales = [e for e in voraz.ESTABLECIMIENTOS if e not in PRIOR]
    nx.draw_networkx_nodes(G, pos, nodelist=cruces, ax=ax, node_size=60, node_color="white",
                           edgecolors="#9e9e9e")
    nx.draw_networkx_nodes(G, pos, nodelist=normales, ax=ax, node_size=420, node_color="white",
                           edgecolors=TEXTO, linewidths=1.4)
    nx.draw_networkx_nodes(G, pos, nodelist=PRIOR, ax=ax, node_size=420, node_color="#fde9e9",
                           edgecolors="#c62828", linewidths=2, node_shape="D")
    nx.draw_networkx_nodes(G, pos, nodelist=["A"], ax=ax, node_size=560, node_color=TEXTO, node_shape="s")
    nx.draw_networkx_labels(G, pos, ax=ax, labels={e: e for e in voraz.ESTABLECIMIENTOS},
                            font_size=8, font_weight="bold")
    nx.draw_networkx_labels(G, pos, ax=ax, labels={"A": "A"}, font_size=9, font_weight="bold",
                            font_color="white")
    ax.set_aspect("equal")
    ax.axis("off")


def figura_red():
    G = voraz.crear_mapa()
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    base_mapa(ax, G, etiquetas_km=True)
    pos = nx.get_node_attributes(G, "pos")
    for n in G:
        if n.startswith("N"):
            ax.annotate(n, pos[n], xytext=(5, 5), textcoords="offset points", fontsize=7, color=TEXTO2)
    ax.legend(handles=[
        Line2D([], [], marker="s", ls="", color=TEXTO, ms=10, label="Almacén central (A)"),
        Line2D([], [], marker="o", ls="", mfc="white", mec=TEXTO, ms=10, label="Establecimiento"),
        Line2D([], [], marker="D", ls="", mfc="#fde9e9", mec="#c62828", ms=9, label="Prioritario (antes de 11:00)"),
        Line2D([], [], marker="o", ls="", mfc="white", mec="#9e9e9e", ms=6, label="Cruce de calles (N)"),
        Line2D([], [], color=GRIS, lw=2.6, label="Vía rápida (40 km/h)"),
        Line2D([], [], color=GRIS, lw=1.8, label="Avenida (25 km/h)"),
        Line2D([], [], color=GRIS, lw=1.2, ls=(0, (3, 2)), label="Calle (15 km/h)")],
        loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=8.5)
    ax.set_title("Mapa simulado (km de cada tramo)", fontsize=11, loc="left")
    fig.savefig("resultados/fig_red_vial.png")
    plt.close(fig)


def figura_rutas():
    G = voraz.crear_mapa()
    pos = nx.get_node_attributes(G, "pos")
    fig, ejes = plt.subplots(1, 2, figsize=(10.5, 5.4))
    for ax, (funcion, titulo) in zip(ejes, ((voraz.estrategia_voraz, "Estrategia 01: algoritmo voraz"),
                                            (pd.estrategia_programacion_dinamica, "Estrategia 02: programación dinámica"))):
        res = funcion(G, voraz.CASO)
        base_mapa(ax, G)
        for i, (r, color) in enumerate(zip(res["rutas"], (AQUA, VIOLETA))):
            tramos = []
            for a, b in zip(r["ruta"], r["ruta"][1:]):
                camino = nx.shortest_path(G, a, b, weight="km")
                tramos += list(zip(camino, camino[1:]))
            nx.draw_networkx_edges(G, pos, edgelist=tramos, ax=ax, edge_color=color, width=3.2,
                                   arrows=True, arrowstyle="-|>", arrowsize=11, node_size=420,
                                   connectionstyle=f"arc3,rad={0.06 if i == 0 else -0.06}")
            ax.plot([], [], color=color, lw=3, label=f"Vehículo {i + 1}: {'-'.join(r['ruta'])} ({r['km']:.2f} km)")
        ax.set_title(f"{titulo}\nDistancia total: {res['km_total']:.2f} km", fontsize=11, loc="left")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), frameon=False, fontsize=8.5)
    fig.savefig("resultados/fig_rutas.png")
    plt.close(fig)


def figura_escenarios():
    esc = R["escenarios"]
    codigos = list(dict.fromkeys(e["escenario"] for e in esc))
    nombres = {"S1": "S1\nNormal", "S2": "S2\nHora punta", "S3": "S3\nCongestión", "S4": "S4\nCongestión\n+ salida 9:00"}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for k, (est, color, etiqueta) in enumerate((("Voraz", NARANJA, "Estrategia 01: voraz"),
                                                 ("PD", AZUL, "Estrategia 02: programación dinámica"))):
        datos = [next(e for e in esc if e["escenario"] == c and e["estrategia"] == est) for c in codigos]
        xs = [i + (k - 0.5) * 0.39 for i in range(len(codigos))]
        barras = ax.bar(xs, [e["km"] for e in datos], 0.36, color=color, label=etiqueta)
        for b, e in zip(barras, datos):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8,
                    f"{e['km']:.2f}" + ("" if e["cumple"] else "\nNO cumple"), ha="center", fontsize=8)
            if not e["cumple"]:
                b.set_hatch("///")
                b.set_edgecolor("white")
    ax.set_xticks(range(len(codigos)))
    ax.set_xticklabels([nombres[c] for c in codigos], fontsize=9)
    ax.set_ylabel("Distancia total (km)")
    ax.set_ylim(0, 72)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", frameon=False, ncol=2)
    sin = sorted({x for e in esc if not e["cumple"] for x in e["no_atendidos"]})
    if sin:
        ax.text(1.0, -0.27, f"Barra rayada: no cumple las reglas ({', '.join(sin)} queda sin atender).",
                transform=ax.transAxes, ha="right", fontsize=8, color=TEXTO2)
    fig.savefig("resultados/fig_escenarios.png")
    plt.close(fig)


def figura_brechas():
    fig, ejes = plt.subplots(1, 2, figsize=(9.5, 3.6), sharey=True)
    for ax, (clave, titulo) in zip(ejes, (("normal", "Tráfico normal"), ("congestion", "Congestión (30 % de velocidad)"))):
        r = R["robustez"][clave]
        ax.hist(r["brechas"], bins=list(range(0, 45, 5)), color=NARANJA, edgecolor="white", linewidth=2)
        ax.set_title(f"{titulo}\nel voraz no cumple en {r['voraz_no_cumple']} de 200 casos", fontsize=10, loc="left")
        ax.set_xlabel("Exceso del voraz sobre la mejor ruta (%)")
        ax.axvline(r["brecha_promedio"], color=TEXTO, lw=1.2, ls="--")
        ax.text(r["brecha_promedio"] + 1, ax.get_ylim()[1] * 0.85, f"promedio {r['brecha_promedio']:.1f} %", fontsize=8)
        ax.grid(axis="x", visible=False)
    ejes[0].set_ylabel("N.° de casos")
    fig.savefig("resultados/fig_brechas.png")
    plt.close(fig)


def figura_escalabilidad():
    filas = R["escalabilidad"]
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for campo, color, nombre in (("voraz_ms", NARANJA, "Estrategia 01: voraz"),
                                 ("pd_ms", AZUL, "Estrategia 02: programación dinámica"),
                                 ("fuerza_bruta_ms", AQUA, "Fuerza bruta (validación)")):
        xs, ys = zip(*[(f["n"], f[campo]) for f in filas if f[campo] is not None])
        ax.plot(xs, ys, color=color, lw=2, marker="o", ms=5, label=nombre)
        ax.annotate(f"{ys[-1]:,.0f} ms" if ys[-1] >= 1 else f"{ys[-1]:.3f} ms", (xs[-1], ys[-1]),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=8)
    ax.axvline(6, color="#9e9e9e", lw=1, ls=":")
    ax.text(6.1, 8, "caso Trujillo\n(n = 6)", fontsize=8, color=TEXTO2)
    ax.set_yscale("log")
    ax.set_xlabel("Número de establecimientos (n)")
    ax.set_ylabel("Tiempo de ejecución (ms, escala log)")
    ax.set_xticks([f["n"] for f in filas])
    ax.legend(loc="upper left", frameon=False)
    fig.savefig("resultados/fig_escalabilidad.png")
    plt.close(fig)


if __name__ == "__main__":
    figura_red()
    figura_rutas()
    figura_escenarios()
    figura_brechas()
    figura_escalabilidad()
    print("Figuras guardadas en la carpeta resultados/")
