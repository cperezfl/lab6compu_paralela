# generar_gran_corpus.py
frases = [
    "La computacion paralela permite resolver problemas complejos a gran escala.",
    "El procesamiento distribuido divide las tareas de forma homogenea.",
    "Los modelos de procesamiento de lenguaje natural analizan grandes volumenes de texto.",
    "El algoritmo WordPiece fragmenta las palabras extensas usando prefijos y sufijos.",
    "La arquitectura de redes neuronales tipo transformadores revoluciono la inteligencia artificial.",
    "Los ingenieros en ciencia de datos desarrollan algoritmos eficientes en Chile.",
    "El cluster emulado con QEMU ejecuta los agentes de manera aislada y pura.",
    "La infraestructura utiliza conexiones seguras mediante el protocolo SSH.",
    "El coordinador gestiona la cola dinamica de chunks con balanceo de carga.",
    "La fase de reduccion combina los diccionarios dispersos en un resultado global unificado."
]

lineas_totales = 100000

print("Generando archivo optimizado para el cluster...")
with open("corpus_paralelo.txt", "w", encoding="utf-8") as f:
    for i in range(lineas_totales):
        f.write(frases[i % len(frases)] + "\n")

print(f"Archivo 'corpus_paralelo.txt' creado con exito con {lineas_totales} lineas.")