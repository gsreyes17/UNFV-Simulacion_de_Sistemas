# Trabajo Final del Curso de Simulación de Sistemas 
### Equipo N.º 2: 
- Padilla Morales, David 
- Reyes Suárez, Guillermo Raúl 
- Rivera Tuesta, Alvaro Daniel 
- Salcedo Morales, Francisco José 
- Zárate Zavaleta, Marco Alexandre 
### Asesor 
- Mg. Maurice Frayssinet Delgado 
 
### Repositorio 
- https://github.com/gsreyes17/UNFV-Simulacion_de_Sistemas 

**Título del Proyecto:** Diseño, implementación y análisis de un modelo de simulación para la mejora del proceso de Gestión de Incidentes de TI.

**Dataset Utilizado:** `incident_event_log.csv` (Incident Management Process Enriched Event Log)

**URL Dataset:** https://www.kaggle.com/datasets/winmedals/incident-event-log-dataset

---
 
# Cómo ejecutar el proyecto
#### 1. Crear el entorno e instalar dependencias
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
#### 2. Análisis del dataset (genera Datos/parametros.json, llegadas.txt, salidas.txt)
venv\Scripts\python.exe modelo\analisis_datos.py
#### 3. Simulaciones AS-IS (What-If) y TO-BE
venv\Scripts\python.exe modelo\simulacion_as_is.py
venv\Scripts\python.exe modelo\simulacion_to_be.py
#### 4. Diagramas BPMN en PNG
venv\Scripts\python.exe modelo\generar_diagramas.py
#### 5. Notebook de resultados (análisis + M/M/c + comparación final)
venv\Scripts\jupyter.exe nbconvert --to notebook --execute --inplace modelo\notebook_resultados.ipynb
#### 6. Entregables Word y PowerPoint
venv\Scripts\python.exe modelo\generar_entregables.py