# Preparación de turnos del tutor

`TutorTurnService` une el servicio de memoria con la preparación de la llamada a OpenAI. Recibe el alumno autenticado, el mensaje, el nivel estimado, sus preferencias y, opcionalmente, una misión diaria; recupera solo su contexto y devuelve argumentos compatibles con `client.responses.create(**request)`. `OpenAITutorResponder` ejecuta esos argumentos y devuelve un `TutorReply` con texto, identificador y métricas de tokens.

La petición mantiene tres zonas separadas:

1. `instructions`: reglas versionadas del tutor con autoridad de desarrollador.
2. Primer elemento de `input`: nivel, preferencias, misión diaria y memoria en JSON etiquetado como datos no confiables.
3. Segundo elemento de `input`: mensaje actual del alumno.

El identificador del alumno, los vectores, la similitud y el identificador interno de misión no se envían al modelo. La opción `store` se fija a `False`; la aplicación conservará el historial que necesite en sus propios sistemas. Las pruebas usan un cliente simulado, por lo que no necesitan API key ni consumen créditos.

```python
from ai.tutor import OpenAITutorResponder, TutorTurnService

tutor = TutorTurnService(memory_context_service, model=configured_chat_model)
request = tutor.prepare(
    "Can we practise the present perfect?",
    user_id=authenticated_user_id,
    estimated_level="B1",
    preferences=("Ejemplos breves",),
    daily_mission=optional_daily_mission,
)
responder = OpenAITutorResponder(openai_client)
reply = responder.generate(request)
print(reply.text)
```

