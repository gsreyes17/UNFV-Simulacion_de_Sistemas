"""Genera los diagramas de flujo BPMN-estilo como imágenes PNG.

El PDF del trabajo final (sección 9.2) espera diagramas/bpmn_as_is.png y
diagramas/bpmn_to_be.png en el repositorio. Este script los dibuja con
matplotlib (cajas = tareas, rombos = compuertas XOR, círculos = eventos de
inicio/fin), siguiendo la descripción de diagramas/bpmn_*.txt. Si el docente
prefiere BPMN formal, exportar desde Bizagi/Camunda usando esos .txt de guía.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon

BASE = Path(__file__).resolve().parent.parent
SALIDA = BASE / "diagramas"

AZUL = "#dce9f7"
VERDE = "#e2f4dd"
AMARILLO = "#fdf3d0"
BORDE = "#333333"


def caja(ax, x, y, texto, color=AZUL, w=2.6, h=1.0):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.08",
                                facecolor=color, edgecolor=BORDE, lw=1.2))
    ax.text(x, y, texto, ha="center", va="center", fontsize=8.5)


def rombo(ax, x, y, texto, w=2.4, h=1.5):
    ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2),
                          (x - w / 2, y)],
                         facecolor=AMARILLO, edgecolor=BORDE, lw=1.2))
    ax.text(x, y, texto, ha="center", va="center", fontsize=8)


def evento(ax, x, y, texto, fin=False):
    ax.add_patch(Circle((x, y), 0.42, facecolor=VERDE if not fin else "#f6d6d5",
                        edgecolor=BORDE, lw=2.6 if fin else 1.2))
    ax.text(x, y - 0.85, texto, ha="center", va="center", fontsize=8)


def flecha(ax, p1, p2, etiqueta=None, curva=0.0, xytext=None):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=14,
                                 lw=1.2, color=BORDE,
                                 connectionstyle=f"arc3,rad={curva}"))
    if etiqueta:
        xm, ym = xytext if xytext else ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.25)
        ax.text(xm, ym, etiqueta, ha="center", va="center", fontsize=7.5,
                style="italic", color="#555555")


def lienzo(titulo, alto=6.2):
    fig, ax = plt.subplots(figsize=(13, alto))
    ax.set_xlim(0, 26)
    ax.set_ylim(0, alto * 2)
    ax.axis("off")
    ax.set_title(titulo, fontsize=12, fontweight="bold")
    return fig, ax


def bpmn_as_is():
    fig, ax = lienzo("BPMN AS-IS — Gestión de Incidentes de TI (3 analistas)")
    y = 8.0
    evento(ax, 1.5, y, "Inicio:\nreporte del usuario")
    caja(ax, 5.0, y, "Registrar y\nclasificar por\nprioridad")
    rombo(ax, 8.8, y, "¿Analista\ndisponible?")
    caja(ax, 12.6, y + 2.6, "Esperar en cola\npor prioridad", color="#f3e5f5")
    caja(ax, 16.2, y, "Diagnosticar y\nresolver\n(Lognormal, 50 min)")
    rombo(ax, 20.0, y, "¿Resuelto?\nBernoulli\np=0.544")
    caja(ax, 23.6, y, "Cerrar\nticket", color=VERDE, w=1.9)
    evento(ax, 23.6, y - 3.2, "Fin: ticket cerrado", fin=True)

    flecha(ax, (1.95, y), (3.6, y), "Expon(20.43')")
    flecha(ax, (6.4, y), (7.55, y))
    flecha(ax, (8.8, y + 0.78), (11.3, y + 2.5), "No", xytext=(9.6, y + 1.9))
    flecha(ax, (13.9, y + 2.5), (15.2, y + 0.6))
    flecha(ax, (10.05, y), (14.8, y), "Sí")
    flecha(ax, (17.6, y), (18.75, y))
    flecha(ax, (20.0, y + 0.78), (13.0, y + 3.15), "No: reasignar (máx. 3)",
           curva=-0.25, xytext=(16.6, y + 3.7))
    flecha(ax, (21.25, y), (22.6, y), "Sí")
    flecha(ax, (23.6, y - 0.55), (23.6, y - 2.7))

    ax.set_ylim(3.3, 12.6)
    fig.set_size_inches(13, 4.9)
    fig.tight_layout()
    fig.savefig(SALIDA / "bpmn_as_is.png", dpi=170)
    plt.close(fig)


def bpmn_to_be():
    fig, ax = lienzo("BPMN TO-BE — Bot de triage Nivel 0 (15%) + 4 analistas", 6.8)
    y = 8.6
    evento(ax, 1.3, y, "Inicio:\nreporte del usuario")
    caja(ax, 4.3, y, "Triage\nautomatizado\nBot Nivel 0", color="#e0f2f1", w=2.3)
    rombo(ax, 7.5, y, "¿Incidente\nmenor?\np=0.15")
    caja(ax, 7.5, y - 3.4, "Resolución\nautomática (1-3')", color="#e0f2f1", w=2.4)
    caja(ax, 10.8, y, "Registrar y\nclasificar por\nprioridad", w=2.4)
    rombo(ax, 13.9, y, "¿Analista\ndisponible?\n(4 analistas)")
    caja(ax, 16.6, y + 2.6, "Esperar en cola\npor prioridad", color="#f3e5f5", w=2.4)
    caja(ax, 19.2, y, "Diagnosticar y\nresolver\n(Lognormal, 50')", w=2.4)
    rombo(ax, 22.2, y, "¿Resuelto?\np=0.544", w=2.0, h=1.4)
    caja(ax, 24.6, y, "Cerrar\nticket", color=VERDE, w=1.6)
    evento(ax, 24.6, y - 3.4, "Fin", fin=True)

    flecha(ax, (1.72, y), (3.15, y), "Expon(20.43')")
    flecha(ax, (5.45, y), (6.3, y))
    flecha(ax, (7.5, y - 0.75), (7.5, y - 2.9), "Sí (15%)")
    flecha(ax, (8.7, y - 3.4), (23.6, y - 3.55), curva=0.12)
    flecha(ax, (8.7, y), (9.6, y), "No (85%)")
    flecha(ax, (12.0, y), (12.7, y))
    flecha(ax, (13.9, y + 0.75), (15.4, y + 2.4), "No", xytext=(14.2, y + 1.8))
    flecha(ax, (17.8, y + 2.4), (18.5, y + 0.6))
    flecha(ax, (15.1, y), (18.0, y), "Sí")
    flecha(ax, (20.4, y), (21.2, y))
    flecha(ax, (22.2, y + 0.72), (16.9, y + 3.15), "No: reasignar (máx. 3)",
           curva=-0.25, xytext=(19.8, y + 3.6))
    flecha(ax, (23.2, y), (23.8, y), "Sí")
    flecha(ax, (24.6, y - 0.55), (24.6, y - 2.95))

    ax.set_ylim(3.4, 13.2)
    fig.set_size_inches(13, 5.2)
    fig.tight_layout()
    fig.savefig(SALIDA / "bpmn_to_be.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    bpmn_as_is()
    bpmn_to_be()
    print(f"Guardado: {SALIDA / 'bpmn_as_is.png'}")
    print(f"Guardado: {SALIDA / 'bpmn_to_be.png'}")
