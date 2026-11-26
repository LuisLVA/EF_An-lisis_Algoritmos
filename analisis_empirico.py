"""
Análisis empírico: compara la Estrategia 01 (voraz) con la Estrategia 02 (programación dinámica).

  1) Caso de Trujillo en 4 escenarios de tráfico.
  2) Robustez: 200 casos aleatorios de 6 establecimientos (tráfico normal y con congestión).
  3) Escalabilidad: tiempo de ejecución con 4 a 14 establecimientos.
  La fuerza bruta (probar todas las combinaciones) se usa solo para comprobar que la
  programación dinámica encuentra la mejor ruta.

Ejecutar:  python analisis_empirico.py      (tarda unos 2 a 4 minutos)
"""
import itertools
import json
import math
import os
import random
import statistics
import time

import estrategia_01_voraz as voraz
import estrategia_02_programacion_dinamica as pd

ALMACEN = "A"
CASO = voraz.CASO
os.makedirs("resultados", exist_ok=True)


def cronometrar(funcion, *args, repeticiones=1):
    """Devuelve (resultado, mediana del tiempo en milisegundos)."""
    resultado = funcion(*args)                       # una ejecución de calentamiento
    tiempos = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        resultado = funcion(*args)
        tiempos.append((time.perf_counter() - inicio) * 1000)
    return resultado, statistics.median(tiempos)


# -----------------------------------------------------------------------------
# Fuerza bruta (solo para validar)
# -----------------------------------------------------------------------------
def fuerza_bruta(caso, distancia, tiempo):
    """Prueba TODOS los grupos y TODOS los órdenes posibles. Devuelve los km de la mejor solución."""
    destinos = caso["establecimientos"]
    mejor = {frozenset(): 0}
    for tamano in range(1, len(destinos) + 1):
        for grupo in itertools.combinations(destinos, tamano):
            if sum(caso["demanda"][e] for e in grupo) > caso["capacidad"]:
                continue
            for orden in itertools.permutations(grupo):
                km, reloj, actual, valido = 0, caso["hora_salida"], ALMACEN, True
                for e in orden:
                    reloj += tiempo[actual][e]
                    if reloj > caso["hora_limite"][e]:
                        valido = False
                        break
                    reloj += caso["descarga"]
                    km += distancia[actual][e]
                    actual = e
                if not valido:
                    continue
                reloj += tiempo[actual][ALMACEN]
                km += distancia[actual][ALMACEN]
                clave = frozenset(grupo)
                if reloj <= caso["hora_cierre"] and km < mejor.get(clave, math.inf):
                    mejor[clave] = km
    todos = frozenset(destinos)
    return min((km + mejor[todos - g] for g, km in mejor.items() if todos - g in mejor), default=math.inf)


def ruteo_voraz(caso, distancia, tiempo):
    rutas, no_atendidos = voraz.vecino_mas_cercano(caso, distancia, tiempo)
    return voraz.revisar_rutas(caso, rutas, no_atendidos, distancia, tiempo)


def ruteo_pd(caso, distancia, tiempo):
    mejor = pd.mejores_rutas_por_grupo(caso, distancia, tiempo)
    rutas = pd.repartir_entre_vehiculos(caso, mejor)
    if rutas is None:
        return voraz.revisar_rutas(caso, [], list(caso["establecimientos"]), distancia, tiempo)
    return voraz.revisar_rutas(caso, rutas, [], distancia, tiempo)


# -----------------------------------------------------------------------------
# Casos aleatorios
# -----------------------------------------------------------------------------
def caso_aleatorio(n, semilla, factor_trafico=1.0):
    """n establecimientos en un área de 10 x 10 km, mismas reglas del caso de Trujillo."""
    rnd = random.Random(semilla)
    puntos = [ALMACEN] + [f"E{i}" for i in range(1, n + 1)]
    pos = {ALMACEN: (0.0, 0.0)}
    pos.update({p: (rnd.uniform(-5, 5), rnd.uniform(-5, 5)) for p in puntos[1:]})
    distancia = {p: {} for p in puntos}
    tiempo = {p: {} for p in puntos}
    for i, p in enumerate(puntos):
        distancia[p][p] = tiempo[p][p] = 0
        for q in puntos[i + 1:]:
            km = math.dist(pos[p], pos[q]) * rnd.uniform(1.15, 1.45)
            velocidad = rnd.choice([40, 25, 25, 15]) * factor_trafico
            distancia[p][q] = distancia[q][p] = km
            tiempo[p][q] = tiempo[q][p] = km / velocidad * 60
    pesos = [rnd.random() + 0.3 for _ in range(n)]
    demanda = [5 + round((120 - 5 * n) * w / sum(pesos)) for w in pesos]
    demanda[-1] += 120 - sum(demanda)                # total exacto: 120 kg
    destinos = puntos[1:]
    prioritarios = set(rnd.sample(destinos, 2))
    caso = dict(CASO, establecimientos=destinos, demanda=dict(zip(destinos, demanda)),
                hora_limite={e: 11 * 60 if e in prioritarios else 13 * 60 for e in destinos})
    return caso, distancia, tiempo


