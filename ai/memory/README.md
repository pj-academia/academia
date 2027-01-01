# Recuperación de memoria

`retrieval.py` implementa el núcleo independiente de recuperación que utiliza el adaptador de ChromaDB:

- filtra obligatoriamente por `user_id`;
- ignora memorias que no estén activas;
- permite limitar tipos de memoria;
- aplica similitud coseno, umbral mínimo y `top_k`;
- devuelve resultados ordenados de forma estable.

El módulo recibe embeddings ya calculados. El proveedor de `ai/embeddings/` generará los vectores y `chroma_store.py` proporciona las candidatas desde Chroma. La autorización se validará en el backend usando el alumno de la sesión autenticada.

El adaptador guarda contenido, vector, ID lógico, propietario, tipo, estado e importancia. Deriva el ID físico de la pareja `(user_id, memory_id)` para que dos alumnos puedan tener el mismo ID lógico sin sobrescribirse. El guardado exige que el propietario coincida con el alumno autenticado. La recuperación filtra por alumno y estado activo y comprueba de nuevo los datos recibidos. El borrado elimina contenido y vector de Chroma usando conjuntamente ID físico y propietario.

La interfaz sigue la documentación oficial de [colecciones](https://docs.trychroma.com/reference/python/collection), [configuración](https://docs.trychroma.com/docs/collections/configure) y [filtros](https://docs.trychroma.com/docs/querying-collections/metadata-filtering). `from_client` crea o abre la colección con distancia coseno y sin generación implícita de embeddings. Rechaza colecciones existentes que utilicen otra métrica, para que la búsqueda inicial y la selección final usen el mismo criterio.

## Filtro local de credenciales

`ai/credentials.py` detecta formatos concretos de claves y declaraciones explícitas de contraseña. El servicio de extracción devuelve `discard` si los reconoce en la interacción o en las memorias de entrada. La validación también rechaza propuestas que incluyan esos valores. La preparación del tutor, los adaptadores de OpenAI y la escritura de contenido en Chroma rechazan los datos detectados sin repetirlos en la excepción.

En los ocho casos sintéticos de extracción, ME-04 se descarta por posible credencial y ME-07 por fuente bloqueada. Quedan seis propuestas que puede generar el modelo. Estas reglas pueden producir falsas alarmas y omitir otros formatos de datos privados. El servicio que recibe la petición sigue siendo responsable de su autorización y del tratamiento de los registros.

## Uso desde el backend

```python
from ai.memory import ChromaMemoryStore, MemoryRecord

# client puede ser HttpClient o PersistentClient de Chroma.
store = ChromaMemoryStore.from_client(client, collection_name="academy_memories")
memory = MemoryRecord(
    memory_id="memory-1",
    user_id=authenticated_user_id,
    memory_type="progress",
    content="Confunde present perfect y past simple.",
    embedding=embedding_provider.embed_text("Confunde present perfect y past simple."),
    importance=3,
)
store.upsert_memory(memory, user_id=authenticated_user_id)
query_vector = embedding_provider.embed_text("Can we practise present perfect?")
results = store.retrieve(query_vector, user_id=authenticated_user_id)
store.delete_memory("memory-1", user_id=authenticated_user_id)
```

El backend debe obtener `authenticated_user_id` de la sesión, comprobar la propiedad en PostgreSQL y conservar allí fuente, fechas y confianza. Tras un borrado registrará la fuente bloqueada para evitar recrear automáticamente la memoria desde el mismo mensaje. Esa coordinación con PostgreSQL queda pendiente de la integración de Peio; el adaptador solo modifica el índice vectorial.

## Extracción y validación

`extraction.py` valida las propuestas generadas con [memory-extraction-v8](../prompts/memory-extraction-v8.md). Admite `create`, `update` y `discard`, exige confianza mínima de 0.70 y rechaza campos desconocidos, tipos inválidos, IDs de actualización inexistentes y cambios de tipo en actualizaciones. Una creación idéntica a una memoria activa se convierte en actualización para evitar duplicados.

El servicio recibe únicamente memorias activas ya autorizadas por el backend. Si PostgreSQL indica que el mensaje de origen está bloqueado después de un borrado, devuelve `discard` sin llamar al modelo. Este módulo no persiste datos y sus pruebas utilizan un generador simulado.

`extraction-evaluation-cases-v1.json` aporta ocho casos sintéticos y sin datos personales para medir acciones, tipos, destino y términos esenciales. `extraction_evaluation.py` separa `action_accuracy` de `field_term_accuracy`: esta última solo mide coincidencias de campos y palabras clave, no fidelidad del recuerdo. Un texto que contradice al alumno puede contener las mismas palabras y necesita revisión de significado.

Cada creación o actualización queda en `pending_content_review` hasta que un revisor comprueba la decisión generada. El argumento opcional `content_reviewer(case, decision)` devuelve `True` para aceptar su fidelidad, `False` para rechazarla o `None` para dejarla pendiente. El informe separa `accepted_content_reviews`, `rejected_content_reviews` y fallos por caso. Un error del revisor deja el caso pendiente y no interrumpe los demás. Las pruebas con respuestas simuladas comprueban esta mecánica; no acreditan la calidad de ningún modelo.

El cargador exige que las etiquetas de actualización apunten a un ID de texto existente del mismo tipo de memoria. La [guía de evaluación](../../evaluation/README.md) explica cómo probar la extracción con el adaptador de OpenAI y revisar las propuestas sin ejecutar el chat.

Cuando el alumno pide expresamente que todas las explicaciones sean solo en inglés o solo en español, el servicio conserva la exclusividad si el modelo la reduce a una preferencia simple por el mismo idioma. La comprobación se limita a formulaciones explícitas en inglés y español. Evita extender una solicitud temporal o una negación a todas las sesiones.

Para materiales concretos, [fidelity.py](fidelity.py) puede reponer «only» o «solo» delante del idioma si reconoce el mismo material, contexto, fecha y condición en la petición y en el resumen. Distingue «usa solo inglés para los títulos» de «usa inglés solo para los títulos». Ante una formulación ambigua mantiene la propuesta sin añadir restricciones. La [serie 11](../../docs/validacion-ia.md#undécima-serie-con-el-extractor-v8) incluye la comprobación de la corrección sobre la respuesta original de EN-47.

Si el alumno dice expresamente que siempre confunde dos conceptos y el modelo lo resume como una confusión frecuente, el servicio conserva «siempre» y atribuye la afirmación al alumno. El cambio exige que ambas frases sigan los patrones previstos y nombren el mismo par de conceptos. El control de duplicados se aplica a la propuesta recibida y, si procede, a la versión corregida.

`openai_extractor.py` implementa ese adaptador mediante Responses API y salida estructurada con JSON Schema estricto. Envía las memorias autorizadas como datos no confiables, desactiva `store` y deja la validación y decisión final en `MemoryExtractionService`. El modelo se configurará con `OPENAI_MEMORY_MODEL`; la clave queda exclusivamente en `OPENAI_API_KEY`, leída por el SDK oficial.

Una prueba compara las instrucciones que se envían a OpenAI con el documento v8. Se mantienen las versiones v2 a v7 para verificar informes históricos. El servidor comprueba las relaciones entre acción y campos, los límites y el destino autorizado. Por ejemplo, `discard` exige que los seis campos educativos sean `null` y siempre conserva una justificación no vacía.

En v8, `narrative_language` se deriva únicamente del mensaje actual. Si la evidencia resulta ambigua, el servidor envía `null` y deja la decisión al modelo. [spanish.py](spanish.py) corrige algunos cambios de idioma, sujetos mixtos y sustituciones de vocabulario con evidencia compartida. [preference_scope.py](preference_scope.py) busca una sola preferencia compatible con la actividad y el tipo de corrección. La conversión de creación a actualización por ámbito requiere coincidencia del valor, la fecha y las condiciones reconocidas. La validación no cubre todas las paráfrasis posibles. La [evaluación de la serie 8](../../docs/validacion-ia.md#octava-serie-independiente-con-el-extractor-v7) explica los dos casos de pérdida de contexto que motivaron los cambios.

La versión 8 pide comenzar por el medio y la finalidad de la actividad. El servicio puede recuperar un medio de escritura en español o un proyecto educativo en inglés a partir de estructuras reconocidas. Comprueba los términos y el recuento antes de incorporar contexto. En español se elimina el sujeto de algunas propuestas cuando la persona habla de su propio aprendizaje.

[frequency.py](frequency.py) contrasta las cantidades, el sentido de la confusión y el conjunto de intentos. [fidelity.py](fidelity.py) puede recuperar una condición o la operación de un ejercicio cuando coinciden la actividad y los términos. Para los materiales de escritura se usa un vocabulario limitado y se comprueba la sustitución en ambos textos. [narrative.py](narrative.py) trata despedidas explícitas y algunos sujetos con género no indicado en los motivos en español. Estas reglas dejan sin modificar las formulaciones que no reconocen.

La versión v5 pide redactar el resumen, el tema y la justificación en el idioma de la intervención actual. Si alguien pide en español correcciones solo en inglés, el resumen debe expresar esa preferencia en español y conservar las citas y los términos estudiados. En la [cuarta serie bilingüe con OpenAI](../../docs/validacion-ia.md#cuarta-serie-bilingüe-con-el-extractor-v5) solo cinco de los ocho resúmenes respetaron el idioma del mensaje. También hubo una propuesta de creación que habría duplicado una preferencia. La validación de los campos por sí sola no garantiza estos dos requisitos.

[narrative.py](narrative.py) reconoce algunas declaraciones explícitas sobre el idioma de las explicaciones de comprensión auditiva o lectora. Comprueba la fecha y busca una única preferencia compatible en el historial autorizado. En los patrones admitidos rechaza destinos ambiguos y no sobrescribe otras materias. También puede sustituir pronombres sin respaldo por una referencia neutral y ofrecer una justificación local de la operación en el idioma del alumno. Estos patrones no cubren todas las formas de expresarse.

En las prácticas de pedidos, los patrones reconocidos distinguen entre carta, preguntas de caja y preguntas del camarero, y comprueban el establecimiento en ambos idiomas. Para convertir una creación en actualización debe haber un único registro compatible. El servicio también reconoce despedidas en español con buenos deseos y puede localizar el motivo del descarte. La [décima serie](../../docs/validacion-ia.md#décima-serie-independiente-con-el-extractor-v8) documenta un límite de la validación de exclusividad fuera de estos patrones.

El servicio puede corregir frases mixtas de dificultad recurrente solo si reconoce la afirmación y verifica los dos términos, su orden, la frecuencia y el contexto. Una expresión como «Siempre confunde lose y miss» es válida. El aviso `mixed_narration` señala posibles mezclas de la parte narrativa para revisión. Es una heurística que no detecta todas las mezclas ni acredita el idioma de una traducción íntegra. Las plantillas inglesas de frecuencia y preferencia conservan la correspondencia con los formatos históricos en español al buscar duplicados.

La versión v3 pide distinguir una dificultad personal del concepto trabajado y conservar en el resumen la frecuencia, el contexto, las fechas y las condiciones. [fidelity.py](fidelity.py) puede recuperar matices de formulaciones explícitas y acotadas en inglés y español. Cuando detecta una confusión recurrente entre las mismas dos palabras, puede reclasificar una creación de `semantic` a `progress`. Las actualizaciones mantienen el tipo y el destino autorizados. Para restaurar «solo» en comentarios o correcciones se comprueban la materia, el idioma y el alcance temporal. El texto de la condición se conserva.

Estos controles cubren patrones concretos. Los avisos de [evaluación](extraction_evaluation.py) señalan posibles pérdidas para revisión, sin cambiar el contenido ni certificar fidelidad. Una fecha relativa se conserva como texto. Aplicar una preferencia futura requiere interpretar ese texto junto con la fecha de origen.

Cada colección debe usar un único modelo y dimensión de embeddings. Si se cambia el modelo, se crea otra colección y se reindexa; no deben mezclarse vectores de modelos distintos aunque tengan igual dimensión. La búsqueda de Chroma es aproximada: el umbral y los resultados se calibrarán con el conjunto de evaluación.

## Verificación

### Servicio de contexto

`service.py` conecta el proveedor de embeddings con el almacén: recibe la consulta como texto y el alumno autenticado, pide un vector y recupera memorias. Devuelve un `MemoryContext` sin vectores ni identificadores de usuario. Mantiene ID lógico, tipo, contenido y similitud para la integración; la similitud no se incluye en el JSON para el tutor porque no representa confianza ni progreso.

```python
from ai.memory import MemoryContextService

service = MemoryContextService(embedding_provider, store)
context = service.recall(student_message, user_id=authenticated_user_id)
# Comprobar estos IDs en PostgreSQL y completar fuente/fecha antes del tutor.
memory_ids = [item.memory_id for item in context.items]
retrieved_memories = context.to_json()
```

Por defecto el servicio admite 3 memorias, consultas de hasta 4000 caracteres, resúmenes de hasta 600 caracteres y un JSON de contexto de hasta 1800 caracteres, incluidos metadatos y escapes. Los límites se ajustan en `MemoryContextPolicy`, con un máximo de 10 memorias. Los resúmenes que no caben se omiten enteros para evitar cambiar su significado.

La búsqueda vectorial exige una similitud de 0,70 por defecto. Si queda vacía, el servicio reutiliza el vector para las búsquedas adicionales. Se aplican estos criterios por orden, siempre que el filtro permita el tipo de memoria correspondiente.

| Petición | Tipo permitido | Criterio adicional |
| --- | --- | --- |
| Tema explícito de inglés | `progress` | El tema también figura en el recuerdo. Se distingue *present perfect* de *present perfect continuous*. |
| Recomendación de práctica o consulta de progreso | `progress` | Hay un resultado de evaluación con una puntuación y una escala válidas, por ejemplo 3 de 5. |
| Vocabulario sin tema reconocido | `progress` | Se combinan un 75 % de coseno y un 25 % de cobertura de términos de la consulta. Se exigen coseno ≥ 0,36 y dos términos compartidos. Se omite la selección si las dos mejores candidatas distan menos de 0,05. |
| Explicación o cambio del idioma de respuesta | `preference` | La preferencia describe el idioma o el formato de las explicaciones, ejemplos o correcciones. |

Cada búsqueda adicional comprueba hasta 12 candidatas del tipo solicitado. Se conserva como máximo una que pertenezca al alumno, siga activa, satisfaga el criterio y quepa en el contexto. Se mantiene el coseno original. Si la búsqueda híbrida no devuelve una dificultad y se detecta una petición de explicación, se comprueba la preferencia. Con `hybrid_progress=False` se reproduce la política anterior. La similitud no indica qué nota es la más reciente.

El vocabulario de estas reglas es limitado. Un saludo o una consulta sin señal reconocible no activa la segunda búsqueda. Para mantener el modo vectorial estricto, usa `MemoryContextPolicy(topic_fallback=False)`. El diagnóstico opcional `on_retrieval` recibe identificadores y motivo de consulta. Se excluye del JSON enviado al tutor.

Las consultas inválidas y los filtros de tipos vacíos se resuelven antes de llamar al proveedor de embeddings. Los errores de proveedor o almacén se propagan y no se presentan como búsquedas sin resultados. El servicio no conserva una caché de memorias entre llamadas: vuelve a consultar el índice y respeta los borrados posteriores.

`to_json()` etiqueta el contenido como datos educativos no confiables y mantiene el texto dentro de campos JSON. `TutorTurnService` aplica las reglas versionadas y conserva este bloque separado del mensaje actual; `OpenAITutorResponder` valida la respuesta del proveedor. Serializar como JSON no elimina por sí solo las instrucciones maliciosas. La autorización definitiva en PostgreSQL y el cableado con los endpoints del backend siguen pendientes.

### Pruebas

Las pruebas unitarias funcionan sin instalar Chroma:

```powershell
python -m unittest discover -s ai -t . -v
```

Para ejecutar también la integración con `chromadb==1.5.9` en memoria, desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-chroma.txt
.\.venv\Scripts\python.exe -m unittest discover -s ai -t . -v
```

Estas pruebas usan vectores de ejemplo, desactivan la telemetría de Chroma y no descargan modelos ni llaman a OpenAI. Comprueban guardar, actualizar, recuperar, filtrar y borrar; también que el mismo ID en dos alumnos permanezca aislado. Sin la dependencia opcional, la integración se marca explícitamente como omitida. En VS Code puede seleccionarse `.venv\Scripts\python.exe` como intérprete.

### Demo para el equipo

Desde la terminal integrada de VS Code, con las dependencias opcionales instaladas:

```powershell
.\.venv\Scripts\python.exe -m ai.memory.demo
```

La demo guarda ejemplos de dos alumnos, abre otra instancia del servicio, consulta la dificultad del primero, la borra y vuelve a consultar. La memoria del segundo se conserva. Chroma funciona realmente en memoria; el proveedor utiliza vectores fijos y solo admite los textos de ejemplo. Esto permite comprobar el recorrido y el aislamiento sin API key. No evalúa la calidad semántica de OpenAI ni la personalización del tutor. Los datos desaparecen al terminar la ejecución.

### Demo de extracción sin dependencias externas

Para mostrar al equipo las reglas de creación y actualización desde la raíz del repositorio:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ai.memory.extraction_demo
```

Recorre siete escenarios con propuestas guionizadas: crear una dificultad, repetirla sin duplicarla, crear una preferencia, cambiarla, descartar un saludo, rechazar una confianza insuficiente y descartar una fuente bloqueada después de un borrado simulado. Utiliza el adaptador de extracción y el validador reales con un cliente local. El estado y la señal de bloqueo son simulados; PostgreSQL, autorización y coordinación de borrados siguen pendientes del backend.

La salida muestra el número de memorias y las llamadas simuladas por paso. Termina con una sola preferencia actualizada; el último paso no llama al generador. Todas las propuestas y datos son sintéticos y desaparecen al terminar. La demo funciona con la biblioteca estándar de Python, sin instalar OpenAI ni Chroma, y no mide la calidad del modelo.

El mismo recorrido se puede consultar como JSON, con las decisiones y el estado de cada paso:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ai.memory.extraction_demo --json
```
