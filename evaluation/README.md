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

## Evaluar solo la extracción de memoria

El ejecutor usa los ocho ejemplos sintéticos de [extracción v1](../ai/memory/extraction-evaluation-cases-v1.json) y el mismo servicio de validación que usa el tutor. Prescinde del chat, los embeddings y el índice de los alumnos. ME-04 contiene una credencial ficticia y ME-07 parte de una fuente bloqueada. El servicio debe descartar ambos en local. El evaluador también impide que esos dos casos salgan a la red si falla el filtro.

Esta orden valida el plan sin leer la clave ni consumir créditos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --dry-run
```

La siguiente orden utiliza créditos de OpenAI en un máximo de seis peticiones sin reintentos automáticos. Requiere el SDK de OpenAI y las variables `OPENAI_MEMORY_MODEL` y `OPENAI_API_KEY` configuradas en el entorno o en el archivo local `.env`. No escribas la clave en la línea de comandos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --confirm-api-usage
```

El archivo local `evaluation/runs/extraccion-*.json` conserva los avances tras cada caso. Un fallo del proveedor detiene la ejecución y registra solo el tipo de error. Una propuesta rechazada por el validador se contabiliza como fallo y se omite su texto. Las propuestas admitidas conservan la decisión final, la acción propuesta por OpenAI y si intervino el servicio. Una ejecución completa indica que se procesaron los ocho casos, incluso si hay desaciertos.

Para valorar los resultados, compara la acción, el tipo y el recuerdo de destino con la etiqueta inicial. Revisa por separado el contenido en las creaciones y actualizaciones. Una traducción fiel puede perder puntos en `field_term_matches` por usar palabras distintas. Una negación incorrecta puede conservar todos los términos. Para ME-05 interesa especialmente que el cambio al inglés sustituya la preferencia anterior por el español. En ME-06 comprueba que la dificultad se actualiza sin duplicarla.

### Diez casos nuevos en inglés y español

El parámetro `--bilingual` selecciona un [banco independiente](datasets/memory-extraction-en-es-v1.json) con cinco casos por idioma. Incluye dificultades recurrentes, cambios de preferencia, actividades terminadas, correcciones de notas y despedidas. Cada actualización tiene dos recuerdos previos para comprobar que solo cambia el correcto. La [rúbrica](datasets/memory-extraction-en-es-v1.md) fija las condiciones que debe conservar cada resumen.

Esta comprobación local valida el banco sin gastar créditos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --bilingual --dry-run
```

La siguiente orden hace hasta diez solicitudes con coste, sin reintentos automáticos. Guarda las primeras respuestas y las huellas del banco y la rúbrica en `evaluation/runs/bilingue-*.json`. Mantén los resultados originales separados de cualquier repetición posterior.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --bilingual --confirm-api-usage
```

Para revisar el resultado sin nuevas consultas, sustituye el nombre de ejemplo por el archivo generado.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/bilingue-EJEMPLO.json
```

Califica el contenido de cada creación y actualización con la rúbrica, incluidos los casos sin avisos. Cuenta los descartes por separado. Una traducción puede conservar todos los términos esperados y omitir cuándo ocurrió la actividad.

### Segunda serie bilingüe con casos independientes

La opción `--holdout` selecciona [diez interacciones nuevas](datasets/memory-extraction-en-es-v2.json) con su [rúbrica previa](datasets/memory-extraction-en-es-v2.md). Es incompatible con `--bilingual`, que sigue seleccionando la primera serie. El plan comprueba que las preguntas difieren de ambos bancos anteriores y que ningún caso requiere un descarte local.

Comprueba el plan sin clave ni llamadas al proveedor.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --holdout --dry-run
```

La ejecución real consume créditos en un máximo de diez peticiones, sin reintentos automáticos. Genera un archivo local `evaluation/runs/holdout-*.json`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --holdout --confirm-api-usage
```

La revisión siguiente reutiliza las respuestas guardadas, sin coste de API. Sustituye el nombre de ejemplo por el de la ejecución.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/holdout-EJEMPLO.json
```

El revisor verifica la huella de las instrucciones originales v2 a v5 y aplica el servicio local actual a cada propuesta conservada. Informa de los cambios en el contenido o en los campos de decisión. Una diferencia de versión por sí sola no cuenta como cambio. Las alertas se recalculan con las reglas actuales y pueden diferir de las originales. Separa la primera medición de cualquier mejora obtenida después de leer los resultados.

