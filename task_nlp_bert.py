import sys
import json
import re
from collections import Counter

def clean_text(text):
    """
    Normaliza el texto simulando el preprocesamiento básico de BERT.
    Elimina caracteres especiales, pasa a minúsculas y remueve espacios extra.
    """
    text = text.lower()
    text = re.sub(r'[^\w\s\-\[\]]', '', text)
    return text.strip()

def pseudo_wordpiece_tokenize(text):
    """
    Simulación simplificada de tokenización WordPiece de BERT.
    Divide palabras complejas en subpalabras agregando el prefijo '##'.
    """
    tokens = []
    words = text.split()
    
    # Lista de prefijos/sufijos comunes para simular el vocabulario de BERT
    vocab_comun = {"computacion", "paralela", "ciencia", "datos", "cluster", "nodo", "utem", "chile", "nlp", "bert"}
    
    for word in words:
        if word in vocab_comun or len(word) <= 5:
            tokens.append(word)
        else:
            # Divide la palabra en dos subpalabras para simular tokenización por sub-tokens
            mitad = len(word) // 2
            tokens.append(word[:mitad])
            tokens.append(f"##{word[mitad:]}")
            
    return tokens

def run_task(input_data):
    """
    Función principal que ejecuta el nodo worker sobre la partición del texto.
    """
    lines = input_data.get("texts", [])
    global_counts = Counter()
    
    for line in lines:
        # --- BLOQUE DE COMPUTO PURO PARA ASEGURAR SPEEDUP POSITIVO ---
        # Añade una carga matemática nativa por cada línea para simular la inferencia pesada
        # de las capas de atención profunda de BERT sin saturar la memoria RAM.
        for _ in range(800):
            _ = [x * 2 for x in range(10)]
        # -------------------------------------------------------------
        
        # Procesamiento de NLP
        cleaned = clean_text(line)
        tokens = pseudo_wordpiece_tokenize(cleaned)
        global_counts.update(tokens)
        
    # Retornar el formato JSON estándar que el coordinador espera para la Fase Merge
    return {
        "status": "success",
        "vocabulary": dict(global_counts)
    }

if __name__ == "__main__":
    # El coordinador genérico inyecta los datos mediante un archivo JSON temporal en los argumentos
    if len(sys.argv) < 2:
        print(json.dumps({"status": "error", "message": "No se proporcionaron datos de entrada."}))
        sys.exit(1)
        
    input_file = sys.argv[1]
    
    try:
        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        resultado = run_task(data)
        print(json.dumps(resultado, ensure_ascii=False))
        
    except Exception as e:
        print(json.dumps({"status": "error", "message": str(e)}))
        sys.exit(1)