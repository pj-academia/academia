# Academia IA · Tutor de inglés con memoria educativa

[Memoria individual final (Word)](Memoria-IA-Jupiter-Individual.docx) · [PDF](Memoria-IA-Jupiter-Individual.pdf) · [Capítulo técnico con diagramas](Memoria-IA-Jupiter.pdf) · Aportación de TONIRUIZ1982 · Evaluación humana en curso

## 1. Un tutor que retoma la práctica de inglés

Dos alumnos obtienen 8 de 12 en la prueba inicial. Ambos empiezan en B1. Tras la primera misión, uno acierta un ejercicio de tres y el otro resuelve los tres. ¿Qué les proponemos mañana?

Academia IA combina un diagnóstico breve, una ruta de práctica y un tutor que recupera dificultades previas. En la simulación, el primer alumno refuerza la comprensión y el segundo avanza a present perfect. Los dos mantienen el nivel B1.

![La puntuación orienta el nivel. La corrección de la misión aporta la evidencia para elegir el próximo repaso.](01-recorrido.svg)

*Figura 1. Del diagnóstico a la recomendación de la sesión siguiente.*

### Qué decide la aplicación

El diagnóstico ordena los ejercicios por dificultad y oculta las soluciones. La ruta utiliza un banco de 34 ejercicios originales. Tras corregir una entrega, prioriza el refuerzo si el acierto acumulado de un tema es inferior al 70 % o si han pasado al menos siete días desde la práctica.

Si no hay refuerzos pendientes, la ruta busca un tema nuevo del nivel con ejercicios suficientes. Cuando se agotan, vuelve al repaso. Estos umbrales son hipótesis de diseño. El resultado inicial orienta la práctica y carece de valor de certificación.

### Valor para el alumno y para la academia

La propuesta busca reducir el tiempo que el alumno dedica a explicar de nuevo sus dificultades. Para una academia, la razón de cada recomendación permite revisar la continuidad entre sesiones. Un piloto debería comparar el tiempo hasta el primer ejercicio pertinente, la vuelta a siete días y el acierto en una prueba diferida.

### Viabilidad del enfoque

La corrección del banco y la elección de misión funcionan sin consultar al modelo. El coste variable se concentra en la generación, la extracción y los vectores. Para estimar el margen por alumno activo hay que medir cuántos turnos utiliza y sumar el coste de infraestructura.

> **Aportación individual de TONIRUIZ1982.** Diagnóstico y selección de misiones, integración de modelos preentrenados, memoria vectorial, controles didácticos y evaluación bilingüe. El alcance comprobado corresponde al módulo de IA en Python.

**Evidencias** · [Diagnóstico](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/placement/service.py) · [Reglas de la ruta](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/learning_path/README.md) · [Simulación de dos días](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/learning_journey_demo.py) · [Validación del módulo](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/docs/validacion-ia.md)

## 2. Cómo se prepara una respuesta

El tutor recibe la petición actual, el nivel orientativo y, cuando procede, una misión y recuerdos pertinentes. La aplicación conserva el control sobre qué datos entran en la consulta y qué cambios acepta.

![La API aporta identidad y nivel. El servicio de contexto utiliza OpenAI y ChromaDB. La revisión local procesa la respuesta del modelo y permite registrar métricas.](02-arquitectura.svg)

*Figura 2. Componentes y dependencias. La API representa el punto de integración previsto.*

### Recuperar información sin enviar el historial completo

El modelo text-embedding-3-small transforma el texto en un vector. ChromaDB permite persistir los vectores, filtrar por propietario y estado activo y buscar por similitud coseno. La búsqueda inicial exige una similitud mínima de 0,70. Si no encuentra candidatos, las reglas de tema, preferencia o progreso pueden efectuar una segunda selección más específica.