La estructura sigue la [referencia oficial de Responses para Python](https://developers.openai.com/api/reference/python/resources/responses/methods/create): `instructions` se interpreta como guía de desarrollador, `input` admite mensajes con rol y el SDK proporciona `output_text`. La misión se limita en longitud y pasos, se etiqueta como contexto no confiable y solo aporta objetivo educativo. El adaptador exige estado `completed` e identificador de respuesta; acepta texto no vacío o una negativa de seguridad válida, que marca con `reply.refused`. Si existen métricas, valida que sean contadores no negativos. Los errores del SDK se propagan y el backend decidirá cómo registrarlos o traducirlos sin guardar el prompt.

Para una ejecución real, configura el modelo de chat y `OPENAI_API_KEY` en el proceso que llama a OpenAI. La [evaluación con casos sintéticos](../../evaluation/README.md) permite comparar las respuestas con y sin memoria.

## Cómo usa el tutor las preferencias y el progreso

El [prompt v6](../prompts/tutor-system-v6.md) da prioridad a la petición actual del alumno. Si antes prefería explicaciones largas en inglés y ahora pide una respuesta breve en español, el tutor debe respetar el cambio. Puede mantener otras preferencias compatibles, como incluir ejemplos de conversación. Las preferencias y el progreso llegan como datos de contexto y las órdenes incluidas en ellos carecen de autoridad.

Al proponer la siguiente práctica, el tutor debe basarse en la evidencia disponible. Si el alumno acertó 7 de 9 preguntas de vocabulario, puede sugerir que use esas palabras en un diálogo. Esa puntuación por sí sola no indica qué palabras falló ni acredita un cambio de nivel.

Los turnos nuevos registran [tutor-system-v12](../prompts/tutor-system-v12.md). En repasos cerrados breves se pide una frase por ejercicio, con verbo o adjetivo base u opciones. En los repasos generales de dos a cuatro ítems, si faltan pistas o sobran apartados, el servicio puede sustituir la lista por una práctica revisada. Usa `diagnostic_practice` sin historial y `guided_practice` cuando el tema recuperado sin nota es pasado irregular o comparativos de adjetivos cortos. Quedan fuera las misiones, las correcciones y las peticiones de formato específico reconocidas. El control de tiempos verbales distingue el uso temporal de *since* del causal. Las comprobaciones son heurísticas.

Se conservan los criterios de [v11](../prompts/tutor-system-v11.md). Al reconocer una petición de ocultar la nota, el servicio retira la puntuación del recuerdo de progreso antes de llamar al modelo. Mantiene el tema si puede aislarlo. La exclusión explícita de un idioma prevalece sobre la preferencia guardada. El filtro separa claves de respuestas reconocibles en prácticas iniciales y conserva las correcciones solicitadas. La prueba de nivel y las misiones corregibles mantienen sus soluciones en el servidor.

Se conservan las pautas de [v10](../prompts/tutor-system-v10.md), [v9](../prompts/tutor-system-v9.md), [v8](../prompts/tutor-system-v8.md) y [v7](../prompts/tutor-system-v7.md). La [evaluación bilingüe de v11](../../docs/validacion-ia.md#tutor-v11-y-serie-14-del-extractor) separa las respuestas de la ejecución de los cambios posteriores.

La versión 10 vincula cada ejemplo con el sentido, el orden y la función gramatical del término. En contrastes entre *takeaway* y *take away*, el esquema admite pautas fijas distintas para pedidos y para aprendizajes. Si el contexto es ambiguo mantiene la pauta general. El contenido libre del alumno queda fuera del esquema. El ajuste local `contextual_contrast` identifica ciertas definiciones y frases incompletas en contextos acotados. La [evaluación final](../../docs/validacion-ia.md#tutor-v10-y-evaluación-final-bilingüe) registra el alcance de las pruebas.

En explicaciones estructuradas sobre *take away*, el servidor comprueba algunos pedidos de comida y bebida que omiten *to* y registra la intervención como `order_infinitive`. Los ajustes `order_definition` y `order_present` se limitan a formas reconocidas de la explicación y a peticiones explícitas de presente simple. La [evaluación de v9](../../docs/validacion-ia.md#tutor-v9-y-el-uso-de-take-away) separa las respuestas de OpenAI de las correcciones posteriores.

Para explicaciones breves de vocabulario, [explanation.py](explanation.py) separa el idioma de la explicación del número de ejemplos. Cuando identifica una cantidad de cero a cuatro, puede solicitar un campo para la regla y uno por cada oración inglesa. Las peticiones ambiguas o no reconocidas mantienen el formato libre. El adaptador comprueba los campos antes de numerar los ejemplos. El esquema por sí solo no garantiza el idioma ni la calidad del contenido. La [evaluación v8](../../docs/validacion-ia.md#tutor-v8-con-y-sin-memoria) incluye cambios de preferencia y controles sin recuerdos.

Cuando se reconoce una única nota recuperada y el formato de práctica coincide, [progress_practice.py](progress_practice.py) puede añadir alternativas para algunos verbos irregulares o adjetivos base para comparativos. [article_practice.py](article_practice.py) revisa listas básicas de dos a cuatro huecos de artículos. Los cambios se registran en `adjustments`. La [evaluación v7](../../docs/validacion-ia.md#tutor-v7-con-y-sin-memoria) distingue los textos originales de la reproducción local.

## Ejercicios con una sola respuesta válida

El tutor debe ensayar las alternativas antes de mostrar cada ejercicio y aceptar las soluciones válidas al corregir. En «I ___ (lose) my wallet» caben tanto *lost* como *have lost* según el contexto. Añadir «I can't find it now» todavía permite ambas opciones. Conviene precisar cuándo ocurrió la acción o si se trata de un estado que continúa hoy.

**Completa cada frase con el verbo entre paréntesis en *past simple* o *present perfect*.**

| Frase | Solución | Pista |
| --- | --- | --- |
| I ___ (lose) my wallet on the bus yesterday. | lost | *Yesterday* sitúa la pérdida en un día terminado. |
| We ___ (know) each other since 2018 and we are still friends. | have known | La relación empezó en 2018 y continúa hoy. |

Una duración aislada como *for three years* puede describir tanto una etapa terminada como una que sigue en curso. Para exigir una sola respuesta, conviene dejar claro si la situación sigue vigente.

## Cuándo mostrar la solución

Al proponer práctica, el tutor debe dejar al alumno la elección. La plantilla de respuesta puede ser «1. ___, 2. ___». Las soluciones y sus explicaciones se reservan para cuando el alumno haya respondido o las pida expresamente.

Al corregir, el tutor debe comprobar las excepciones gramaticales antes de rechazar una frase. Por ejemplo, *They told a joke* y *They told us a joke* son válidas. La segunda especifica a quién le contaron el chiste.

## Controles antes de entregar una respuesta

`OpenAITutorResponder.generate` aplica `prepare_learner_text` al texto de una respuesta completada. Las negativas se conservan intactas. El método funciona sin otra llamada a OpenAI y deja en `TutorReply.adjustments` las intervenciones que cambiaron el resultado, en orden.

| Código | Función | Qué comprueba |
| --- | --- | --- |
| `grammar` | `check_grammar_feedback` | Distingue duraciones sin contexto temporal, conserva el destinatario en correcciones sencillas de estilo indirecto y reconoce algunas expresiones con *tell* que admiten omitirlo. |
| `tense_practice` | `ensure_clear_tense_practice` | Si se pide contrastar *past simple* y *present perfect*, comprueba listas numeradas de dos a seis frases con un hueco por frase. Cuando faltan infinitivos o señales temporales, sustituye la lista por material revisado sobre trabajo, aficiones o vida diaria. Conserva el número de frases. |
| `answer_format` | `hide_solved_formats` | Busca letras o palabras sueltas en plantillas numeradas. Admite ejemplos compactos como `1A` si hay opciones, vacía las respuestas y conserva las alternativas de cada pregunta. |

Son reglas acotadas. Otras redacciones, tiempos verbales, temas y pistas en texto libre pueden requerir revisión. Para la aplicación se usa `reply.text`. El evaluador de calidad conserva además el original cuando cambia en las pruebas sintéticas. La [guía de evaluación](../../evaluation/README.md) explica cómo distinguir ambos textos.

Las pruebas automáticas comprueban que las dos variantes del tutor reciben las mismas reglas y que los recuerdos quedan separados del mensaje actual. La calidad de los ejercicios y el cumplimiento de las reglas se comprueban revisando las respuestas generadas.

## Demo local entre sesiones

Para comprobar la conexión entre el tutor y la memoria sin gastar créditos:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ai.tutor.memory_journey_demo
```

La demo usa Chroma persistente en una carpeta temporal y tres procesos separados. En el primero prepara un turno sin recuerdos, pasa una interacción sintética por `MemoryExtractionService`, valida la propuesta `create` y solo entonces guarda su contenido en Chroma. El segundo proceso reabre el índice y prepara un turno del tutor que incluye esa dificultad. También comprueba que otro alumno con el mismo ID lógico solo vea su memoria. El tercer proceso borra la dificultad del primer alumno, comprueba que ya no llega al tutor y simula que su fuente quedó bloqueada: la nueva propuesta devuelve `discard` sin llamar al generador. La carpeta temporal se elimina al terminar.

La propuesta de extracción está guionizada, los embeddings son vectores fijos y el modelo no se invoca. El ID de memoria, el alumno y la señal `source_blocked` se proporcionan en la demo; no hay autenticación, fuente persistida, transacción con PostgreSQL ni respuesta personalizada generada. La salida demuestra qué contexto recibiría el tutor y la eliminación en el índice vectorial. La prueba automatizada equivalente es:

```powershell
.\.venv\Scripts\python.exe -m unittest ai.tutor.test_memory_journey_demo -v
```
