"""Modelo de simulación AS-IS de la Mesa de Ayuda de TI (SimPy).

Simulación de eventos discretos del proceso de Gestión de Incidentes
(README, secciones 7, 12 y 14-15):

  - Llegadas de tickets ~ Exponencial (media estimada del dataset).
  - Cola única con disciplina por prioridad (1-Critical primero):
    simpy.PriorityResource con NUM_ANALISTAS servidores.
  - Tiempo de servicio ~ Lognormal (forma ajustada al dataset, media
    efectiva de 50 min; ver analisis_datos.py).
  - Compuerta ¿resuelto? ~ Bernoulli(p_primer_contacto); si no se resuelve
    el ticket se reasigna (vuelve a la cola) hasta MAX_REASIGNACIONES veces.

Corre N_REPLICAS réplicas independientes de una semana (10 080 min) por
escenario y reporta media, desviación estándar e IC95 (t de Student) de:
tiempo promedio de espera, tiempo en sistema, utilización de analistas y
% de tickets dentro del SLA de espera.

Escenarios (README, sección 15):
  Normal      parámetros estimados del dataset
  Optimista   tiempo de servicio -20% (base de conocimiento)
  Pesimista   tasa de llegadas +30%
  Calendario real  servicio lognormal SIN reescalar (media ~10 708 min):
                   evidencia el colapso del sistema y justifica el uso de
                   la media efectiva (ver sección V&V del informe).

Requiere haber corrido antes:  python modelo/analisis_datos.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import simpy
from scipy import stats

BASE = Path(__file__).resolve().parent.parent

NUM_ANALISTAS = 3
SIM_TIME = 10_080.0        # 1 semana en minutos
N_REPLICAS = 30
SLA_ESPERA_MAX = 30.0      # min de espera máxima para cumplir SLA
MAX_REASIGNACIONES = 3
SEMILLA_BASE = 1000        # semilla de la réplica i = SEMILLA_BASE + i


def cargar_parametros() -> dict:
    with open(BASE / "Datos" / "parametros.json", encoding="utf-8") as f:
        return json.load(f)


def correr_replica(seed: int, params: dict, media_llegadas: float,
                   factor_servicio: float, num_analistas: int,
                   usar_calendario: bool = False, p_bot: float = 0.0,
                   sim_time: float = SIM_TIME) -> dict:
    """Una réplica del modelo; devuelve las métricas de la réplica."""
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    analistas = simpy.PriorityResource(env, capacity=num_analistas)

    p_resuelto = params["p_primer_contacto"]
    # Un ticket puede pasar varias veces por un analista (reasignaciones); la
    # media de servicio es POR TICKET, así que se reparte entre las pasadas
    # esperadas para no inflar la carga total del sistema.
    q = 1.0 - p_resuelto
    e_pasadas = (1.0 - q ** (MAX_REASIGNACIONES + 1)) / (1.0 - q)
    if usar_calendario:
        media_total = params["servicio"]["media_calendario_min"]
        s = params["servicio"]["s_calendario"]
    else:
        media_total = params["servicio"]["media_efectiva_min"]
        s = params["servicio"]["s_efectivo"]
    # E[lognorm(s, scale)] = scale * exp(s^2/2)
    scale = (media_total / e_pasadas) / np.exp(s ** 2 / 2) * factor_servicio
    nombres_prio = list(params["prioridades"].keys())
    probs_prio = list(params["prioridades"].values())

    m = {"llegados": 0, "atendidos": 0, "resueltos_bot": 0, "sla_ok": 0,
         "ocupado": 0.0, "esperas": [], "sistema": []}
    muestras_cola = []

    def monitor_cola():
        # Muestrea la longitud de la cola cada minuto (no consume números
        # aleatorios, así que no altera los resultados de las réplicas).
        while True:
            muestras_cola.append(len(analistas.queue))
            yield env.timeout(1.0)

    def atencion_ticket(llegada: float, prio_num: int):
        espera_total = 0.0
        for _ in range(MAX_REASIGNACIONES + 1):
            inicio_cola = env.now
            with analistas.request(priority=prio_num) as req:
                yield req
                espera_total += env.now - inicio_cola
                dur = rng.lognormal(mean=np.log(scale), sigma=s)
                m["ocupado"] += min(dur, sim_time - env.now)
                yield env.timeout(dur)
            if rng.random() < p_resuelto:
                break
        m["atendidos"] += 1
        m["esperas"].append(espera_total)
        m["sistema"].append(env.now - llegada)
        if espera_total <= SLA_ESPERA_MAX:
            m["sla_ok"] += 1

    def atencion_bot(llegada: float):
        # Triage automatizado Nivel 0 (TO-BE): resuelve sin pasar por la cola
        yield env.timeout(rng.uniform(1.0, 3.0))
        m["resueltos_bot"] += 1
        m["esperas"].append(0.0)
        m["sistema"].append(env.now - llegada)
        m["sla_ok"] += 1

    def llegada_tickets():
        while True:
            yield env.timeout(rng.exponential(media_llegadas))
            m["llegados"] += 1
            if p_bot > 0.0 and rng.random() < p_bot:
                env.process(atencion_bot(env.now))
            else:
                prio = rng.choice(nombres_prio, p=probs_prio)
                env.process(atencion_ticket(env.now, int(prio.split(" ")[0])))

    env.process(llegada_tickets())
    env.process(monitor_cola())
    env.run(until=sim_time)

    completados = m["atendidos"] + m["resueltos_bot"]
    return {
        "espera_prom": float(np.mean(m["esperas"])) if m["esperas"] else np.nan,
        "sistema_prom": float(np.mean(m["sistema"])) if m["sistema"] else np.nan,
        "utilizacion": m["ocupado"] / (num_analistas * sim_time),
        "lq_prom": float(np.mean(muestras_cola)),
        "throughput": float(completados),
        "pct_sla": m["sla_ok"] / completados if completados else np.nan,
        "pct_completados": completados / m["llegados"] if m["llegados"] else np.nan,
        "llegados": m["llegados"],
        "resueltos_bot": m["resueltos_bot"],
    }


def ejecutar_escenario(nombre: str, params: dict, media_llegadas: float = None,
                       factor_servicio: float = 1.0,
                       num_analistas: int = NUM_ANALISTAS,
                       usar_calendario: bool = False, p_bot: float = 0.0,
                       n_replicas: int = N_REPLICAS) -> dict:
    """Corre n réplicas de un escenario y agrega media, desv. e IC95.

    Todas las réplicas usan las semillas SEMILLA_BASE+i, de modo que
    AS-IS y TO-BE comparten los números aleatorios (common random numbers)
    y la comparación entre modelos es más justa.
    """
    if media_llegadas is None:
        media_llegadas = params["llegadas"]["media_min"]

    replicas = [
        correr_replica(SEMILLA_BASE + i, params, media_llegadas,
                       factor_servicio, num_analistas, usar_calendario, p_bot)
        for i in range(n_replicas)
    ]

    resumen = {}
    t_crit = stats.t.ppf(0.975, n_replicas - 1)
    for metrica in ("espera_prom", "sistema_prom", "utilizacion",
                    "lq_prom", "throughput", "pct_sla", "pct_completados"):
        valores = np.array([r[metrica] for r in replicas], dtype=float)
        media = float(np.nanmean(valores))
        desv = float(np.nanstd(valores, ddof=1))
        resumen[metrica] = {
            "media": media, "desv": desv,
            "ic95": float(t_crit * desv / np.sqrt(n_replicas)),
        }
    resumen["llegados_prom"] = float(np.mean([r["llegados"] for r in replicas]))
    resumen["bot_prom"] = float(np.mean([r["resueltos_bot"] for r in replicas]))
    return {"nombre": nombre, "resumen": resumen, "replicas": replicas}


def formatear_escenario(e: dict) -> str:
    r = e["resumen"]
    lineas = [
        f"Escenario: {e['nombre']}",
        f"  Tickets llegados (promedio/replica):   {r['llegados_prom']:8.1f}",
        f"  Tiempo promedio de espera en cola:     {r['espera_prom']['media']:8.1f} "
        f"± {r['espera_prom']['ic95']:.1f} min (IC95)",
        f"  Tiempo promedio en el sistema:         {r['sistema_prom']['media']:8.1f} "
        f"± {r['sistema_prom']['ic95']:.1f} min (IC95)",
        f"  Utilización de analistas:              {r['utilizacion']['media'] * 100:8.1f} "
        f"± {r['utilizacion']['ic95'] * 100:.1f} %",
        f"  Longitud promedio de cola (Lq):        {r['lq_prom']['media']:8.1f} "
        f"± {r['lq_prom']['ic95']:.1f} tickets",
        f"  Throughput (tickets completados/sem):  {r['throughput']['media']:8.1f} "
        f"± {r['throughput']['ic95']:.1f}",
        f"  Tickets dentro del SLA (espera <= {SLA_ESPERA_MAX:.0f} min): "
        f"{r['pct_sla']['media'] * 100:6.1f} ± {r['pct_sla']['ic95'] * 100:.1f} %",
        f"  Tickets completados en la semana:      {r['pct_completados']['media'] * 100:8.1f} %",
    ]
    if r["bot_prom"] > 0:
        lineas.append(f"  Resueltos por bot Nivel 0 (prom/replica): {r['bot_prom']:6.1f}")
    return "\n".join(lineas)


if __name__ == "__main__":
    params = cargar_parametros()
    media_lleg = params["llegadas"]["media_min"]

    escenarios = [
        ejecutar_escenario("Normal (AS-IS)", params),
        ejecutar_escenario("Optimista (servicio -20%)", params, factor_servicio=0.8),
        ejecutar_escenario("Pesimista (llegadas +30%)", params,
                           media_llegadas=media_lleg / 1.3),
        ejecutar_escenario("Calendario real (servicio ~10708 min, sin reescalar)",
                           params, usar_calendario=True),
    ]

    cab = [
        "=" * 78,
        "RESULTADOS DEL MODELO AS-IS - Mesa de Ayuda de Gestión de Incidentes de TI",
        "=" * 78,
        f"Configuración: {NUM_ANALISTAS} analistas | horizonte {SIM_TIME:.0f} min "
        f"(1 semana) | {N_REPLICAS} réplicas | semilla base {SEMILLA_BASE}",
        f"Llegadas ~ Expon(media={media_lleg:.2f} min) | "
        f"Servicio ~ Lognorm(s={params['servicio']['s_efectivo']:.3f}, "
        f"media efectiva={params['servicio']['media_efectiva_min']:.0f} min/ticket) | "
        f"P(resuelto 1er contacto)={params['p_primer_contacto']:.3f} | "
        f"máx {MAX_REASIGNACIONES} reasignaciones",
        "",
    ]
    cuerpo = "\n\n".join(formatear_escenario(e) for e in escenarios)
    nota = (
        "\n\nNota: en el escenario 'Calendario real' el tiempo de servicio usa la "
        "lognormal ajustada\nsin reescalar (media ~10708 min = 7.4 días): la "
        "utilización llega a ~100% y casi ningún\nticket se completa en la semana "
        "-> el sistema colapsa. Esto justifica modelar el tiempo\nEFECTIVO de "
        "atención (50 min) y documentarlo en Verificación y Validación.\n"
    )
    texto = "\n".join(cab) + cuerpo + nota
    print(texto)

    salida = BASE / "resultados" / "resultados_as_is.txt"
    salida.write_text(texto, encoding="utf-8")

    # CSV con todas las réplicas de todos los escenarios (una fila por réplica)
    filas_csv = []
    for e in escenarios:
        for i, rep in enumerate(e["replicas"]):
            fila = {"escenario": e["nombre"], "replica": i,
                    "semilla": SEMILLA_BASE + i}
            fila.update(rep)
            filas_csv.append(fila)
    csv_path = BASE / "resultados" / "resultados_escenarios.csv"
    pd.DataFrame(filas_csv).to_csv(csv_path, index=False)

    # Gráfico de barras (what-if) con IC95
    what_if = escenarios[:3]
    nombres = ["Normal", "Optimista\n(servicio -20%)", "Pesimista\n(llegadas +30%)"]
    medias = [e["resumen"]["espera_prom"]["media"] for e in what_if]
    errores = [e["resumen"]["espera_prom"]["ic95"] for e in what_if]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(nombres, medias, yerr=errores, capsize=6,
           color=["#4878cf", "#6acc65", "#d65f5f"])
    ax.set_ylabel("Tiempo promedio de espera (min)")
    ax.set_title(f"AS-IS: espera promedio por escenario ({N_REPLICAS} réplicas, IC95)")
    fig.tight_layout()
    fig.savefig(BASE / "resultados" / "graficos" / "escenarios_as_is.png", dpi=150)
    plt.close(fig)

    print(f"\nGuardado: {salida}")
    print(f"Guardado: {BASE / 'resultados' / 'graficos' / 'escenarios_as_is.png'}")
