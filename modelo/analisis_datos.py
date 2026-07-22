"""Análisis estadístico del dataset incident_event_log.csv.

Paso 1 del flujo de trabajo (Objetivo específico 1 del README):
lee el event log tipo ServiceNow, lo consolida a un registro por incidente
y estima los parámetros de entrada del modelo de simulación:

  - Tiempos entre llegadas  -> Distribución Exponencial (scipy.stats.expon)
  - Tiempos de servicio     -> Distribución Lognormal   (scipy.stats.lognorm)
  - Prioridad del ticket    -> Distribución discreta empírica
  - Resolución en 1er contacto -> Bernoulli (p = fracción sin reasignaciones)

Genera:
  Datos/parametros.json              parámetros para simulacion_as_is.py / to_be.py
  Datos/llegadas.txt                 muestras de tiempos entre llegadas (min)
  Datos/salidas.txt                  muestras de tiempos de servicio (min)
  resultados/graficos/hist_llegadas.png
  resultados/graficos/hist_servicio.png

Notas metodológicas (ver sección V&V del informe):

1. El tiempo de servicio CALENDARIO (resolved_at - opened_at) promedia
   ~10 708 min (~7.4 días) porque incluye noches, fines de semana y tiempos
   muertos del ticket; no es tiempo efectivo de atención del analista.
   (El README cita 5 151 min de una estimación preliminar; con las fechas
   parseadas correctamente como día/mes/año el valor es 10 708 min.)
2. Para el escenario "calendario real" la lognormal se parametriza por
   MÉTODO DE MOMENTOS (preserva la media y el CV muestrales). El ajuste MLE
   se reporta como referencia, pero con esta cola tan pesada sobreestima la
   media (~68 días) y no es utilizable en el modelo.
3. Para el modelo principal se usa un tiempo EFECTIVO total de atención de
   50 min por ticket (README, sección 12) con lognormal de CV = 1
   (s = sqrt(ln 2)), ya que la variabilidad del tiempo calendario (CV ~ 3)
   refleja pausas administrativas y no el trabajo real del analista.
4. La media entre llegadas incluye los deltas de 0 min (timestamps con
   resolución de minuto): así se obtiene la tasa real de 20.43 min que
   reporta el README.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parent.parent
CSV = BASE / "Datos" / "incident_event_log.csv"
GRAFICOS = BASE / "resultados" / "graficos"

MEDIA_SERVICIO_EFECTIVA = 50.0        # min por ticket, según README sección 12
S_EFECTIVO = float(np.sqrt(np.log(2)))  # forma lognormal con CV = 1


def cargar_incidentes() -> pd.DataFrame:
    """Consolida el event log a un registro por incidente único."""
    print(f"Leyendo {CSV.name} ...")
    df = pd.read_csv(
        CSV,
        na_values="?",
        usecols=[
            "number", "incident_state", "opened_at", "resolved_at",
            "priority", "reassignment_count", "made_sla",
        ],
        low_memory=False,
    )
    for col in ("opened_at", "resolved_at"):
        df[col] = pd.to_datetime(df[col], format="%d/%m/%Y %H:%M", errors="coerce")

    incidentes = df.groupby("number").agg(
        opened_at=("opened_at", "min"),
        resolved_at=("resolved_at", "max"),
        priority=("priority", "first"),
        reassignment_count=("reassignment_count", "max"),
        made_sla=("made_sla", "first"),
    )
    print(f"Eventos: {len(df):,}  ->  Incidentes unicos: {len(incidentes):,}")
    return incidentes


def descriptivos(serie: pd.Series) -> dict:
    """Estadística descriptiva mínima exigida por el trabajo (Actividad 6)."""
    d = {
        "media": float(serie.mean()),
        "mediana": float(serie.median()),
        "minimo": float(serie.min()),
        "maximo": float(serie.max()),
        "desv": float(serie.std()),
        "p25": float(serie.quantile(0.25)),
        "p75": float(serie.quantile(0.75)),
        "p90": float(serie.quantile(0.90)),
        "p95": float(serie.quantile(0.95)),
    }
    print("    " + " | ".join(f"{k}={v:.2f}" for k, v in d.items()))
    return d


def analizar(incidentes: pd.DataFrame) -> dict:
    # --- Tiempos entre llegadas (min) ---
    llegadas = incidentes["opened_at"].dropna().sort_values()
    inter = llegadas.diff().dt.total_seconds().div(60).dropna()
    inter = inter[inter >= 0]  # se conservan los 0 (resolución de 1 min)
    loc_e, scale_expon = stats.expon.fit(inter, floc=0)
    ks_exp = stats.kstest(inter, "expon", args=(0, scale_expon))
    print(f"\nInter-llegadas (n={len(inter):,}): media={inter.mean():.2f} min, "
          f"desv={inter.std():.2f} min | expon(scale={scale_expon:.2f}), "
          f"K-S D={ks_exp.statistic:.4f}")
    desc_inter = descriptivos(inter)

    # --- Tiempos de servicio calendario (min) ---
    servicio = (
        (incidentes["resolved_at"] - incidentes["opened_at"])
        .dt.total_seconds().div(60).dropna()
    )
    servicio = servicio[servicio > 0]
    media_cal = float(servicio.mean())
    desv_cal = float(servicio.std())

    # Ajuste MLE (referencia y curva del histograma)
    s_mle, _loc, scale_mle = stats.lognorm.fit(servicio, floc=0)
    ks_ln = stats.kstest(servicio, "lognorm", args=(s_mle, 0, scale_mle))

    # Método de momentos: preserva media y CV muestrales (escenario calendario)
    cv2 = (desv_cal / media_cal) ** 2
    s_mm = float(np.sqrt(np.log(1 + cv2)))
    scale_mm = float(media_cal / np.sqrt(1 + cv2))

    print(f"Servicio calendario (n={len(servicio):,}): media={media_cal:.2f} min "
          f"(~{media_cal / 1440:.1f} dias), desv={desv_cal:.2f} min, CV={np.sqrt(cv2):.2f}")
    print(f"  lognorm MLE: s={s_mle:.4f}, scale={scale_mle:.2f}, "
          f"K-S D={ks_ln.statistic:.4f}")
    print(f"  lognorm momentos: s={s_mm:.4f}, scale={scale_mm:.2f}")
    desc_serv = descriptivos(servicio)
    # Con n tan grande la prueba K-S rechaza cualquier ajuste (p~0); se reporta D
    # como medida de bondad y el ajuste se valida gráficamente (histogramas).

    # --- Prioridades ---
    prio = (
        incidentes["priority"].dropna().value_counts(normalize=True).sort_index()
    )
    print("Prioridades:")
    for nombre, p in prio.items():
        print(f"  {nombre}: {p * 100:.2f}%")

    # --- Bernoulli: resolución en primer contacto (sin reasignaciones) ---
    p_primer_contacto = float((incidentes["reassignment_count"] == 0).mean())
    pct_sla = float(incidentes["made_sla"].mean())
    print(f"P(resolucion en 1er contacto) = {p_primer_contacto:.4f}")
    print(f"% made_sla empirico = {pct_sla * 100:.2f}%")

    return {
        "n_incidentes": int(len(incidentes)),
        "llegadas": {
            "distribucion": "expon",
            "media_min": float(inter.mean()),
            "desv_min": float(inter.std()),
            "scale": float(scale_expon),
            "ks_D": float(ks_exp.statistic),
            "descriptivos": desc_inter,
        },
        "servicio": {
            "distribucion": "lognorm",
            "media_calendario_min": media_cal,
            "desv_calendario_min": desv_cal,
            "s_calendario": s_mm,          # método de momentos (usable en el modelo)
            "scale_calendario": scale_mm,
            "s_mle": float(s_mle),         # referencia
            "scale_mle": float(scale_mle),
            "ks_D_mle": float(ks_ln.statistic),
            "media_efectiva_min": MEDIA_SERVICIO_EFECTIVA,
            "s_efectivo": S_EFECTIVO,      # CV = 1 para el tiempo efectivo
            "descriptivos": desc_serv,
        },
        "prioridades": {str(k): float(v) for k, v in prio.items()},
        "p_primer_contacto": p_primer_contacto,
        "pct_made_sla": pct_sla,
        "_inter": inter,
        "_servicio": servicio,
    }


def exportar(params: dict) -> None:
    inter: pd.Series = params.pop("_inter")
    servicio: pd.Series = params.pop("_servicio")

    with open(BASE / "Datos" / "parametros.json", "w", encoding="utf-8") as f:
        json.dump(params, f, indent=2, ensure_ascii=False)

    np.savetxt(
        BASE / "Datos" / "llegadas.txt", inter.to_numpy(), fmt="%.2f",
        header="Tiempos entre llegadas de incidentes (minutos), extraídos de "
               "incident_event_log.csv por analisis_datos.py",
    )
    np.savetxt(
        BASE / "Datos" / "salidas.txt", servicio.to_numpy(), fmt="%.2f",
        header="Tiempos de servicio calendario resolved_at-opened_at (minutos), "
               "extraídos de incident_event_log.csv por analisis_datos.py",
    )

    GRAFICOS.mkdir(parents=True, exist_ok=True)

    # Histograma de inter-llegadas + densidad exponencial ajustada
    fig, ax = plt.subplots(figsize=(8, 5))
    recorte = inter[inter <= inter.quantile(0.99)]
    ax.hist(recorte, bins=60, density=True, alpha=0.65, edgecolor="black",
            label="Datos")
    x = np.linspace(0.1, recorte.max(), 400)
    ax.plot(x, stats.expon.pdf(x, 0, params["llegadas"]["scale"]),
            lw=2, label=f"Exponencial (media={params['llegadas']['scale']:.1f} min)")
    ax.set_xlabel("Tiempo entre llegadas (min)")
    ax.set_ylabel("Densidad")
    ax.set_title("Tiempos entre llegadas de incidentes (percentil 99)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICOS / "hist_llegadas.png", dpi=150)
    plt.close(fig)

    # Histograma de servicio (escala log) + lognormales ajustadas
    fig, ax = plt.subplots(figsize=(8, 5))
    log_serv = np.log10(servicio)
    ax.hist(log_serv, bins=60, density=True, alpha=0.65, edgecolor="black",
            label="Datos (log10 min)")
    x = np.linspace(log_serv.min(), log_serv.max(), 400)
    # Densidad de log10(X) cuando X ~ lognorm(s, scale)
    for etiqueta, s, scale in (
        ("Lognormal MLE", params["servicio"]["s_mle"], params["servicio"]["scale_mle"]),
        ("Lognormal momentos", params["servicio"]["s_calendario"],
         params["servicio"]["scale_calendario"]),
    ):
        pdf = stats.norm.pdf(x, loc=np.log10(scale), scale=s / np.log(10))
        ax.plot(x, pdf, lw=2, label=f"{etiqueta} (s={s:.2f})")
    ax.set_xlabel("log10( tiempo de servicio calendario en min )")
    ax.set_ylabel("Densidad")
    ax.set_title("Tiempos de servicio calendario y ajustes Lognormal")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICOS / "hist_servicio.png", dpi=150)
    plt.close(fig)

    # Boxplots (Actividad 6 del trabajo final)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))
    ax1.boxplot(inter[inter <= inter.quantile(0.99)],
                patch_artist=True, boxprops={"facecolor": "#4878cf"})
    ax1.set_ylabel("Minutos")
    ax1.set_title("Tiempo entre llegadas (p99)")
    ax1.grid(True, alpha=0.3)
    ax2.boxplot(servicio, patch_artist=True,
                boxprops={"facecolor": "#6acc65"})
    ax2.set_yscale("log")
    ax2.set_ylabel("Minutos (escala log)")
    ax2.set_title("Tiempo de servicio calendario")
    ax2.grid(True, alpha=0.3)
    fig.suptitle("Boxplots de las variables de entrada")
    fig.tight_layout()
    fig.savefig(GRAFICOS / "boxplots_datos.png", dpi=150)
    plt.close(fig)

    print("\nArchivos generados:")
    for p in ("Datos/parametros.json", "Datos/llegadas.txt", "Datos/salidas.txt",
              "resultados/graficos/hist_llegadas.png",
              "resultados/graficos/hist_servicio.png",
              "resultados/graficos/boxplots_datos.png"):
        print(f"  {p}")


if __name__ == "__main__":
    exportar(analizar(cargar_incidentes()))