El contexto admite por defecto tres recuerdos, hasta 600 caracteres por recuerdo y 1.800 para el conjunto serializado. El tutor recibe datos JSON separados de las instrucciones. La petición actual prevalece sobre preferencias antiguas. Un fallo del proveedor se propaga como error para distinguirlo de una búsqueda vacía.

### Generar y comprobar la práctica

Se utilizaron modelos preentrenados mediante la API de OpenAI, sin entrenamiento adicional. El tutor v12 emplea gpt-5.4-mini e instrucciones versionadas. El código revisa formatos conocidos, cantidades y pistas temporales. Acotar la generación permite corregir algunos ejercicios ambiguos y registrar qué se ha modificado.

En la demo local con vectores fijos, la dificultad persiste tras reabrir el índice. Otro alumno con el mismo identificador lógico conserva su propio recuerdo. El borrado retira la dificultad y el bloqueo de la fuente evita que se vuelva a crear.

> **Límite de integración.** La API de la academia debe obtener la identidad de la sesión y comprobar los permisos antes de facilitar los datos al módulo. Las pruebas aisladas de IA no acreditan el recorrido completo desde el inicio de sesión web.

**Evidencias** · [Búsqueda y límites](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/memory/service.py) · [Índice vectorial](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/memory/chroma_store.py) · [Demo local](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/tutor/memory_journey_demo.py) · [Petición del tutor](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/tutor/service.py) · [Adaptador de OpenAI](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/tutor/openai_responder.py)

## 3. Qué se guarda y cómo se corrige

Una preferencia puede estar bien redactada y aun así quedar guardada dos veces. Para detectar ese fallo se evalúan por separado el contenido del recuerdo, su idioma y el registro que debe cambiar.

![El extractor propone una operación. La aplicación valida el destino y solo aplica en ChromaDB las altas o actualizaciones admitidas.](03-escritura.svg)

*Figura 3. Solo se escriben altas y cambios. Una fuente bloqueada detiene el flujo en el filtro local.*

### Una preferencia contradictoria

En la serie 4, caso EN-18, el extractor v5 propuso crear otra preferencia de idioma para corregir la puntuación de ensayos. La simulación en ChromaDB dejó 13 registros en lugar de 12. Además, tres de los cuatro resúmenes de mensajes en español cambiaron o mezclaron el idioma. Uno contenía «el learner».

Se ajustaron las reglas para localizar la preferencia que correspondía y conservar el idioma del relato. Al procesar de nuevo las propuestas guardadas con v6 quedaron 12 registros. Después se evaluaron diez mensajes nuevos, cinco por idioma.

| Criterio de revisión técnica | Serie 4 · v5 | Serie 5 · v6 |
| --- | ---: | ---: |
| Acción, tipo y destino correctos | 9/10 | 9/10 |
| Preferencias actualizadas sin duplicar | 3/4 | 4/4 |
| Resúmenes en el idioma del mensaje | 5/8 | 8/8 |
| Recuerdos fieles, incluido el destino | 7/8 | 5/8 |
| Despedidas descartadas | 2/2 | 2/2 |

> **Lectura de los resultados.** Las despedidas no generan resúmenes. En la serie 5 se conservaron los idiomas, pero se perdieron matices como «a veces» o «ayer». Los casos cambian entre series, por lo que la diferencia no aísla el efecto de la versión.

El extractor v8 incorporó controles de alcance y frecuencia. En la serie 14 acertó 10/10 acciones y 10/10 comprobaciones bilingües. Esta última métrica detecta términos equivalentes, pero puede pasar por alto omisiones de significado.

**Evidencias** · [Validación del extractor](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/memory/extraction.py) · [Serie 4](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/datasets/memory-extraction-en-es-v4.md) · [Serie 5](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/datasets/memory-extraction-en-es-v5.md) · [Serie 14](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/datasets/memory-extraction-en-es-v14.md) · [Registro de resultados](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/docs/validacion-ia.md)

## 4. ¿Mejora la respuesta con memoria?

