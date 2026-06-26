import argparse
import json
import importlib.util
import os
import sys

def main():
    parser = argparse.ArgumentParser()
    # Ahora recibe la ruta del archivo transferido por SFTP
    parser.add_argument("--chunk_path", required=True)
    args = parser.parse_args()

    if not os.path.exists(args.chunk_path):
        print(json.dumps({"ok": False, "error": f"No se encontro el archivo de chunk: {args.chunk_path}"}))
        sys.exit(1)

    # 1. Leer el protocolo JSON desde el archivo local del worker
    try:
        with open(args.chunk_path, "r", encoding="utf-8") as f:
            request = json.load(f)
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"Error al leer chunk JSON: {str(e)}"}))
        sys.exit(1)

    chunk = request.get("chunk")
    task_name = request.get("task_name")
    chunk_id = request.get("chunk_id")

    # 2. Cargar dinamicamente la tarea
    task_path = f"/root/orchestrator/{task_name}.py"
    try:
        spec = importlib.util.spec_from_file_location("task", task_path)
        task = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(task)
        
        # 3. Ejecutar el contrato puro
        result = task.run(chunk)
        response = {"ok": True, "chunk_id": chunk_id, "result": result}
    except Exception as exc:
        response = {"ok": False, "chunk_id": chunk_id, "error": str(exc)}

    # Limpieza: Borrar el archivo temporal dentro de QEMU para no llenar el disco
    try:
        os.remove(args.chunk_path)
    except:
        pass

    # Enviar respuesta al coordinador
    print(json.dumps(response))

if __name__ == "__main__":
    main()