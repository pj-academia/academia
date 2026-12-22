# Evaluación de IA, memoria y personalización

## Pregunta principal

¿La recuperación de memoria educativa produce una respuesta más adaptada que un tutor sin memoria, sin provocar filtraciones ni inventar antecedentes?

## Línea base

La misma consulta se ejecuta en dos condiciones:

1. **Sin memoria:** perfil mínimo y consulta actual.
2. **Con memoria:** mismo perfil, consulta y memorias relevantes recuperadas.

Se conserva versión del prompt, modelo, latencia y uso de tokens para cada ejecución. El informe guarda también `top_k`, umbral, modelo, dimensión de embeddings y huella del conjunto de casos.

## Métricas propuestas

| Métrica | Método | Objetivo inicial |
| --- | --- | --- |
| Recuperación relevante | Memoria esperada entre los tres primeros resultados | 80 % o más en el conjunto etiquetado |
| Personalización correcta | Revisión humana con rúbrica | Mejor resultado con memoria que sin memoria |
| Aislamiento | Pruebas de acceso cruzado | 100 % bloqueadas |
| Borrado | Memoria eliminada no reaparece en recuperación | 100 % de los casos |
| Operación | Latencia, errores, tokens y coste por solicitud | Medición; sin resultados inventados |

Los objetivos son criterios de preparación, no resultados obtenidos.

## Registro reproducible de cada ejecución

`ai/evaluation/tutor_record.py` genera el contrato `tutor-turn-eval-v1`. Registra condición, caso, modelo, versión del prompt, IDs de las memorias recuperadas, latencia, tokens, negativa de seguridad, identificador de respuesta y una huella SHA-256 del resultado.

Por defecto no guarda `user_id`, consulta, contenido de memorias ni texto de respuesta. El texto solo puede incluirse de forma explícita para el conjunto sintético revisado por el equipo. La condición `without_memory` rechaza cualquier ejecución que contenga memorias, evitando mezclar accidentalmente la línea base con el tratamiento.

## Casos de prueba

El conjunto `datasets/memory-evaluation-v1.json` contiene casos positivos, una preferencia corregida, memorias irrelevantes, borrado y aislamiento. `run_tutor_comparison.py` ejecuta cada caso con y sin memoria usando OpenAI y Chroma en memoria. Un caso añade tres memorias distractoras para comprobar si la relevante aparece entre los tres primeros resultados. Calcula métricas de recuperación y guarda los turnos emparejados para revisión humana; no asigna automáticamente una puntuación semántica al tutor.

Este ejecutor mide la recuperación y la adaptación de la respuesta del tutor. No mide si el extractor crea, actualiza o descarta memorias correctamente; esa evaluación está separada en `ai/memory/extraction_evaluation.py`.

## Ejecutar la comparación

Desde la raíz del repositorio, instala las dependencias opcionales y configura en el `.env` local `OPENAI_API_KEY` y `OPENAI_CHAT_MODEL`. El script lee además `OPENAI_EMBEDDING_MODEL` y `OPENAI_EMBEDDING_DIMENSIONS`; si falta el modelo de embeddings, usa `text-embedding-3-small`.

```powershell
.\.venv\Scripts\python.exe -m pip install openai -r requirements-chroma.txt
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --dry-run
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --confirm-api-usage --include-output-text
```

La segunda orden valida el conjunto y muestra el plan sin llamar a servicios. La ejecución completa envía una petición de embeddings por lote y dos respuestas de chat por caso; consume créditos de OpenAI. `--include-output-text` guarda consultas, expectativas y respuestas; úsalo solo con datos sintéticos. Sin esa opción, el informe no conserva textos de consultas ni respuestas.

El informe JSON se guarda en `evaluation/runs/`, carpeta local ignorada por Git. Cada respuesta completada se guarda de inmediato; si falla un caso posterior, el informe queda con `status: interrupted` y conserva los avances. `latency_ms` mide solo la generación del modelo; `timing_ms` separa preparación y recuperación, generación y tiempo total.

El informe separa recuperación relevante, rechazo semántico de una memoria irrelevante, borrado, aislamiento y contexto vacío. Estos porcentajes describen únicamente los casos sintéticos seleccionados y no demuestran por sí mismos que la personalización sea mejor. Con `--include-output-text` se genera además un archivo `*-review.json` con respuestas A/B en orden oculto y campos vacíos para aplicar la [rúbrica humana](RUBRIC.md). La correspondencia A/B permanece en el informe principal.

Se pueden ejecutar casos concretos con `--case-id MEM-01 --case-id MEM-03`, ajustar el umbral con `--min-similarity` o elegir `--top-k`. El escenario de borrado introduce la memoria y luego la elimina; el de aislamiento la guarda bajo otro propietario sintético.

La comprobación local del ejecutor usa respuestas y vectores simulados con Chroma real en memoria, sin llamadas a OpenAI:

```powershell
.\.venv\Scripts\python.exe -m unittest evaluation.test_run_tutor_comparison -v
```
