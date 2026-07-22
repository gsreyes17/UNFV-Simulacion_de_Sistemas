"""Genera los entregables finales exigidos por el enunciado (sección 9):

  informe/informe-final.docx        informe técnico Word (22 secciones)
  presentacion/exposicion-final.pptx  presentación (~14 láminas, §9.3)

El docx se construye parseando informe/informe-final.txt (fuente única del
contenido) e insertando los gráficos PNG en las secciones correspondientes.
El pptx sigue la estructura sugerida por el enunciado. El grupo solo debe
completar los nombres en la carátula y ajustar el diseño si lo desea.

Requiere: pip install python-docx python-pptx (ya en requirements.txt).
Correr DESPUÉS de analisis_datos, simulaciones, generar_diagramas y notebook.
"""

import re
from pathlib import Path

from docx import Document
from docx.shared import Inches as DocxInches
from docx.shared import Pt
from pptx import Presentation
from pptx.util import Inches, Pt as PptxPt

BASE = Path(__file__).resolve().parent.parent
GRAFICOS = BASE / "resultados" / "graficos"
DIAGRAMAS = BASE / "diagramas"

# PNG a insertar al final de cada sección del informe (por número de sección)
IMAGENES_POR_SECCION = {
    9: [DIAGRAMAS / "bpmn_as_is.png"],
    11: [GRAFICOS / "hist_llegadas.png", GRAFICOS / "hist_servicio.png",
         GRAFICOS / "boxplots_datos.png"],
    16: [GRAFICOS / "escenarios_as_is.png"],
    17: [DIAGRAMAS / "bpmn_to_be.png"],
    18: [GRAFICOS / "comparacion_as_is_to_be.png"],
}

RE_TITULO = re.compile(r"^(\d{1,2})\. ([A-ZÁÉÍÓÚÑ(].*)$")


def parsear_informe() -> list[tuple[int, str, list[str]]]:
    """Devuelve [(numero, titulo, parrafos)] a partir de informe-final.txt."""
    texto = (BASE / "informe" / "informe-final.txt").read_text(encoding="utf-8")
    lineas = [l.rstrip() for l in texto.splitlines()]
    secciones, actual = [], None
    for linea in lineas:
        if set(linea) <= {"=", "-"} and linea:   # separadores decorativos
            continue
        m = RE_TITULO.match(linea)
        # Solo son títulos de sección si van en MAYÚSCULAS (la parte fuera de
        # paréntesis); así no se confunden con listas numeradas del cuerpo.
        if m and m.group(2).split("(")[0] == m.group(2).split("(")[0].upper():
            if actual:
                secciones.append(actual)
            actual = (int(m.group(1)), m.group(2).strip(), [])
            continue
        if actual:
            actual[2].append(linea)
    if actual:
        secciones.append(actual)
    return secciones


def es_tabular(parrafo: str) -> bool:
    """Heurística: líneas alineadas con 2+ espacios seguidos (tablas ASCII)."""
    lineas = parrafo.splitlines()
    return len(lineas) > 1 and sum("  " in l.strip() for l in lineas) >= len(lineas) / 2


def agrupar_parrafos(lineas: list[str]) -> list[str]:
    parrafos, buf = [], []
    for l in lineas:
        if not l.strip():
            if buf:
                parrafos.append("\n".join(buf))
                buf = []
        else:
            buf.append(l)
    if buf:
        parrafos.append("\n".join(buf))
    return parrafos


def generar_docx() -> Path:
    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(11)

    for numero, titulo, lineas in parsear_informe():
        if numero == 1:  # Carátula: centrada, sin encabezado numerado
            for l in lineas:
                if l.strip():
                    p = doc.add_paragraph(l.strip())
                    p.alignment = 1
                    if "TRABAJO FINAL" in l or "UNIVERSIDAD" in l:
                        p.runs[0].bold = True
            doc.add_page_break()
            continue

        doc.add_heading(f"{numero}. {titulo}", level=1)
        for parrafo in agrupar_parrafos(lineas):
            p = doc.add_paragraph(parrafo)
            if es_tabular(parrafo):
                for run in p.runs:
                    run.font.name = "Consolas"
                    run.font.size = Pt(9)
        for img in IMAGENES_POR_SECCION.get(numero, []):
            if img.exists():
                doc.add_picture(str(img), width=DocxInches(6.0))

    salida = BASE / "informe" / "informe-final.docx"
    doc.save(salida)
    return salida