def resumen_json(res):
    return {"km": round(res["km_total"], 2), "cumple": res["cumple"], "no_atendidos": res["no_atendidos"],
            "regreso": voraz.hora(max(r["regreso"] for r in res["rutas"])) if res["rutas"] else "-",
            "rutas": [{"ruta": r["ruta"], "km": round(r["km"], 2), "carga": r["carga"],
                       "llegadas": [(e, voraz.hora(h)) for e, h in r["llegadas"]],
                       "regreso": voraz.hora(r["regreso"])} for r in res["rutas"]]}


if __name__ == "__main__":
    salida = {}
    print("=" * 84)
    print(" ANÁLISIS EMPÍRICO: ALGORITMO VORAZ vs. PROGRAMACIÓN DINÁMICA")
    print("=" * 84)

    # ------------------------------------------------------------- caso base
    G = voraz.crear_mapa()
    puntos = [ALMACEN] + CASO["establecimientos"]
    (d1, t1), ms_dij = cronometrar(voraz.tabla_con_dijkstra, G, puntos, repeticiones=1000)
    (d2, t2), ms_fw = cronometrar(pd.floyd_warshall, G, puntos, repeticiones=1000)
    iguales = all(abs(d1[a][b] - d2[a][b]) < 1e-9 and abs(t1[a][b] - t2[a][b]) < 1e-9
                  for a in puntos for b in puntos)
    _, ms_vec = cronometrar(voraz.vecino_mas_cercano, CASO, d1, t1, repeticiones=1000)
    _, ms_hk = cronometrar(ruteo_pd, CASO, d2, t2, repeticiones=1000)
    km_fb = fuerza_bruta(CASO, d2, t2)
    base_v, base_p = ruteo_voraz(CASO, d1, t1), ruteo_pd(CASO, d2, t2)
    print(f" Dijkstra y Floyd-Warshall dan la misma tabla de distancias: {'SÍ' if iguales else 'NO'}")
    print(f" Fuerza bruta (mejor solución posible): {km_fb:.2f} km -> "
          f"{'la PD encontró la mejor' if abs(km_fb - base_p['km_total']) < 1e-6 else 'REVISAR'}")
    print(f" Tiempos (ms): Dijkstra {ms_dij:.3f} + vecino {ms_vec:.3f} = {ms_dij + ms_vec:.3f} | "
          f"Floyd {ms_fw:.3f} + Held-Karp {ms_hk:.3f} = {ms_fw + ms_hk:.3f}")
    salida["base"] = {"iguales": iguales, "fuerza_bruta_km": round(km_fb, 2),
                      "ms": {"dijkstra": ms_dij, "vecino": ms_vec, "floyd": ms_fw, "held_karp": ms_hk},
                      "matriz_km": {p: {q: round(d2[p][q], 2) for q in puntos} for p in puntos},
                      "matriz_min": {p: {q: round(t2[p][q], 1) for q in puntos} for p in puntos}}

    # ------------------------------------------------------------- escenarios
    escenarios = [("S1", "Tráfico normal, salida 8:00", 1.0, 8 * 60),
                  ("S2", "Hora punta (50 % de velocidad), salida 8:00", 0.5, 8 * 60),
                  ("S3", "Congestión severa (30 %), salida 8:00", 0.3, 8 * 60),
                  ("S4", "Congestión severa (30 %), salida 9:00", 0.3, 9 * 60)]
    print("\n 1) CASO DE TRUJILLO EN 4 ESCENARIOS")
    print(f" {'Escenario':<49}{'Estrategia':<12}{'Km':>7}{'Cumple':>8}{'Regreso':>9}{'Sin atender':>13}")
    salida["escenarios"] = []
    for codigo, texto, factor, sale in escenarios:
        Gs, caso = voraz.crear_mapa(factor), dict(CASO, hora_salida=sale)
        for nombre, funcion in (("Voraz", voraz.estrategia_voraz), ("PD", pd.estrategia_programacion_dinamica)):
            res, ms = cronometrar(funcion, Gs, caso, repeticiones=300)
            r = resumen_json(res)
            print(f" {codigo + ' ' + texto:<49}{nombre:<12}{r['km']:7.2f}{'SÍ' if r['cumple'] else 'NO':>8}"
                  f"{r['regreso']:>9}{', '.join(r['no_atendidos']) or '-':>13}")
            salida["escenarios"].append(dict(r, escenario=codigo, descripcion=texto, estrategia=nombre, ms=ms))

    # ------------------------------------------------------------- robustez
    print("\n 2) ROBUSTEZ: 200 CASOS ALEATORIOS DE 6 ESTABLECIMIENTOS")
    salida["robustez"] = {}
    for etiqueta, factor in (("normal", 1.0), ("congestion", 0.3)):
        brechas, no_factible, igual_fb, validos, semilla = [], 0, 0, 0, 0
        while validos < 200:
            semilla += 1
            caso, d, t = caso_aleatorio(6, 1000 + semilla, factor)
            p = ruteo_pd(caso, d, t)
            if not p["cumple"]:
                continue                               # caso sin solución posible
            validos += 1
            igual_fb += abs(fuerza_bruta(caso, d, t) - p["km_total"]) < 1e-6
            v = ruteo_voraz(caso, d, t)
            if not v["cumple"]:
                no_factible += 1
            else:
                brechas.append((v["km_total"] - p["km_total"]) / p["km_total"] * 100)
        r = {"pd_igual_fuerza_bruta": igual_fb, "voraz_no_cumple": no_factible,
             "voraz_cumple": len(brechas), "voraz_optimo": sum(b < 1e-6 for b in brechas),
             "brecha_promedio": statistics.mean(brechas), "brecha_mediana": statistics.median(brechas),
             "brecha_maxima": max(brechas), "brechas": brechas}
        salida["robustez"][etiqueta] = r
        print(f" [{etiqueta:<10}] PD = fuerza bruta en {igual_fb}/200 | voraz no cumple: {no_factible} | "
              f"voraz óptimo: {r['voraz_optimo']}/{len(brechas)} | exceso prom. {r['brecha_promedio']:.2f} % "
              f"| máx. {r['brecha_maxima']:.2f} %")

    # ------------------------------------------------------------- escalabilidad
    print("\n 3) ESCALABILIDAD (promedio de 5 casos por tamaño)")
    salida["escalabilidad"] = []
    for n in range(4, 15):
        t_v, t_p, t_fb, brechas, semilla = [], [], [], [], 0
        while len(t_p) < 5:
            semilla += 1
            caso, d, t = caso_aleatorio(n, 50000 + 100 * n + semilla)
            p, ms_p = cronometrar(ruteo_pd, caso, d, t, repeticiones=3 if n <= 10 else 1)
            if not p["cumple"]:
                continue
            v, ms_v = cronometrar(ruteo_voraz, caso, d, t, repeticiones=50)
            t_p.append(ms_p)
            t_v.append(ms_v)
            if v["cumple"]:
                brechas.append((v["km_total"] - p["km_total"]) / p["km_total"] * 100)
            if n <= 12:
                km_fb, ms_fb = cronometrar(fuerza_bruta, caso, d, t)
                assert abs(km_fb - p["km_total"]) < 1e-6
                t_fb.append(ms_fb)
        fila = {"n": n, "voraz_ms": statistics.mean(t_v), "pd_ms": statistics.mean(t_p),
                "fuerza_bruta_ms": statistics.mean(t_fb) if t_fb else None,
                "brecha": statistics.mean(brechas) if brechas else None}
        salida["escalabilidad"].append(fila)
        fb = f"{fila['fuerza_bruta_ms']:11.2f}" if t_fb else f"{'-':>11}"
        br = f"{fila['brecha']:6.2f}" if brechas else f"{'-':>6}"
        print(f" n={n:2d} | voraz {fila['voraz_ms']:7.3f} ms | PD {fila['pd_ms']:10.2f} ms | "
              f"fuerza bruta {fb} ms | exceso del voraz {br} %")

    with open("resultados/resultados.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)
    print("\n Resultados guardados en resultados/resultados.json")
