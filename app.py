import streamlit as st
import json
import subprocess
import os
import pandas as pd

st.set_page_config(page_title="QEMU Cluster Dashboard", layout="wide")

st.title("Panel de Control: Cluster Distribuido QEMU")
st.subheader("Ingeniería Civil en Ciencia de Datos - UTEM")
st.markdown("---")

# Inicializar el historial de tiempos en la sesión si no existe
if "historial_tiempos" not in st.session_state:
    st.session_state.historial_tiempos = []

st.header("Pipeline de Preprocesamiento Lingüístico (BERT)")
st.write("Selecciona el método de entrada para cargar el corpus que deseas procesar en el clúster:")

# Selector para elegir el método de entrada
metodo_entrada = st.radio(
    "Método de entrada de datos:",
    ["Subir un archivo de texto (.txt)", "Escribir texto manualmente"],
    horizontal=True
)

lines = []

if metodo_entrada == "Subir un archivo de texto (.txt)":
    uploaded_file = st.file_uploader("Elige un archivo .txt con tu corpus (una frase por línea)", type=["txt"])
    if uploaded_file is not None:
        content = uploaded_file.read().decode("utf-8")
        lines = [line.strip() for line in content.split("\n") if line.strip()]
        st.success(f"Archivo cargado con éxito: {len(lines)} líneas detectadas.")
else:
    default_text = (
        "Computacion Paralela en UTEM\n"
        "Modelos de NLP distribuidos\n"
        "Ciencia de Datos e Inteligencia Artificial en Chile"
    )
    user_text = st.text_area("Corpus de entrada (una frase por línea):", value=default_text, height=150)
    lines = [line.strip() for line in user_text.split("\n") if line.strip()]

st.markdown("---")

st.markdown("### Configuración del Clúster QEMU")
st.write("Selecciona con cuáles nodos encendidos deseas trabajar:")

# Configuración base hardcodeada para evitar fallos de lectura de archivos al arrancar
todos_los_workers = [
    {"name": "nodo1", "ip": "127.0.0.1", "port": 2221, "user": "root", "password": "cluster"},
    {"name": "nodo2", "ip": "127.0.0.1", "port": 2222, "user": "root", "password": "cluster"}
]

# Mostrar casillas de verificación en columnas independientes
cols_nodos = st.columns(len(todos_los_workers))
workers_seleccionados = []

for idx, wk in enumerate(todos_los_workers):
    with cols_nodos[idx]:
        activo = st.checkbox(f"{wk['name'].upper()} (Puerto {wk['port']})", value=True)
        if activo:
            workers_seleccionados.append(wk)

st.markdown("---")

