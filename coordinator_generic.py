import sys
import os
import json
import argparse
import time
from threading import Thread
import paramiko

# Desactivar advertencias de criptografía en Paramiko para limpiar la consola
import warnings
warnings.filterwarnings("ignore", category=UserWarning)

def segmentar_datos(payload, num_workers):
    """
    Divide las líneas del corpus de texto equitativamente 
    entre la cantidad de nodos workers activos.
    """
    texts = payload.get("texts", [])
    total_lines = len(texts)
    
    if num_workers == 0:
        return []
        
    chunk_size = total_lines // num_workers
    chunks = []
    
    for i in range(num_workers):
        start = i * chunk_size
        # El último nodo se queda con el residuo flotante para no perder líneas
        end = total_lines if i == num_workers - 1 else (i + 1) * chunk_size
        chunks.append(texts[start:end])
        
    return chunks

def procesar_en_nodo(worker, chunk_id, chunk_data, task_script, resultados_compartidos):
    """
    Hilo independiente para gestionar el ciclo de vida SSH en un único nodo esclavo.
    """
    nodo_name = worker["name"]
    host = worker["ip"]
    port = worker["port"]
    username = worker["user"]
    password = worker["password"]
    
    detalle = {
        "worker_name": nodo_name,
        "chunk_id": chunk_id,
        "raw_input": chunk_data[:5] + ["... (truncado)"] if len(chunk_data) > 5 else chunk_data,
        "ok": False,
        "result": None,
        "error": None
    }
    
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        # 1. Conexión SSH al nodo interno emulado
        ssh.connect(host, port=port, username=username, password=password, timeout=10)
        
        # 2. Conexión SFTP para el transporte seguro de archivos
        sftp = ssh.open_sftp()
        
        # Guardar localmente el fragmento asignado a este nodo para poder transmitirlo
        local_payload_path = f"temp_chunk_{nodo_name}_{chunk_id}.json"
        with open(local_payload_path, "w", encoding="utf-8") as f:
            json.dump({"texts": chunk_data}, f, ensure_ascii=False)
            
        # Definir rutas remotas dentro del Linux interno del nodo
        remote_task_path = f"/tmp/task_nlp_bert.py"
        remote_payload_path = f"/tmp/payload_{chunk_id}.json"
        
        # Subir los archivos por la red simulada
        sftp.put(task_script, remote_task_path)
        sftp.put(local_payload_path, remote_payload_path)
        
        # Limpiar el archivo temporal creado en Windows
        sftp.close()
        if os.path.exists(local_payload_path):
            os.remove(local_payload_path)
            
        # 3. Ejecutar de forma remota la tarea BERT sobre la partición asignada
        comando_ejecucion = f"python3 {remote_task_path} {remote_payload_path}"
        stdin, stdout, stderr = ssh.exec_command(comando_ejecucion)
        
        salida_std = stdout.read().decode("utf-8")
        salida_err = stderr.read().decode("utf-8")
        
        if salida_std.strip():
            # Intentar parsear la respuesta JSON del worker (Fase Run terminada)
            try:
                res_json = json.loads(salida_std)
                if res_json.get("status") == "success" or "vocabulary" in res_json:
                    detalle["ok"] = True
                    detalle["result"] = res_json
                else:
                    detalle["error"] = res_json.get("message", "Error desconocido devuelto por el script.")
            except json.JSONDecodeError:
                detalle["error"] = f"La salida del nodo no es un JSON válido: {salida_std}"
        else:
            detalle["error"] = f"Error en ejecución remota de Linux: {salida_err}"
            
    except Exception as e:
        detalle["error"] = f"Falla de comunicación SSH: {str(e)}"
    finally:
        ssh.close()
        resultados_compartidos.append(detalle)

def merge_vocabularies(detalles_chunks):
    """
    Fase de Reducción (Merge): Consolida las frecuencias de palabras calculadas
    por cada máquina virtual en un diccionario único unificado.
    """
    vocabulario_global = {}
    for item in detalles_chunks:
        if item["ok"] and item["result"] and "vocabulary" in item["result"]:
            vocab_parcial = item["result"]["vocabulary"]
            for token, frec in vocab_parcial.items():
                vocabulario_global[token] = vocabulario_global.get(token, 0) + frec
    return vocabulario_global

def main():
    parser = argparse.ArgumentParser(description="Coordinador Genérico del Clúster Distribuido")
    parser.add_argument("--task", required=True, help="Ruta del script de la tarea (.py)")
    parser.add_argument("--payload", required=True, help="Ruta del archivo con los datos de entrada (.json)")
    parser.add_argument("--workers", required=True, help="Ruta del archivo de configuración de nodos (.json)")
    args = parser.parse_args()
    
    start_time = time.time()
    
    # 1. Cargar configuraciones del experimento actual
    try:
        with open(args.payload, "r", encoding="utf-8") as f:
            payload = json.load(f)
        with open(args.workers, "r", encoding="utf-8") as f:
            workers_activos = json.load(f)
    except Exception as e:
        print(json.dumps({"status": "error", "message": f"Error cargando entradas: {str(e)}"}))
        sys.exit(1)
        
    num_workers = len(workers_activos)
    
    # 2. Fase Map: Segmentar el corpus según el clúster activo
    chunks = segmentar_datos(payload, num_workers)
    
    # 3. Lanzar ejecuciones paralelas mediante hilos nativos
    hilos = []
    resultados_compartidos = []
    
    for idx, worker in enumerate(workers_activos):
        t = Thread(
            target=procesar_en_nodo,
            args=(worker, idx, chunks[idx], args.task, resultados_compartidos)
        )
        hilos.append(t)
        t.start()
        
    # Esperar a que todas las conexiones SSH terminen su labor
    for t in hilos:
        t.join()
        
    # 4. Fase de Reducción: Mezclar los conteos
    vocab_final = merge_vocabularies(resultados_compartidos)
    
    elapsed_time = round(time.time() - start_time, 2)
    
    # 5. Estructurar la salida JSON unificada para el panel de Streamlit
    respuesta_coordinador = {
        "job_id": f"job-{int(time.time())}",
        "elapsed": elapsed_time,
        "chunks": len(chunks),
        "workers": [w["name"] for w in workers_activos],
        "detalles_chunks": resultados_compartidos,
        "result": {
            "global_vocabulary": vocab_final
        }
    }
    
    # Escribir la trazabilidad en disco para que app.py la lea de inmediato
    with open("resultado_task_nlp_bert.json", "w", encoding="utf-8") as f:
        json.dump(respuesta_coordinador, f, ensure_ascii=False, indent=4)
        
    # También se imprime en consola para debugging directo
    print(json.dumps({"status": "completed", "elapsed": elapsed_time}))

if __name__ == "__main__":
    main()