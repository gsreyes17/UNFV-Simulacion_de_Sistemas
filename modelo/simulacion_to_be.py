"""Modelo de simulación TO-BE de la Mesa de Ayuda de TI (SimPy).

Propuesta de mejora (README, sección 16) sobre el mismo motor de eventos
discretos de simulacion_as_is.py:

  1. Triage automatizado: un bot de Nivel 0 resuelve el 15% de los
     incidentes menores en 1-3 min, sin pasar por la cola de analistas.
  2. Redistribución de recursos: capacidad de 4 analistas (3 + 1).

Se corren los mismos escenarios y semillas que el AS-IS (common random
numbers), de modo que la diferencia observada se debe al cambio de diseño
y no al azar. Genera resultados/resultados_to_be.txt con la tabla
comparativa AS-IS vs TO-BE (README, sección 17).

Requiere haber corrido antes:  python modelo/analisis_datos.py
"""

from pathlib import Path

import pandas as pd

from simulacion_as_is import (
    N_REPLICAS,
    NUM_ANALISTAS,
    SEMILLA_BASE,
    SIM_TIME,
    SLA_ESPERA_MAX,
    cargar_parametros,
    ejecutar_escenario,
    formatear_escenario,
)

BASE = Path(__file__).resolve().parent.parent

NUM_ANALISTAS_TO_BE = NUM_ANALISTAS + 1  # redistribución: 1 analista adicional
P_BOT_NIVEL0 = 0.15                      # 15% resuelto por triage automatizado


def variacion(as_is: float, to_be: float) -> str:
    if as_is == 0:
        return "n/a"
    return f"{(to_be - as_is) / as_is * 100:+.1f}%"


if __name__ == "__main__":
    params = cargar_parametros()

    as_is = ejecutar_escenario("Normal (AS-IS)", params)
    to_be = ejecutar_escenario(
        f"TO-BE (bot Nivel 0 {P_BOT_NIVEL0 * 100:.0f}% + {NUM_ANALISTAS_TO_BE} analistas)",
        params, num_analistas=NUM_ANALISTAS_TO_BE, p_bot=P_BOT_NIVEL0,
    )

    ra, rt = as_is["resumen"], to_be["resumen"]
    filas = [
        ("Tiempo promedio de espera (min)",
         ra["espera_prom"]["media"], rt["espera_prom"]["media"]),
        ("Tiempo promedio en sistema (min)",
         ra["sistema_prom"]["media"], rt["sistema_prom"]["media"]),
        ("Utilización de analistas (%)",
         ra["utilizacion"]["media"] * 100, rt["utilizacion"]["media"] * 100),
        ("Longitud promedio de cola (tickets)",
         ra["lq_prom"]["media"], rt["lq_prom"]["media"]),
        ("Throughput (tickets/semana)",
         ra["throughput"]["media"], rt["throughput"]["media"]),
        ("Porcentaje SLA cumplido (%)",
         ra["pct_sla"]["media"] * 100, rt["pct_sla"]["media"] * 100),
    ]

    lineas = [
        "=" * 78,
        "RESULTADOS DEL MODELO TO-BE - Mesa de Ayuda de Gestión de Incidentes de TI",
        "=" * 78,
        f"Mejoras: bot de triage Nivel 0 (resuelve {P_BOT_NIVEL0 * 100:.0f}% de "
        f"incidentes menores en 1-3 min)\n         + 1 analista adicional "
        f"({NUM_ANALISTAS} -> {NUM_ANALISTAS_TO_BE}).",
        f"Configuración: horizonte {SIM_TIME:.0f} min (1 semana) | {N_REPLICAS} réplicas | "
        f"mismas semillas que AS-IS (common random numbers, base {SEMILLA_BASE}) | "
        f"SLA de espera {SLA_ESPERA_MAX:.0f} min",
        "",
        formatear_escenario(as_is),
        "",
        formatear_escenario(to_be),
        "",
        "-" * 78,
        "TABLA COMPARATIVA AS-IS vs TO-BE (README, sección 17)",
        "-" * 78,
        f"{'Indicador':38} {'AS-IS':>10} {'TO-BE':>10} {'Variación':>12}",
    ]
    for nombre, va, vt in filas:
        lineas.append(f"{nombre:38} {va:10.1f} {vt:10.1f} {variacion(va, vt):>12}")
    lineas.append("")

    texto = "\n".join(lineas)
    print(texto)

    salida = BASE / "resultados" / "resultados_to_be.txt"
    salida.write_text(texto, encoding="utf-8")

    # CSV con las réplicas de ambos modelos (una fila por réplica)
    filas_csv = []
    for e in (as_is, to_be):
        for i, rep in enumerate(e["replicas"]):
            fila = {"escenario": e["nombre"], "replica": i,
                    "semilla": SEMILLA_BASE + i}
            fila.update(rep)
            filas_csv.append(fila)
    csv_path = BASE / "resultados" / "resultados_to_be.csv"
    pd.DataFrame(filas_csv).to_csv(csv_path, index=False)

    print(f"Guardado: {salida}")
    print(f"Guardado: {csv_path}")