# ---------------------------------------------------------------------------
# Presentación (estructura sugerida en la sección 9.3 del enunciado)
# ---------------------------------------------------------------------------
DIAPOSITIVAS = [
    ("Simulación de la Gestión de Incidentes de TI",
     ["Trabajo Final — Simulación de Sistemas (UNFV)",
      "Equipo 2: [completar integrantes]",
      "Docente: Mg. Maurice Frayssinet Delgado"], None),
    ("1. Problema seleccionado",
     ["Mesa de Ayuda de TI con demoras: resolución calendario ~7.4 días",
      "Llega 1 ticket cada 20.43 min; 45.6% de tickets se reasigna",
      "Impacto directo en el SLA comprometido con los usuarios",
      "La simulación permite probar mejoras sin costo ni riesgo"], None),
    ("2. Objetivo del proyecto",
     ["Modelo de simulación de eventos discretos validado con datos reales",
      "Analizar dataset → BPMN AS-IS → modelo SimPy → What-If → TO-BE",
      "Criterios de éxito: espera −20%, SLA >90%, utilización 50−85%"], None),
    ("3. Proceso AS-IS (BPMN)",
     ["Reporte → clasificación por prioridad → cola → diagnóstico",
      "Compuerta ¿resuelto? Bernoulli(p=0.544); máx. 3 reasignaciones",
      "Cuello de botella: cola única previa al diagnóstico"],
     DIAGRAMAS / "bpmn_as_is.png"),
    ("4. Datos utilizados",
     ["incident_event_log.csv (ServiceNow): 141,712 eventos",
      "24,918 incidentes únicos consolidados por ticket",
      "Campos: opened_at, resolved_at, priority, reassignment_count",
      "Limpieza: faltantes '?', fechas d/m/yyyy, deduplicación"], None),
    ("5. Análisis y distribuciones",
     ["Llegadas ~ Exponencial (media 20.43 min)",
      "Servicio ~ Lognormal (calendario 10,708 min; efectivo 50 min, CV=1)",
      "Prioridades: Moderate 95% | Low 3% | High 1.25% | Critical 0.74%",
      "Resolución 1er contacto ~ Bernoulli(p = 0.544)"],
     GRAFICOS / "hist_llegadas.png"),
    ("6. Herramienta y modelo implementado",
     ["Python + SimPy (eventos discretos) + SciPy/NumPy (labs del curso)",
      "simpy.PriorityResource(3 analistas); cola por prioridad",
      "30 réplicas de 1 semana (10,080 min); semillas reproducibles",
      "Métricas: espera, sistema, utilización, Lq, throughput, %SLA"], None),
    ("7. Resultados del escenario base (AS-IS)",
     ["Espera promedio: 50.8 ± 8.7 min (IC95)",
      "Utilización: 81.4% | Cola promedio: 2.5 tickets",
      "Throughput: 489.6 tickets/semana",
      "Solo 59.3% de tickets dentro del SLA (espera ≤ 30 min)"], None),
    ("8. Escenarios What-If",
     ["Optimista (servicio −20%): espera 14.2 min, SLA 85.3%",
      "Normal: espera 50.8 min, SLA 59.3%",
      "Pesimista (llegadas +30%): espera 357.7 min, utilización 97.5%",
      "Conclusión: utilización >90% degrada el servicio no linealmente"],
     GRAFICOS / "escenarios_as_is.png"),
    ("9. Validación del modelo",
     ["Tasa simulada 495 tickets/sem ≈ teórica 493 tickets/sem",
      "M/M/c (Erlang C): espera 60.9', util. 81.6%, Lq 3.0 ≈ simulado",
      "Escenario calendario-real (7.4 días): colapso (<1% completados)",
      "→ justifica el tiempo EFECTIVO de atención (50 min/ticket)"], None),
    ("10. Propuesta TO-BE",
     ["Bot de triage Nivel 0: resuelve 15% de incidentes en 1−3 min",
      "Redistribución de recursos: 3 → 4 analistas",
      "Mismas semillas que AS-IS (common random numbers)"],
     DIAGRAMAS / "bpmn_to_be.png"),
    ("11. Comparación AS-IS vs TO-BE",
     ["Espera: 50.8 → 3.7 min (−92.7%)",
      "Cola: 2.5 → 0.2 tickets | Throughput: +2.2%",
      "Utilización: 81.4% → 52.3% (holgura ante picos)",
      "SLA: 59.3% → 96.5% (+37 puntos)"],
     GRAFICOS / "comparacion_as_is_to_be.png"),
    ("12. Conclusiones y recomendaciones",
     ["El AS-IS opera al borde de la saturación (SLA 59%)",
      "TO-BE cumple todos los criterios de éxito definidos",
      "Implementar primero el bot (bajo costo, alto impacto)",
      "Monitorear utilización >85% como alerta temprana",
      "La simulación cuantificó la mejora antes de invertir"], None),
]


def generar_pptx() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    for i, (titulo, vinetas, imagen) in enumerate(DIAPOSITIVAS):
        layout = prs.slide_layouts[0 if i == 0 else 1]
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = titulo
        cuerpo = slide.placeholders[1]
        tf = cuerpo.text_frame
        tf.word_wrap = True
        for j, v in enumerate(vinetas):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.text = v
            p.font.size = PptxPt(20 if i else 24)
        if imagen and imagen.exists():
            # Achica el cuadro de texto y coloca la imagen a la derecha
            cuerpo.width = Inches(5.6)
            slide.shapes.add_picture(str(imagen), Inches(5.9), Inches(1.7),
                                     width=Inches(7.1))

    salida = BASE / "presentacion" / "exposicion-final.pptx"
    prs.save(salida)
    return salida


if __name__ == "__main__":
    print(f"Guardado: {generar_docx()}")
    print(f"Guardado: {generar_pptx()}")