if st.button("Ejecutar NLP en el Clúster", type="primary"):
    if not lines:
        st.error("Por favor, asegúrate de haber ingresado texto o sube un archivo válido.")
    elif not workers_seleccionados:
        st.error("Debes seleccionar al menos 1 nodo activo para iniciar el cómputo.")
    else:
        # Guardar la selección de trabajadores seleccionados en un archivo temporal
        with open("workers_activos_temp.json", "w", encoding="utf-8") as f:
            json.dump(workers_seleccionados, f, indent=4)

        # Guardar el payload local temporal con las líneas extraídas
        payload = {"texts": lines}
        with open("payload_nlp.json", "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4)
            
        st.info("Enviando carga al coordinador y despertando workers SSH...")
        
        cmd = ["python", "coordinator_generic.py", "--task", "task_nlp_bert.py", "--payload", "payload_nlp.json", "--workers", "workers_activos_temp.json"]
        
        with st.spinner("Procesando particiones en los nodos emulados..."):
            result_proc = subprocess.run(cmd, capture_output=True, text=True)
            
        if os.path.exists("resultado_task_nlp_bert.json"):
            with open("resultado_task_nlp_bert.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            
            st.success(f"Trabajo completado con éxito. ID de Ejecución: {data.get('job_id', 'N/A')}")
            
            st.session_state.historial_tiempos.append({
                "Nodos Activos": len(data.get("workers", [])),
                "Tiempo (segundos)": data.get("elapsed", 0),
                "ID Corrida": data.get("job_id", "N/A")
            })
            
            col1, col2, col3 = st.columns(3)
            tiempo_actual = data.get('elapsed', 0)
            col1.metric("Tiempo de Red y Cómputo", f"{tiempo_actual} segundos")
            col2.metric("Chunks en Cola", data.get("chunks", 0))
            col3.metric("Nodos Virtuales Activos", len(data.get("workers", [])))
            
            st.markdown("#### Métricas de Rendimiento del Sistema Distribuido")
            
            corridas_1_nodo = [c for c in st.session_state.historial_tiempos if c["Nodos Activos"] == 1]
            nodos_activos = len(data.get("workers", []))
            
            c_met1, c_met2, c_met3 = st.columns(3)
            
            if nodos_activos > 1 and corridas_1_nodo:
                t1 = corridas_1_nodo[-1]["Tiempo (segundos)"]
                tp = tiempo_actual
                p = nodos_activos
                
                speedup = round(t1 / tp, 2) if tp > 0 else 1
                eficiencia = round((speedup / p) * 100, 1)
                overhead = round(tp - (t1 / p), 2)
                
                c_met1.metric("Speedup Real (S)", f"{speedup}x")
                c_met2.metric("Eficiencia del Clúster (E)", f"{eficiencia}%")
                c_met3.metric("Overhead de Red Estimado", f"{overhead} seg")
            else:
                c_met1.metric("Speedup Real (S)", "N/A", delta="Corre con 1 nodo primero")
                c_met2.metric("Eficiencia del Clúster (E)", "100%")
                c_met3.metric("Overhead de Red Estimado", "0.0 seg")
            
            st.markdown("---")
            st.markdown("### Análisis de Escalabilidad y Rendimiento")
            
            df_tiempos = pd.DataFrame(st.session_state.historial_tiempos)
            c_graf1, c_graf2 = st.columns([2, 1])
            with c_graf1:
                st.write("Evolución del tiempo según la cantidad de nodos:")
                if not df_tiempos.empty:
                    st.line_chart(data=df_tiempos, x="Nodos Activos", y="Tiempo (segundos)")
            with c_graf2:
                st.write("Histórico de ejecuciones:")
                st.dataframe(df_tiempos, use_container_width=True)
            
            st.markdown("---")
            st.markdown("### TRAZABILIDAD NODO POR NODO (Fase Run Interna)")
            
            for item in data.get("detalles_chunks", []):
                nodo_name = item.get("worker_name", "Desconocido").upper()
                chunk_id = item.get("chunk_id")
                
                with st.expander(f"Auditar {nodo_name} - Chunk ID: {chunk_id}"):
                    c1, c2 = st.columns(2)
                    with c1:
                        st.markdown("**Texto asignado:**")
                        st.code(item.get("raw_input", []))
                    with c2:
                        st.markdown("**Vocabulario parcial (WordPiece):**")
                        if item.get("ok"):
                            st.json(item.get("result", {}).get("vocabulary", {}))
                        else:
                            st.error(f"Error: {item.get('error')}")

            st.markdown("---")
            
            vocab = data.get("result", {}).get("global_vocabulary", {})
            if vocab:
                df = pd.DataFrame(list(vocab.items()), columns=["Token / Subpalabra", "Frecuencia"])
                st.markdown("### Gráfico de Frecuencias del Vocabulario Global (Merge)")
                st.bar_chart(data=df, x="Token / Subpalabra", y="Frecuencia")
                st.dataframe(df, use_container_width=True)
        else:
            st.error("Error crítico: El coordinador no devolvió respuestas válidas.")
            st.code(result_proc.stderr)