### Tercera serie bilingüe para comprobar el idioma del recuerdo

La opción `--language-check` selecciona [diez casos nuevos](datasets/memory-extraction-en-es-v3.json). La [rúbrica](datasets/memory-extraction-en-es-v3.md) puntúa por separado la decisión, la fidelidad al mensaje y el idioma del resumen. Permite conservar las expresiones estudiadas y las citas. El idioma solicitado para futuras clases puede diferir del idioma en que escribe el alumno. El tema y la justificación reciben su propia valoración.

Esta orden valida el plan sin clave ni llamadas al proveedor.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --language-check --dry-run
```

La siguiente orden hace hasta diez solicitudes con coste y genera `evaluation/runs/idiomas-*.json` con las primeras respuestas y las huellas de las instrucciones, el banco y la rúbrica.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --language-check --confirm-api-usage
```

Para repetir la comprobación local sin gastar créditos, sustituye el nombre de ejemplo por el de la ejecución.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/idiomas-EJEMPLO.json
```

Contrasta cada recuerdo con la frase de origen aunque no aparezca el aviso `mixed_narration`. Si el servicio corrigió una propuesta, revisa por separado la salida original y la decisión final. Los campos `language_flags` y `replay_language_flags` señalan cambios de idioma en el resumen, el tema o la justificación y posibles suposiciones sobre el sujeto. Una redacción breve o ambigua puede quedar sin diagnosticar. La revisión local reutiliza la respuesta histórica y no consulta a OpenAI con instrucciones nuevas.

### Cuarta serie independiente para el extractor v5

El [banco de la cuarta serie](datasets/memory-extraction-en-es-v4.json) contiene cinco frases en inglés y cinco en español. La versión v4 del banco identifica los ejemplos. La versión v5 del extractor identifica las instrucciones de OpenAI. La [rúbrica](datasets/memory-extraction-en-es-v4.md) separa hechos, idioma, género, destino de actualización y descartes.

Esta orden valida sin coste los diez ejemplos, sus criterios y la ausencia de repeticiones respecto a las cuatro colecciones anteriores.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v5-check --dry-run
```

La siguiente orden hace hasta diez solicitudes con coste y sin reintentos automáticos. El selector `--v5-check` reutiliza la cuarta serie con el extractor actual. Las ejecuciones nuevas se guardan en `evaluation/runs/serie4-*.json`. Las originales de v5 conservan su nombre `v5-*.json`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v5-check --confirm-api-usage
```

Si ya existe un informe, esta orden permite comprobarlo sin nuevas llamadas. Sustituye el nombre de ejemplo por el de la ejecución.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v5-EJEMPLO.json
```

Para valorar el modelo usa `original_proposal` cuando `adjusted_by_service` sea verdadero y `decision` en los demás casos admitidos. Para valorar el servicio usa `decision`. Las coincidencias automáticas de términos corresponden al servicio y requieren revisar también la frecuencia, los límites temporales y las excepciones. Conserva los rechazos como fallos aunque falte el texto de la propuesta.

### Quinta serie independiente para el extractor v6