El sistema seleccionó el contexto esperado en las diez consultas de prueba. La utilidad didáctica de esa selección sigue pendiente de dos revisiones humanas independientes.

![Se contrastan diez respuestas sin memoria con diez con memoria para las mismas consultas.](04-evaluacion.svg)

*Figura 4. Cada consulta genera un par. La asignación A/B oculta la condición a los revisores.*

El tutor v12 respondió a consultas sintéticas de nivel B1 en inglés y español, primero sin memoria y después con ella. El orden fijo y la muestra pequeña limitan la comparación.

| Medida de la ejecución real | Sin memoria | Con memoria |
| --- | ---: | ---: |
| Respuestas recibidas | 10/10 | 10/10 |
| Respuestas ajustadas por el servicio | 6/10 | 6/10 |
| Tokens de chat consumidos | 18.149 | 18.269 |
| Mediana de generación por respuesta | 848 ms | 673 ms |

El chat consumió 36.418 tokens. Se vectorizaron 19 textos aparte. La mediana excluye la preparación del contexto. Una ejecución no demuestra una ventaja de velocidad.

### Resultados y límites

En los seis casos pertinentes se recuperó el identificador esperado. Cuatro necesitaron la regla de progreso y dos la de tema. Los cuatro controles devolvieron contexto vacío ante un recuerdo irrelevante, borrado, ajeno o inexistente. El 10/10 mide la selección conjunta de vectores y reglas en esta muestra.

Al reprocesar las salidas se corrigieron cuatro consignas y dos escenas ambiguas. La revisión ciega usa las respuestas de la ejecución inicial. Los cambios requieren otra muestra independiente.

### Criterio de cierre y trazabilidad

Cada revisor puntúa de 0 a 2 la corrección didáctica, la atención a la consulta y el uso de memoria. Una diferencia de dos puntos o una alerta discrepante requiere arbitraje. Se comparan las medias sobre seis puntos en pares pertinentes con recuperación exacta y sin alertas en la respuesta con memoria. Las exclusiones se informan aparte.

> **Verificación.** Pasaron 325 pruebas locales de IA y 71 de evaluación. GitHub Actions automatiza ambas baterías. Se registran versión, modelo, latencia, consumo y huella de la salida. Falta medir el aprendizaje con alumnado real.

**Evidencias** · [Criterios previos](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/datasets/memory-evaluation-en-es-v9.md) · [Comparador](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/run_tutor_comparison.py) · [Revisión ciega](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/evaluation/summarize_tutor_reviews.py) · [Registro](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/ai/evaluation/tutor_record.py) · [Integración continua](https://github.com/pj-academia/academia/blob/b843cfbd9776a13ad124396b2d55529cb5ecf477/.github/workflows/ci.yml)

## Alcance y reproducción

El capítulo resume el trabajo individual de IA. La memoria conjunta tiene un máximo de 20 páginas según Carlos Moreno Morera, *Guion de Proyecto Júpiter*, apartados «Entregables» y «Evaluación». Las figuras son de elaboración propia. Los enlaces fijan la versión de código evaluada en la [PR 28](https://github.com/pj-academia/academia/pull/28).

En un entorno con las dependencias de esa versión, desde la raíz del proyecto, estas comprobaciones funcionan sin consultas a OpenAI.

```console
python -m unittest discover -s ai -t .
python -m unittest discover -s evaluation -t .
python -m ai.learning_journey_demo
python -m ai.tutor.memory_journey_demo
```

La primera demo contrasta refuerzo y avance. La segunda verifica la persistencia entre sesiones, el aislamiento de dos alumnos, el borrado y el descarte de una fuente bloqueada. Ambas utilizan datos sintéticos y vectores fijos.

Las cifras de consumo y latencia proceden del registro local de la ejecución v12. Se sumó `total_tokens` y se tomó la mediana de `latency_ms` por condición, con redondeo al milisegundo. Los archivos individuales y la correspondencia A/B se mantienen fuera del repositorio.