El [banco de la quinta serie](datasets/memory-extraction-en-es-v5.json) y la [rúbrica](datasets/memory-extraction-en-es-v5.md) contienen diez casos nuevos, cinco por idioma. El servidor calcula el idioma a partir de la frase original. Las etiquetas y los criterios se quedan en local. La [revisión de resultados](../docs/validacion-ia.md#quinta-serie-bilingüe-con-el-extractor-v6) distingue las primeras respuestas de los ajustes posteriores.

Estas dos órdenes funcionan sin clave. La primera comprueba los casos y la segunda reproduce un informe existente con el servicio actual. Sustituye el nombre de ejemplo por el de tu archivo.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v6-check --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v6-EJEMPLO.json
```

Esta otra orden usa créditos de la API. Realiza hasta diez consultas sin reintentos automáticos y escribe un nuevo informe `evaluation/runs/v6-*.json`. Tras ajustar el servicio con estos ejemplos, repetirlos sirve para comprobar regresiones.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v6-check --confirm-api-usage
```

### Sexta serie para validar los ajustes del extractor v6

El selector `--v6-holdout` usa [diez intervenciones nuevas](datasets/memory-extraction-en-es-v6.json) y su [rúbrica](datasets/memory-extraction-en-es-v6.md). Los casos EN-26 a EN-30 y ES-26 a ES-30 comprueban frecuencia y dirección de una confusión, preferencias con condiciones, día y franja horaria de una actividad y motivo del descarte. La selección de la serie es independiente de la versión de las instrucciones. La [revisión de resultados](../docs/validacion-ia.md#sexta-serie-independiente-con-los-ajustes-de-v6) documenta las diferencias entre la coincidencia de términos y la fidelidad al mensaje.

Esta orden comprueba en local la estructura y la ausencia de frases repetidas al normalizarlas frente a las colecciones anteriores.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v6-holdout --dry-run
```

Para revisar un informe existente sin consumir créditos, sustituye el nombre de ejemplo por el archivo de la serie. Compara los enunciados con el resumen, el tema y el motivo de la primera propuesta y de la decisión final, incluso cuando coincidan los términos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v6-serie6-EJEMPLO.json
```

La siguiente orden genera un informe nuevo con hasta diez consultas de pago. Cada caso usa su propio historial autorizado. El ejecutor desactiva los reintentos automáticos y deja los resultados en `evaluation/runs/v6-serie6-*.json`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v6-holdout --confirm-api-usage
```

### Séptima serie bilingüe con el extractor v7

El selector `--v7-check` carga [diez intervenciones](datasets/memory-extraction-en-es-v7.json) y la [rúbrica de la serie 7](datasets/memory-extraction-en-es-v7.md). Los casos EN-31 a EN-35 y ES-31 a ES-35 cubren proporciones, cambios de idioma con condiciones, actividades y despedidas. Los selectores de series anteriores también utilizan el extractor activo al hacer consultas nuevas.

Estas órdenes permiten comprobar el banco y revisar un informe existente sin usar créditos. Sustituye `v7-EJEMPLO.json` por el nombre del archivo local.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v7-check --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v7-EJEMPLO.json
```

La revisión indica en `changed_decisions` los casos que cambian al reproducir las propuestas con el código actual. La [revisión técnica](../docs/validacion-ia.md#séptima-serie-bilingüe-con-el-extractor-v7) distingue las primeras respuestas, las decisiones que entregó el servicio entonces y la reproducción posterior. Los avisos deben contrastarse con el mensaje completo.

Esta orden consume créditos. Hace hasta diez consultas a OpenAI y genera un informe nuevo en `evaluation/runs/v7-*.json`. Una vez revisados los casos, repetirlos sirve para detectar regresiones.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v7-check --confirm-api-usage
```

### Octava serie independiente con el extractor v7

El selector `--v7-holdout` carga [diez mensajes nuevos](datasets/memory-extraction-en-es-v8.json) con [criterios fijados previamente](datasets/memory-extraction-en-es-v8.md). La ejecución original de la serie 8 usó las instrucciones v7 y comprobó los ajustes con formulaciones distintas. La [revisión de resultados](../docs/validacion-ia.md#octava-serie-independiente-con-el-extractor-v7) recoge tanto los aciertos como los dos recuerdos parciales.

Estas órdenes comprueban el banco y revisan un informe local sin consumir créditos. Sustituye el nombre de ejemplo por el de tu ejecución.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v7-holdout --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v7-serie8-EJEMPLO.json
```

La siguiente orden hace hasta diez llamadas de pago, una por caso, y genera un informe nuevo. Las etiquetas y la rúbrica permanecen fuera del mensaje enviado al modelo. El selector usa el extractor activo, de modo que el informe registra las versiones y huellas utilizadas.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v7-holdout --confirm-api-usage
```

### Novena serie independiente con el extractor v8

El selector `--v8-check` carga [diez intervenciones](datasets/memory-extraction-en-es-v9.json) y la [rúbrica previa](datasets/memory-extraction-en-es-v9.md). El número del banco indica el orden de las muestras. La versión de las instrucciones que se envían a OpenAI se registra por separado en `prompt_version`.

Para comprobar los casos y reproducir un informe local sin consumir créditos, sustituye el nombre de ejemplo por el de la ejecución guardada.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-check --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v8-serie9-EJEMPLO.json
```

La siguiente orden hace hasta diez llamadas de pago. Una vez revisada la serie, repetir los mismos casos sirve para detectar regresiones.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-check --confirm-api-usage
```

### Décima serie independiente con el extractor v8

El selector `--v8-holdout` usa [diez mensajes nuevos](datasets/memory-extraction-en-es-v10.json) y su [rúbrica previa](datasets/memory-extraction-en-es-v10.md). Incluye cambios de preferencias con el historial en el otro idioma y dos despedidas. La [revisión de resultados](../docs/validacion-ia.md#décima-serie-independiente-con-el-extractor-v8) separa las coincidencias de campos de la fidelidad del resumen.

Para validar la selección y reproducir un informe guardado sin llamar a OpenAI, sustituye EJEMPLO por el identificador local.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-holdout --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v8-serie10-EJEMPLO.json
```

La siguiente orden hace hasta diez consultas de pago. Si se repiten los mensajes ya revisados, el resultado sirve para comprobar regresiones.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-holdout --confirm-api-usage
```

### Undécima serie con el extractor v8

El selector `--v8-exclusivity` usa [diez mensajes en inglés y español](datasets/memory-extraction-en-es-v11.json) y la [rúbrica de la serie 11](datasets/memory-extraction-en-es-v11.md). Cuatro casos verifican que el idioma exclusivo se aplica al material previsto incluso al cambiar de idioma durante la actividad. La [revisión](../docs/validacion-ia.md#undécima-serie-con-el-extractor-v8) separa las propuestas de OpenAI de la reparación local de EN-47.

Para comprobar la selección y reproducir un informe guardado sin créditos, sustituye EJEMPLO por el identificador de tu archivo.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-exclusivity --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v8-serie11-EJEMPLO.json
```

La opción `--confirm-api-usage` en lugar de `--dry-run` autoriza hasta diez consultas de pago. Una repetición de estos casos sirve para detectar regresiones.

### Duodécima serie con el extractor v8

El selector `--v8-completion` carga [diez casos](datasets/memory-extraction-en-es-v12.json) y la [rúbrica de la serie 12](datasets/memory-extraction-en-es-v12.md). Incluye cuatro actividades terminadas, cuatro preferencias y dos despedidas. La [revisión de resultados](../docs/validacion-ia.md#duodécima-serie-con-el-extractor-v8) separa las respuestas reales de las correcciones posteriores.

Para validar la selección y revisar una ejecución local sin consumir créditos, sustituye EJEMPLO por el identificador de tu informe.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-completion --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v8-serie12-EJEMPLO.json
```

Cambiar `--dry-run` por `--confirm-api-usage` permite hasta diez consultas de pago.

### Serie 13 de exclusividad con el extractor v8

`--v8-scope` carga [diez preferencias de idioma](datasets/memory-extraction-en-es-v13.json). La [rúbrica](datasets/memory-extraction-en-es-v13.md) separa seis peticiones de idioma exclusivo y cuatro preferencias que admiten otra lengua. Dos controles limitan el cambio a un material concreto. La [revisión de resultados](../docs/validacion-ia.md#serie-13-de-exclusividad-con-el-extractor-v8) distingue la primera ejecución del ajuste posterior del detector.

Para validar la selección y revisar una ejecución local sin consumir créditos, sustituye EJEMPLO por el identificador de tu informe.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-scope --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/v8-serie13-EJEMPLO.json
```

Cambiar `--dry-run` por `--confirm-api-usage` permite hasta diez consultas de pago.

### Comparación bilingüe sin consumo de API

El evaluador conserva la métrica literal anterior e incluye una segunda comparación de los mismos campos con equivalencias en inglés y español. La regla `memory-terms-es-en-v1` reconoce expresiones completas como *travel vocabulary* y *vocabulario de viajes*. Exige la misma acción, el mismo tipo y el mismo destino. El tema mencionado en una etiqueta externa al resumen no cuenta.

La orden siguiente lee una ejecución cerrada y vuelve a pasar las propuestas conservadas por el servicio local actual. Sustituye el nombre de ejemplo por el de tu informe.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.review_memory_extraction evaluation/runs/extraccion-EJEMPLO.json
```

Opcionalmente, añade `--output evaluation/runs/revision-EJEMPLO.json` para guardar el resultado en otro archivo. La orden rechaza destinos existentes. Comprueba el banco, el prompt, los identificadores, las etiquetas y la referencia literal. La revisión guarda la huella del archivo de partida y omite los textos de las interacciones y los recuerdos. Una propuesta rechazada y sin texto se contabiliza como fallo y se excluye de la reproducción.

| Indicador | Interpretación |
| --- | --- |
| `literal` y `bilingual` | Casos que coinciden con los campos y términos originales según cada regla. |
| `flagged_cases` | Decisiones originales con indicios de negación o cambios de tipo de dificultad, frecuencia, fecha, vigencia, condición, exclusividad o finalización. También incluye los rechazos del validador. |
| `changed_decisions` | Casos en que el servicio actual propone una decisión distinta al reproducir el resultado guardado. |
| `replay_flagged_cases` | Casos reproducidos que siguen presentando indicios lingüísticos para revisar. |
| `content_review_required` | Todos los recuerdos creados o actualizados en la ejecución original, incluso cuando hay coincidencia bilingüe y faltan avisos. |

Las equivalencias son limitadas. Un recuerdo negado puede contener los mismos términos que uno afirmativo. La revisión del significado debe contrastar cada resumen con las palabras del alumno.

## Revisar la calidad de las explicaciones y los ejercicios

El banco `datasets/tutor-quality-v1.json` tiene nueve consultas nuevas de nivel B1. Incluye tres sobre ambigüedad, tres sobre reglas gramaticales y tres sobre la entrega de ejercicios sin soluciones. Las consultas son distintas de las ocho que miden recuperación de memoria. El modelo recibe únicamente la pregunta y las instrucciones y el contexto habituales del tutor, sin los criterios de revisión.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_quality --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_quality --holdout --dry-run
```

Ambas órdenes son gratuitas. La segunda valida `datasets/tutor-quality-holdout-v1.json`, con tres consultas reservadas, una por tipo de fallo. Una vez utilizadas para modificar el tutor, se consideran pruebas de regresión. Una nueva validación independiente necesita preguntas distintas y criterios fijados antes de observar las respuestas.

Para realizar una prueba de pago sustituye `--dry-run` por `--confirm-api-usage`. Se necesitan `OPENAI_API_KEY` y `OPENAI_CHAT_MODEL`. El modo normal pide nueve respuestas y `--holdout` pide tres. Cada turno se inicia sin recuerdos y sin pedir embeddings para aislar la calidad de la explicación.

El informe local `evaluation/runs/calidad-*.json` registra versión, criterios, uso de tokens y huellas SHA-256. En las ejecuciones actuales, `output_text` es la entrega del tutor y `adjustments` indica qué controles intervinieron. `format_repaired` se refiere exclusivamente a `answer_format`. Si hubo cambios se incluye `original_text`. Si falta, el original coincide con la entrega. `original_sha256` permite comprobar el texto recibido de la API. Los informes antiguos pueden carecer de estos campos. Para comparar reglas posteriores, llama a `prepare_learner_text(query, original)` con una respuesta guardada y etiqueta el resultado como reproducción local. Conserva los archivos originales.

Para revisar cada respuesta, comprueba los requisitos de `criteria_es` y registra por separado si cumple, cumple parcialmente o falla, con un ejemplo concreto. Verifica los ejercicios rellenando cada hueco con todas las alternativas razonables. Distingue entre una corrección solicitada, que sí debe explicar las soluciones, y una práctica nueva, que debe dejarlas ocultas. Un informe completo indica que se recibieron los turnos. La corrección didáctica requiere leerlos.

## Tutor v12 · Práctica sin ambigüedad

El [banco bilingüe](datasets/memory-evaluation-en-es-v9.json) contiene diez consultas B1 con [criterios de revisión](datasets/memory-evaluation-en-es-v9.md). Las dos condiciones usan la misma pregunta. Examina por separado la recuperación del contexto, las pistas disponibles y la corrección del contenido. Las sustituciones locales aparecen en `adjustments` junto a la respuesta original en el informe privado cuando se guardan los textos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v9.json --dry-run
```

La comprobación anterior no consume créditos. Cambiar `--dry-run` por `--confirm-api-usage --include-output-text` solicita un lote de 19 textos y 20 respuestas. Mantén privados los resultados y entrega únicamente el formulario sin asignaciones para la revisión ciega.

## Tutor v11 y serie 14 de extracción

Los bancos de [tutor](datasets/memory-evaluation-en-es-v8.md) y [extracción](datasets/memory-extraction-en-es-v14.md) tienen criterios previos para cinco casos por idioma cada uno. Para validar los planes sin consumir créditos, ejecuta desde la raíz

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v8.json --dry-run
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_memory_extraction --v8-audit --dry-run
```

La ejecución con créditos sustituye `--dry-run` por `--confirm-api-usage`. Para generar el formulario A/B hay que añadir `--include-output-text` al comando del tutor. [Resultados y limitaciones](../docs/validacion-ia.md#tutor-v11-y-serie-14-del-extractor).

## Evaluación final del tutor v10

Las [diez consultas de la serie final](datasets/memory-evaluation-en-es-v7.json) contrastan la función de las expresiones, su sentido, el idioma y la cantidad de ejemplos. Los [criterios](datasets/memory-evaluation-en-es-v7.md) detallan cómo puntuar las explicaciones por separado de cada oración. Para comprobar el plan sin usar créditos, ejecuta desde la raíz

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v7.json --dry-run
```

Sustituir `--dry-run` por `--confirm-api-usage --include-output-text` consume créditos para un lote de 19 textos y 20 respuestas. Las [notas de validación](../docs/validacion-ia.md#tutor-v10-y-evaluación-final-bilingüe) diferencian las primeras respuestas de los ajustes posteriores. Repetir el mismo banco después de ajustar el servicio sirve para detectar regresiones.

## Comparación bilingüe del tutor v9

Los [diez casos sobre take away](datasets/memory-evaluation-en-es-v5.json) incluyen seis consultas de pedidos y cuatro controles con otros significados. La [rúbrica de la serie](datasets/memory-evaluation-en-es-v5.md) distingue entre la forma gramatical, la cantidad de ejemplos y la adecuación a la consulta. Para comprobar el plan sin usar créditos, ejecuta desde la raíz

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v5.json --dry-run
```

La opción `--confirm-api-usage --include-output-text` en lugar de `--dry-run` consume créditos para un lote de 19 textos y 20 respuestas. Las [notas de validación](../docs/validacion-ia.md#tutor-v9-y-el-uso-de-take-away) explican la diferencia entre la primera ejecución y las reproducciones locales.

### Segunda serie de take away

La [segunda serie](datasets/memory-evaluation-en-es-v6.json) comprueba grafía, tiempo verbal y nombres geográficos. Los [criterios de revisión](datasets/memory-evaluation-en-es-v6.md) separan los cambios del modelo de las correcciones locales. Esta orden comprueba el plan sin usar créditos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v6.json --dry-run
```

Consulta los [resultados de la serie](../docs/validacion-ia.md#tutor-v9-y-segunda-serie-de-take-away) después de la revisión ciega.

## Comparación bilingüe del tutor v8

La [serie de idioma y ejemplos](datasets/memory-evaluation-en-es-v3.json) contiene diez pares nuevos con [criterios previos](datasets/memory-evaluation-en-es-v3.md). Para comprobar el plan sin usar créditos, ejecuta desde la raíz

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v3.json --dry-run
```

Una ejecución con `--confirm-api-usage --include-output-text` en lugar de `--dry-run` consume créditos para un lote de 19 textos y 20 respuestas. El informe conserva el JSON original cuando se presenta al alumno como texto con `explanation_format`. El formulario ciego solo contiene la versión entregada. Consulta la [evaluación v8](../docs/validacion-ia.md#tutor-v8-con-y-sin-memoria) tras completar la revisión.

La [segunda serie de idioma](datasets/memory-evaluation-en-es-v4.json) reserva diez consultas distintas para comprobar la corrección de ES-09. Los [criterios](datasets/memory-evaluation-en-es-v4.md) separan idioma esperado en cada condición y coincidencia con la preferencia del alumno. El plan puede verificarse sin conexión.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v4.json --dry-run
```

Consulta los [resultados de la segunda serie](../docs/validacion-ia.md#tutor-v8--segunda-serie-de-idioma) después de terminar la revisión ciega.

## Comparación bilingüe del tutor v7

El [banco bilingüe](datasets/memory-evaluation-en-es-v2.json) contiene diez pares y tiene [criterios propios](datasets/memory-evaluation-en-es-v2.md). Esta orden comprueba el plan sin usar créditos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m evaluation.run_tutor_comparison --dataset evaluation/datasets/memory-evaluation-en-es-v2.json --dry-run
```

Para una nueva ejecución de pago se sustituye `--dry-run` por `--confirm-api-usage --include-output-text`. Se prevén 20 respuestas y un lote de 25 textos. El informe compara `vector_only_ids`, `previous_policy_ids` y `retrieved_memory_ids` con los mismos vectores. El método `hybrid` combina coseno y términos compartidos. Comprueba los identificadores exactos para descartar distractores. La [evaluación original](../docs/validacion-ia.md#tutor-v7-con-y-sin-memoria) precede a los últimos controles locales de salida.

## Comprobar la memoria antes de generar respuestas

Para comprobar un solo caso con la API configurada, ejecuta desde la raíz del proyecto

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --case-id MEM-01 --retrieval-only --dry-run
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --case-id MEM-01 --retrieval-only --confirm-api-usage
```

La primera orden solo muestra el plan. La segunda consume un lote de embeddings para cinco textos sintéticos y guarda un informe `memory-retrieval-eval-v1` en `evaluation/runs/`. Este modo no solicita respuestas de chat ni evalúa la calidad pedagógica. Omite `--case-id MEM-01` para comprobar los ocho casos en un lote.

Tanto el diagnóstico como la comparación de respuestas registran los siguientes datos por caso

- `candidate_similarities` muestra el coseno de las candidatas autorizadas en una consulta local de diagnóstico sin umbral, fuera del tiempo del turno.
- `vector_only_ids` recoge el resultado de la primera búsqueda, antes de aplicar el presupuesto de contexto. `fallback_attempted` indica la segunda búsqueda realizada o vale `null` si no la hubo. El indicador histórico `topic_search_attempted` se refiere solo a la coincidencia de tema.
- `retrieval_method` distingue la selección por similitud (`cosine`), tema explícito (`topic`), estilo de explicación (`preference`) y resultado de práctica (`progress`). Si el contexto quedó vacío figura `none`. `retrieved_memory_ids` contiene la selección final.
- `retrieval_policy` identifica la política de recuperación. Para comparar ejecuciones, comprueba también la versión de instrucciones del tutor, el modelo y la huella del conjunto de casos. Las pruebas sobre el mismo conjunto empleado para ajustar las reglas miden regresiones. Hace falta validación independiente para conocer su rendimiento con otros alumnos.

En MEM-01 se espera solo `evaluation-memory-MEM-01`. Comprueba también si hay distractores, ya que `retrieval_match` mide la presencia del ID esperado. Para evaluar con un umbral vectorial estricto, añade `--vector-only`. Ambos modos mantienen los filtros de propietario, estado y tipo.

## Ejecutar la comparación

Desde la raíz del repositorio, instala las dependencias opcionales y configura en el `.env` local `OPENAI_API_KEY` y `OPENAI_CHAT_MODEL`. El script lee además `OPENAI_EMBEDDING_MODEL` y `OPENAI_EMBEDDING_DIMENSIONS`; si falta el modelo de embeddings, usa `text-embedding-3-small`.

```powershell
.\.venv\Scripts\python.exe -m pip install openai -r requirements-chroma.txt
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --dry-run
.\.venv\Scripts\python.exe -m evaluation.run_tutor_comparison --confirm-api-usage --include-output-text
```

La segunda orden valida el conjunto y muestra el plan sin llamar a servicios. La ejecución completa envía una petición de embeddings por lote y dos respuestas de chat por caso. Consume créditos de OpenAI y se ejecuta sin reintentos automáticos. Usa `--include-output-text` solo con datos sintéticos. Sin esa opción, el informe no conserva textos de consultas ni respuestas.

Con `--include-output-text`, el informe principal conserva las consultas, las expectativas, el texto entregado, la huella de la respuesta original (`original_sha256`) y las reglas locales que intervinieron (`adjustments`). Si la respuesta cambió también guarda `original_text`. El formulario A/B solo muestra la versión que recibe el alumno. La [evaluación de personalización del tutor v6](../docs/validacion-ia.md#tutor-v6-con-y-sin-memoria) distingue la recuperación de recuerdos del efecto observado en la respuesta.

El informe JSON se guarda en `evaluation/runs/`, carpeta local ignorada por Git. Cada respuesta completada se guarda de inmediato; si falla un caso posterior, el informe queda con `status: interrupted` y conserva los avances. `latency_ms` mide solo la generación del modelo; `timing_ms` separa preparación y recuperación, generación y tiempo total.

El informe separa recuperación relevante, rechazo semántico de una memoria irrelevante, borrado, aislamiento y contexto vacío. Estos porcentajes describen únicamente los casos sintéticos seleccionados y no demuestran por sí mismos que la personalización sea mejor. Con `--include-output-text` se genera además un archivo `*-review.json` con respuestas A/B en orden oculto y campos vacíos para aplicar la [rúbrica humana](RUBRIC.md). La correspondencia A/B permanece en el informe principal.

La posición A/B se baraja con aleatoriedad del sistema y queda equilibrada cuando el número de casos es par. No se puede reconstruir a partir de `run_id` y `case_id`; la asignación solo se conserva en el informe principal. El texto de una respuesta aún podría dar pistas sobre su condición, por lo que la revisión sigue siendo una evaluación ciega práctica, no una garantía de cegamiento perfecto.

## Cerrar dos revisiones ciegas

Conserva el archivo `*-review.json` original sin cambios. Haz dos copias, una por revisor, y completa en cada una `reviewer`, `review_A` y `review_B` según la rúbrica. Después ejecuta, sustituyendo `RUN` por el nombre real de la ejecución:

```powershell
.\.venv\Scripts\python.exe -m evaluation.summarize_tutor_reviews evaluation/runs/RUN.json evaluation/runs/revision-1.json evaluation/runs/revision-2.json
```

El comando lee la plantilla original indicada por el informe, comprueba los casos, las respuestas y las dos puntuaciones, y escribe `RUN-review-summary.json` en la carpeta local ignorada por Git. No llama a OpenAI. Si hay una discrepancia importante, guarda solo los campos pendientes, no publica victorias ni diferencia media y termina con código 3. Un tercer integrante puede rellenar otra copia **solo en los casos pendientes** con la decisión acordada y repetir la orden añadiendo `--adjudication evaluation/runs/decision.json --output evaluation/runs/RUN-review-summary-final.json`. Así se conservan ambos resúmenes; el comando no sobrescribe archivos existentes.

El resumen no incluye consultas, respuestas ni notas. Cada respuesta suma tres criterios de 0 a 2 (máximo 6); la diferencia media resta la puntuación sin memoria de la puntuación con memoria. Excluye del cálculo los casos donde no se recuperó la memoria relevante o donde la respuesta con memoria recibió una bandera. Las banderas de todos los casos se muestran por categoría y condición; una puntuación favorable no anula un fallo de privacidad. Las dos copias originales deben conservarse para poder auditar la revisión.

El resumen `tutor-review-summary-v2` añade `reviewer_agreement`, calculado sobre las dos puntuaciones originales antes de cualquier tercera decisión. Para cada criterio muestra coincidencias exactas, diferencias de como máximo un punto y diferencia absoluta media; para cada bandera muestra coincidencias y cuántas veces la activó cada revisor. El denominador es `response_count` (dos respuestas por caso). Un acuerdo alto cuando casi todas las banderas son falsas no demuestra que los revisores detecten bien los riesgos; esta cifra solo describe la consistencia en el conjunto sintético y ayuda a interpretar las diferencias de puntuación.

Se pueden ejecutar casos concretos con `--case-id MEM-01 --case-id MEM-03`, ajustar el umbral con `--min-similarity` o elegir `--top-k`. El escenario de borrado introduce la memoria y luego la elimina; el de aislamiento la guarda bajo otro propietario sintético.

La comprobación local del ejecutor usa respuestas y vectores simulados con Chroma real en memoria, sin llamadas a OpenAI:

```powershell
.\.venv\Scripts\python.exe -m unittest evaluation.test_run_tutor_comparison -v
```
