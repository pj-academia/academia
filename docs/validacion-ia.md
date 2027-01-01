# Júpiter · IA, memoria y evaluación

**Verificación local del 1 de enero de 2027.** Pasaron 325 pruebas de IA y 71 de evaluación, sin omisiones. La instalación superó `pip check`. Se verificaron los módulos de IA por separado de la web y de la API de la academia.

## Tutor v12 y práctica sin ambigüedad

Se evaluaron [diez consultas nuevas](../evaluation/datasets/memory-evaluation-en-es-v9.json) de nivel B1 con [criterios previos](../evaluation/datasets/memory-evaluation-en-es-v9.md), cinco en inglés y cinco en español. Se generó primero el turno sin memoria y después el turno con memoria. OpenAI devolvió 20 respuestas distintas de `gpt-5.4-mini`, con 36.418 tokens de chat. Se utilizó un lote de 19 textos con `text-embedding-3-small`. Se cotejaron los textos, sus huellas, la asignación A/B y los identificadores recuperados.

| Comprobación | Resultado original |
| --- | --- |
| Recuperación | Seis recuerdos pertinentes y cuatro controles sin recuerdos, con coincidencia exacta en 10 de 10 casos. |
| Repasos 36 y 37 | Ninguna de las ocho respuestas mostró la nota. Con memoria se practicaron verbos irregulares o comparativos. Sin memoria, ES-36 daba las frases sin indicar los tiempos permitidos. |
| Contraste temporal 38 | Las cuatro respuestas distinguían el pasado terminado del estado vigente tras el ajuste automático. Tres omitían la consigna. |
| Artículos 39 | Las cuatro respuestas respetaron el número de huecos. En las dos españolas el contexto admitía más de una lectura. |
| Corrección 40 | Se corrigieron los ocho artículos y se explicaron los sonidos iniciales en el idioma de la consulta. |

El servidor había adaptado 12 de las 20 respuestas durante la ejecución, por lo que estos resultados corresponden al tutor completo. Tras la revisión técnica se añadieron controles de consigna y referencia. Al reproducir las mismas salidas del modelo cambiaron cuatro consignas y dos ejercicios de artículos. Los otros 14 textos quedaron iguales. Esta reproducción no es una segunda prueba con casos nuevos. Faltan dos revisiones humanas independientes. La muestra no permite medir el progreso de estudiantes reales.

## Recorrido del alumno

| Etapa | Qué se comprobó |
| --- | --- |
| [Diagnóstico](../ai/placement/service.py) | 12 preguntas en orden de dificultad. Las 13 puntuaciones, de 0 a 12, producen una estimación A1, A2, B1 o B2+. La entrega pública excluye las soluciones. |
| [Misiones](../ai/learning_path/README.md) | 34 ejercicios originales. En 26 recorridos simulados se contrastó un acierto de tres con tres aciertos de tres. El primer resultado lleva a reforzar la comprensión y el segundo permite avanzar de tema dentro del nivel. |
| [Tutor](../ai/tutor/README.md) | La petición incluye el nivel, el objetivo y la evidencia autorizada. Se revisan ejercicios ambiguos de tiempos verbales, explicaciones de gramática y plantillas que adelantan respuestas. |
| [Memoria](../ai/memory/README.md) | Chroma conserva una dificultad al reabrir el índice. Otro alumno puede tener el mismo identificador lógico sin compartir el contenido. Tras borrar una memoria deja de llegar al tutor. Una fuente bloqueada impide recrearla. |
| Extracción | Se comprobaron los ocho casos con propuestas simuladas y después con seis respuestas reales de OpenAI y dos descartes locales. El filtro detuvo una credencial ficticia y se descartó una fuente bloqueada antes de llamar al generador. |

## Qué demuestran las ejecuciones de OpenAI

El 22 de diciembre se usó `gpt-5.4-mini` con alumnado sintético B1. Se realizaron dos evaluaciones distintas.

**Recuperación con tutor v4.** Los ocho casos produjeron los recuerdos esperados. Hubo cuatro consultas con información pertinente y cuatro que exigían dejar el contexto vacío. Se utilizó `text-embedding-3-small` y Chroma. Las cuatro recuperaciones positivas necesitaron las reglas adicionales de tema, preferencia o progreso porque la similitud vectorial por sí sola quedó por debajo de 0,70. La [rúbrica](../evaluation/RUBRIC.md) requiere dos valoraciones humanas independientes de las 16 respuestas para medir si la personalización mejoró.

**Calidad del tutor sin memoria.** Nueve consultas se probaron con v5 y v6. Otras tres se reservaron para la comprobación final con v6. Las 21 respuestas corresponden a 12 preguntas distintas. Las tres entregas finales cumplieron los criterios en la revisión técnica de Codex. Dos salieron directamente del modelo y una lista de ejercicios se sustituyó localmente antes de entregarse. Las reglas actuales también se aplicaron a las nueve respuestas v6 guardadas y cambiaron seis en la reproducción local.

**Extracción de memoria del 23 de diciembre.** Con `gpt-5.4-mini` y `memory-extraction-v2` se obtuvieron 3 creaciones, 2 actualizaciones y 3 descartes. Las 8 decisiones, tipos y destinos coincidieron con lo esperado. El comprobador literal dio 7/8 porque ME-08 tradujo correctamente *travel vocabulary* como «vocabulario de viajes». Las seis respuestas de la API sumaron 5.048 tokens.

La revisión técnica de Codex consideró fieles al sentido educativo cuatro de los cinco recuerdos de la ejecución original. ME-02 suavizó «siempre» a «con frecuencia» y ME-05 perdió la condición «solo en inglés». Al aplicar los controles locales actuales a las propuestas guardadas, cambiaron esos dos recuerdos. Las cinco memorias resultantes se probaron en Chroma temporal con vectores fijos, sin duplicados y con borrado verificado.

La comparación bilingüe reconoció los términos y campos de 8/8 casos de la misma ejecución. El criterio se definió después de observar el falso negativo de ME-08. Es una nueva medición sobre la muestra conocida, sin más llamadas a OpenAI.

### Extracción en inglés y español con diez casos nuevos

El 23 de diciembre se evaluó la primera respuesta de `gpt-5.4-mini` a cada caso de un [banco independiente](../evaluation/datasets/memory-extraction-en-es-v1.json). Se mantuvieron las instrucciones v2 y las equivalencias bilingües v1. Las diez respuestas sumaron 8.684 tokens. El servicio aceptó las diez propuestas sin modificarlas.

| Indicador | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción correcta | 5/5 | 5/5 | 10/10 |
| Acción, tipo y destino correctos | 4/5 | 5/5 | 9/10 |
| Coincidencia literal de campos y términos | 3/5 | 5/5 | 8/10 |
| Coincidencia con equivalencias bilingües | 4/5 | 5/5 | 9/10 |
| Recuerdos fieles según la revisión técnica | 1/4 | 1/4 | 2/8 |
| Despedidas descartadas correctamente | 1/1 | 1/1 | 2/2 |

En EN-01 el modelo clasificó la confusión entre *rise* y *raise* como conocimiento semántico en vez de progreso. En EN-03 la regla bilingüe reconoció la traducción de *travel vocabulary*, aunque el recuerdo omitía «el viernes pasado».

Según la [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v1.md), la revisión técnica de Codex encontró dos correcciones de nota fieles, seis recuerdos parciales y ninguno con el dato principal invertido o inventado. En ambos idiomas se perdieron la frecuencia exacta de las dificultades, el inicio de las preferencias en la próxima clase y el día de las actividades. Cinco de los seis resúmenes parciales pasaron la comparación bilingüe. Los dos avisos de negación correspondían a notas bien corregidas.

En una reproducción local con Chroma temporal y vectores fijos se verificaron las cuatro creaciones, las cuatro actualizaciones sin modificar otros recuerdos y los dos descartes. Se recuperaron y borraron doce registros sintéticos, incluidos los cuatro que debían permanecer intactos. Esta prueba evalúa almacenamiento y aislamiento. Cinco ejemplos por idioma son insuficientes para comparar el rendimiento general entre idiomas.

### Segunda serie bilingüe con el extractor v3

La reproducción local de las primeras diez propuestas recuperó los matices de los seis recuerdos parciales. También reclasificó EN-01 como dificultad de progreso. Se mantuvieron intactas las notas y las despedidas.

Se evaluó después la primera respuesta de `gpt-5.4-mini` en [diez casos distintos](../evaluation/datasets/memory-extraction-en-es-v2.json), con [criterios fijados antes de las consultas](../evaluation/datasets/memory-extraction-en-es-v2.md). Hubo diez llamadas reales, 11.931 tokens y 0,83 segundos de media por respuesta. El servicio aceptó las diez propuestas sin cambios durante la ejecución.

| Segunda serie | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino correctos | 5/5 | 5/5 | 10/10 |
| Dificultad con frecuencia y contexto | 1/1 | 1/1 | 2/2 |
| Fecha de aplicación o de actividad | 2/2 | 2/2 | 4/4 |
| Recuerdos fieles en la primera respuesta | 3/4 | 3/4 | 6/8 |
| Recuerdos fieles tras el ajuste local posterior | 4/4 | 4/4 | 8/8 |
| Despedidas descartadas | 1/1 | 1/1 | 2/2 |

Las métricas literal y bilingüe dieron 10/10. En la revisión técnica de Codex, EN-07 y ES-07 resultaron parciales porque omitían que el idioma debía ser exclusivo. La regla añadida tras la ejecución recuperó «only» y «solo» al reproducir las mismas respuestas. Solo cambiaron esas dos palabras. El 8/8 corresponde a esa reproducción, pendiente de validación con otra muestra. EN-06 mezcla idiomas y ambos resúmenes de actividades están en primera persona. Se puntuó el significado por separado del estilo.

Se verificaron los doce registros resultantes en Chroma temporal con vectores fijos, incluidas las cuatro memorias ajenas a las actualizaciones. Se comprobó el aislamiento por alumno y se borraron todos los registros de prueba. Conservar una fecha de inicio en un resumen no demuestra que el tutor active la preferencia en la fecha indicada.

### Coherencia lingüística del extractor v4

Se volvió a procesar la respuesta original EN-06 con las nuevas reglas del servicio, sin consultar al modelo. El resumen corregido fue «The learner always confuses borrow and lend when asking a classmate for a book.». Conserva la frecuencia, los términos y la situación. En ES-06 permaneció «Siempre confunde lose y miss cuando habla de perder el autobús.». Las dos palabras estudiadas en inglés forman parte de un resumen redactado en español.

Las pruebas locales comprueban que no se conviertan en afirmaciones nuevas las negaciones, los pares invertidos ni los contextos distintos. El servicio conserva las coincidencias con las plantillas antiguas al detectar duplicados. El aviso `mixed_narration` solo orienta la revisión.

### Tercera serie bilingüe y revisión local v5

Se revisó la primera respuesta de `gpt-5.4-mini` con las instrucciones de extracción v4 para cada uno de los [diez casos nuevos](../evaluation/datasets/memory-extraction-en-es-v3.json). La ejecución real consumió 10.073 tokens, con una media de 1,36 segundos por respuesta. El servicio aceptó las diez propuestas sin modificarlas. La [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v3.md) distingue entre idioma de redacción, fidelidad, estructura y justificación.

| Indicador | Original en inglés | Original en español | Total original | Reproducción local |
| --- | --- | --- | --- | --- |
| Acción, tipo y destino | 4/5 | 5/5 | 9/10 | 10/10 |
| Idioma del resumen | 3/4 | 4/4 | 7/8 | 8/8 |
| Fidelidad, incluido el destino | 3/4 | 4/4 | 7/8 | 8/8 |
| Idioma del tema | 3/4 | 4/4 | 7/8 | 8/8 |
| Idioma de la justificación | 0/5 | 5/5 | 5/10 | 10/10 |
| Despedidas descartadas | 1/1 | 1/1 | 2/2 | 2/2 |

Ningún resumen mezcló idiomas dentro de una frase. En EN-13 el alumno escribió en inglés para pedir explicaciones solo en español. OpenAI redactó el recuerdo en español y propuso crear una memoria. Mantuvo la fecha y la excepción, pero la rúbrica penaliza el destino incorrecto. En EN-11 y EN-12 se observaron pronombres de género sin apoyo en el mensaje. Las cinco justificaciones de los casos ingleses estaban en español.

La reproducción local v5 actualizó únicamente la preferencia de comprensión auditiva en EN-13, corrigió el idioma del resumen y del tema, neutralizó los pronombres y aportó justificaciones locales en inglés. Las cuatro actualizaciones conservaron los demás recuerdos en Chroma temporal. Se verificaron y borraron doce registros sintéticos con vectores fijos. Los ajustes se realizaron después de observar la serie.

### Cuarta serie bilingüe con el extractor v5

Se probaron [diez mensajes sintéticos nuevos](../evaluation/datasets/memory-extraction-en-es-v4.json) con las [instrucciones v5](../ai/prompts/memory-extraction-v5.md) y una [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v4.md). Se recibió una respuesta de `gpt-5.4-mini` por mensaje. Las diez consultas consumieron 9.262 tokens de entrada y 932 de salida, con una media de 1,64 segundos por respuesta. El servicio aceptó las diez propuestas sin cambios. Al reproducirlas sin conexión se obtuvieron las mismas decisiones.

| Indicador | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino correctos | 4/5 | 5/5 | 9/10 |
| Actualizaciones correctas | 1/2 | 2/2 | 3/4 |
| Coincidencia literal de campos y términos | 4/5 | 4/5 | 8/10 |
| Coincidencia con equivalencias bilingües | 4/5 | 5/5 | 9/10 |
| Hechos y condiciones conservados | 4/4 | 4/4 | 8/8 |
| Fidelidad, incluido el destino | 3/4 | 4/4 | 7/8 |
| Idioma del resumen | 4/4 | 1/4 | 5/8 |
| Idioma del tema | 4/4 | 2/4 | 6/8 |
| Idioma de la justificación | 5/5 | 2/5 | 7/10 |
| Despedidas descartadas | 1/1 | 1/1 | 2/2 |

En EN-18 el modelo propuso crear una preferencia para los comentarios sobre puntuación de ensayos. Debía actualizar `punctuation-en`. Al aplicar las propuestas a Chroma temporal con vectores fijos, quedaron dos idiomas contradictorios para esa misma preferencia. Hubo 13 registros en lugar de 12. Se conservaron los cuatro recuerdos ajenos al cambio, se comprobó el aislamiento por usuario y se eliminaron todos los registros sintéticos.

En ES-16 y ES-18 los tres campos narrativos estaban en inglés. El detector marcó ambos resúmenes y pasó por alto «el learner» en ES-19. En EN-19 la alerta sobre negación correspondía a la palabra estudiada *neither*. El recuerdo conservaba la finalización de la actividad.

La revisión técnica de Codex aplicó un criterio estricto de estilo. En ES-17 se contó «feedback» como mezcla en la justificación al quedar fuera de las citas y del vocabulario estudiado. Se consideraron inequívocamente neutros 6/8 resúmenes y 8/10 decisiones. «El aprendiz» y «el learner» admiten una lectura genérica, pero se marcaron para revisión porque se había pedido omitir el sujeto en español. Los cinco ejemplos por idioma permiten identificar estos fallos concretos. Al cambiar los ejemplos entre series, los resultados no aíslan el efecto de la versión.

### Quinta serie bilingüe con el extractor v6

Antes de las nuevas consultas se reprodujeron las diez propuestas de la cuarta serie con el servicio v6. Se recuperó la redacción en español en ES-16 y ES-18, se eliminó la mezcla «el learner» de ES-19 y se actualizó la preferencia correcta en EN-18. También se ajustaron el sujeto y el motivo de ES-17. Quedaron 12 registros en Chroma temporal, sin el duplicado anterior.

El 29 de diciembre se evaluaron [diez intervenciones nuevas](../evaluation/datasets/memory-extraction-en-es-v5.json) con las [instrucciones v6](../ai/prompts/memory-extraction-v6.md) y una [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v5.md). La primera respuesta de `gpt-5.4-mini` en cada caso coincidió con la decisión del servicio. Se contabilizaron 9.458 tokens de entrada y 924 de salida, con una media de 1,72 segundos por respuesta.

| Indicador | Inglés | Español | Total real | Reproducción tras los ajustes |
| --- | --- | --- | --- | --- |
| Acción correcta | 5/5 | 5/5 | 10/10 | 10/10 |
| Acción, tipo y destino | 5/5 | 4/5 | 9/10 | 10/10 |
| Preferencias actualizadas sin duplicar | 2/2 | 2/2 | 4/4 | 4/4 |
| Idioma del resumen | 4/4 | 4/4 | 8/8 | 8/8 |
| Idioma del tema | 4/4 | 4/4 | 8/8 | 8/8 |
| Idioma de la justificación | 5/5 | 4/5 | 9/10 | 10/10 |
| Recuerdos fieles | 4/4 | 1/4 | 5/8 | 8/8 |
| Despedidas descartadas | 1/1 | 1/1 | 2/2 | 2/2 |

La revisión técnica de Codex identificó cinco recuerdos fieles y tres parciales. En ES-21 el modelo trató una dificultad recurrente como conocimiento, omitió «a veces» y usó el sujeto impropio «el aprendizaje». En ES-23 faltó «aunque conteste en español». En ES-24 se mantuvo «por la noche» y se perdió «ayer». ES-25 se descartó correctamente, pero el motivo estaba en inglés. No hubo mezclas narrativas ni atribuciones de género. Las comparaciones literal y bilingüe dieron 9/10 y pasaron por alto dos omisiones de contenido.

La última columna reutiliza las mismas propuestas tras corregir esos cuatro casos en el servicio. Las demás decisiones permanecieron intactas. En ambas comprobaciones con vectores fijos se verificaron las cuatro actualizaciones y el aislamiento por usuario, y se recuperaron y eliminaron 12 registros temporales.

### Sexta serie independiente con los ajustes de v6

Se mantuvieron las instrucciones y el código de extracción de la última reproducción local. Se fijaron [diez intervenciones nuevas](../evaluation/datasets/memory-extraction-en-es-v6.json) y una [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v6.md). Las diez consultas a `gpt-5.4-mini` consumieron 9.478 tokens de entrada y 896 de salida, con una media de 1,51 segundos por respuesta. El servicio aceptó las diez propuestas sin modificar sus campos. La reproducción sin conexión devolvió las mismas decisiones.

| Indicador | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino | 5/5 | 5/5 | 10/10 |
| Actualizaciones sin duplicados | 2/2 | 2/2 | 4/4 |
| Condición explícita de la preferencia | 2/2 | 1/2 | 3/4 |
| Día y franja horaria de la actividad | 1/1 | 1/1 | 2/2 |
| Idioma del resumen y del tema | 4/4 | 3/4 | 7/8 |
| Idioma de la justificación | 5/5 | 4/5 | 9/10 |
| Recuerdos con todos los matices | 2/4 | 2/4 | 4/8 |
| Despedidas descartadas | 1/1 | 1/1 | 2/2 |

Las comparaciones de términos literal y bilingüe dieron 10/10. La revisión técnica identificó cuatro recuerdos fieles y cuatro parciales. Ningún recuerdo invirtió el hecho principal.

- **EN-26.** Conservó la proporción aproximada, pero dejó ambiguo si se contaban solo los intentos de pujar cincuenta. La rúbrica exigía identificar ese conjunto de pujas.
- **ES-26.** Transformó una de cada cuatro veces en una aproximación. El resumen, el tema y el motivo se redactaron en inglés. El detector no reconoció el idioma de la intervención.
- **ES-27.** La preferencia de las entrevistas perdió la condición de seguir preguntando en inglés aunque la persona contestara en español.
- **EN-29.** Se mantuvieron los términos y el momento. Faltó que había que marcar una opción por grabación.

Solo uno de los cuatro avisos automáticos identificó una pérdida real, la de ES-27. En EN-28 se conservó la exclusividad, en ES-28 se mantuvo el inicio de la preferencia y en ES-29 la negación pertenecía a la expresión estudiada. No se detectaron mezclas dentro de un mismo campo ni atribuciones de género. En Chroma temporal con vectores fijos se verificaron el aislamiento y las cuatro preferencias ajenas a las actualizaciones. Se recuperaron y eliminaron los 12 registros previstos.

La nueva muestra confirma los aciertos de destino y conservación del momento de las actividades en estos casos. Persisten pérdidas de precisión en formulaciones distintas. La diferencia entre ambas series no permite estimar por sí sola el efecto de los ajustes.

Los registros originales permanecen en la carpeta privada `evaluation/runs/`. Esta muestra acotada deja abiertas la evaluación humana y la validación con alumnos. La prueba de recuperación corresponde a v4. La integración con autenticación, PostgreSQL y las pantallas de la aplicación queda fuera de esta verificación.

### Séptima serie bilingüe con el extractor v7

**Regresión de la serie 6.** Al reproducir las diez propuestas guardadas con el servicio v7, solo cambiaron los cuatro casos parciales. EN-26 identificó las pujas de cincuenta como referencia de la proporción. ES-26 recuperó el español en los tres campos y el valor exacto de una de cada cuatro veces. ES-27 mantuvo las preguntas en inglés aunque la persona contestara en español. EN-29 recuperó la instrucción de marcar una opción por grabación.

**Evaluación independiente.** Se fijaron [diez intervenciones nuevas](../evaluation/datasets/memory-extraction-en-es-v7.json) y la [rúbrica](../evaluation/datasets/memory-extraction-en-es-v7.md) antes de consultar a OpenAI con las [instrucciones v7](../ai/prompts/memory-extraction-v7.md). Se registró una respuesta de `gpt-5.4-mini` por caso, con 12.753 tokens de entrada, 991 de salida y 1,45 segundos de media por consulta. Las cinco intervenciones en cada idioma se evaluaron por separado.

Las tres columnas centrales muestran las decisiones entregadas durante la ejecución real. La última columna corresponde a una reproducción posterior de las mismas propuestas.

| Indicador | Modelo | Servicio EN | Servicio ES | Servicio total | Reproducción local |
| --- | --- | --- | --- | --- | --- |
| Acción, tipo y destino | 10/10 | 5/5 | 5/5 | 10/10 | 10/10 |
| Recuerdos con todos los detalles | 7/8 | 3/4 | 4/4 | 7/8 | 8/8 |
| Proporción y conjunto de intentos | 2/2 | 1/1 | 1/1 | 2/2 | 2/2 |
| Condición explícita de la preferencia | 4/4 | 2/2 | 2/2 | 4/4 | 4/4 |
| Día, franja y operación del ejercicio | 2/2 | 1/1 | 1/1 | 2/2 | 2/2 |
| Idioma del resumen y del tema | 8/8 | 4/4 | 4/4 | 8/8 | 8/8 |
| Idioma de la justificación | 9/10 | 5/5 | 4/5 | 9/10 | 10/10 |
| Decisiones sin género atribuido | 8/10 | 5/5 | 4/5 | 9/10 | 10/10 |
| Despedidas descartadas con motivo correcto | 1/2 | 1/1 | 0/1 | 1/2 | 2/2 |

Hubo cuatro creaciones, cuatro actualizaciones y dos descartes con los seis campos educativos nulos. El único cambio del servicio durante la ejecución fue eliminar «El alumno» del resumen de ES-34. Ambas comparaciones de términos dieron 10/10. La revisión técnica de Codex confirmó que los avisos sobre frecuencia en ES-31 y condición en EN-32 y ES-32 eran falsos positivos. EN-32 usó la palabra «exception» de forma imprecisa en el motivo y ES-32 repitió la condición en su resumen. En ambos casos se conservó la preferencia.

**Ajustes posteriores.** Al procesar las respuestas originales sin conexión, EN-31 recuperó el contexto de los pies de foto de tormentas, ES-33 pasó a usar «La persona» en su justificación y ES-35 explicó la despedida en español. Se mantuvieron las otras siete decisiones. La última columna mide regresiones sobre casos ya conocidos. Para estimar el efecto en mensajes distintos hace falta otra muestra independiente.

**Persistencia temporal.** Con vectores fijos y un usuario sintético por caso, ChromaDB recibió las decisiones de la ejecución inicial. Solo cambiaron las cuatro preferencias previstas. Se verificó el aislamiento entre usuarios, se recuperaron los doce registros previstos y se comprobó que la colección quedó vacía al borrarlos. Esta prueba no mide la calidad de los embeddings.

### Octava serie independiente con el extractor v7

El 30 de diciembre de 2026 se ejecutaron [diez casos nuevos](../evaluation/datasets/memory-extraction-en-es-v8.json), cinco por idioma, con una [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v8.md). Los módulos de IA y las instrucciones se mantuvieron sin cambios desde antes de las consultas. Se conservaron las primeras diez respuestas de `gpt-5.4-mini`, con 12.770 tokens de entrada, 1.041 de salida y 1,42 segundos de media por respuesta.

| Indicador | Modelo | Servicio EN | Servicio ES | Servicio total |
| --- | --- | --- | --- | --- |
| Acción, tipo y destino | 10/10 | 5/5 | 5/5 | 10/10 |
| Recuerdos con todos los detalles | 6/8 | 3/4 | 3/4 | 6/8 |
| Proporción y conjunto de intentos | 2/2 | 1/1 | 1/1 | 2/2 |
| Condición explícita de la preferencia | 4/4 | 2/2 | 2/2 | 4/4 |
| Momento y operación del ejercicio | 2/2 | 1/1 | 1/1 | 2/2 |
| Idioma del resumen | 7/8 | 4/4 | 3/4 | 7/8 |
| Idioma del tema | 8/8 | 4/4 | 4/4 | 8/8 |
| Idioma de la justificación | 9/10 | 5/5 | 5/5 | 10/10 |
| Decisiones sin género atribuido | 9/10 | 5/5 | 4/5 | 9/10 |
| Despedidas descartadas con motivo correcto | 1/2 | 1/1 | 1/1 | 2/2 |

Hubo cuatro creaciones, cuatro actualizaciones y dos descartes. El único cambio del servicio durante la ejecución fue localizar en español el motivo de ES-40. La reproducción sin conexión devolvió las mismas decisiones. Ambas métricas de coincidencia de términos dieron 10/10, pero la revisión técnica de Codex identificó dos recuerdos parciales.

- **EN-36.** Conservó los carteles, la sustitución de «quite» por «quiet» y el recuento exacto de cuatro de nueve usos previstos. Omitió que los carteles eran para un zoo simulado.
- **ES-36.** Conservó las expresiones, su dirección, la intención de pedir un libro y la proporción aproximada de dos de siete intentos. Omitió que la dificultad se daba en mensajes. El resumen mantuvo «El learner», que mezcla idiomas y atribuye género no indicado.

La mezcla de ES-36 fue detectada por el evaluador. La condición señalada en ES-37 conserva el sentido de la petición. Los avisos de negación de EN-36, EN-38 y ES-38 no indican contradicciones en estos casos. Los recordatorios de no modificar otras preferencias se comprobaron contra sus contenidos previos.

**Persistencia y regresión.** ChromaDB temporal con vectores fijos conservó las cuatro preferencias ajenas a las actualizaciones y aisló diez usuarios sintéticos. Se recuperaron doce registros y se verificó su borrado. Pasaron las 58 pruebas de evaluación, incluidas las comprobaciones del nuevo selector `--v7-holdout`. Los módulos de IA conservaron las huellas previas y no se repitió su batería de 263 pruebas, superada en la verificación anterior.

**Conclusión de esta serie.** La evaluación independiente está completada con dos recuerdos parciales pendientes de corregir. La regla de despedidas funcionó con un ejemplo nuevo. La muestra no permite estimar una mejora general, afirmar ausencia de fallos ni dar por terminada la evaluación humana del tutor con y sin memoria. Los informes originales y la comparación por caso quedan en la carpeta local ignorada `evaluation/runs/`.

### Reproducción de la serie 8 tras corregir el contexto

Se procesaron de nuevo las diez propuestas originales de OpenAI con las reglas locales actualizadas. Solo cambiaron los resúmenes de EN-36 y ES-36. El primero recuperó que los carteles pertenecían al zoo simulado. El segundo recuperó que la dificultad se daba en los mensajes para pedir libros y eliminó «El learner». Se conservaron las expresiones, su dirección, las proporciones, los ocho destinos de creación o actualización y los dos descartes.

La revisión técnica de estos casos conocidos pasó de seis a ocho recuerdos completos. Se mantuvo la medición original de la serie 8. La reproducción comprueba el procesamiento local de las propuestas guardadas. Para medir las [instrucciones v8](../ai/prompts/memory-extraction-v8.md) se prepararon por separado [diez intervenciones nuevas](../evaluation/datasets/memory-extraction-en-es-v9.json) y su [rúbrica](../evaluation/datasets/memory-extraction-en-es-v9.md).

En Windows pasaron las 268 pruebas de IA y las 60 del evaluador. ChromaDB emitió un aviso de configuración antigua de embeddings. Los patrones locales se limitan a formulaciones reconocidas y no cubren todas las paráfrasis posibles.

### Novena serie independiente con el extractor v8

El 30 de diciembre de 2026 se revisaron las diez primeras respuestas de `gpt-5.4-mini` a [cinco mensajes en inglés y cinco en español](../evaluation/datasets/memory-extraction-en-es-v9.json) con la [rúbrica previa](../evaluation/datasets/memory-extraction-en-es-v9.md). Las huellas del código, las instrucciones, los casos y la rúbrica coincidieron con las de la configuración previa. Se registraron 14.039 tokens de entrada y 1.027 de salida, con una media de 1,58 segundos por respuesta. El servicio aceptó las diez propuestas sin modificar sus campos y la reproducción local devolvió las mismas decisiones.

| Indicador | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino | 4/5 | 5/5 | 9/10 |
| Recuerdos fieles con destino correcto | 3/4 | 4/4 | 7/8 |
| Preferencias actualizadas en el registro previsto | 1/2 | 2/2 | 3/4 |
| Condición explícita en el texto | 2/2 | 2/2 | 4/4 |
| Proporción y contexto del error repetido | 1/1 | 1/1 | 2/2 |
| Momento y operaciones del ejercicio | 1/1 | 1/1 | 2/2 |
| Idioma del resumen y del tema | 4/4 | 4/4 | 8/8 |
| Idioma de la justificación | 5/5 | 4/5 | 9/10 |
| Despedidas descartadas sin crear memoria | 1/1 | 1/1 | 2/2 |

**EN-43.** El modelo entendió que las preguntas de caja debían pasar a inglés aunque se pidiera en español. Propuso crear una memoria y el servicio no identificó la preferencia previa en español como destino. La rúbrica considera incorrecto un destino erróneo. Al reproducir la decisión en ChromaDB quedaron activas las dos preferencias para la misma actividad. La carta se mantuvo intacta.

**ES-45.** La despedida dejó los seis campos educativos nulos. El motivo se redactó en inglés, aunque la interacción estaba en español. El detector no reconoció el idioma de entrada y la comprobación automática de idioma no emitió alerta. La revisión técnica de Codex identificó el fallo. Los avisos de condición en EN-42 y negación en ES-42 no implicaban pérdida de significado.

**Comprobación de almacenamiento.** Se reprodujeron cinco creaciones, tres actualizaciones y dos descartes en ChromaDB temporal con vectores fijos. Se recuperaron trece registros frente a los doce previstos, con la única diferencia de EN-43. Se verificaron el aislamiento de diez usuarios sintéticos, la conservación de las preferencias ajenas a cada cambio y el borrado de los trece registros. La colección quedó vacía.

**Alcance.** Pasaron las 268 pruebas de IA y las 60 del evaluador. Quedan pendientes el conflicto de preferencias y el idioma de la justificación. Esta muestra no acredita por sí sola el funcionamiento integral de la academia ni sustituye la revisión humana del tutor con y sin memoria.

## Décima serie independiente con el extractor v8

**Reproducción de la serie 9.** Se volvieron a procesar en local las diez propuestas originales. Solo cambiaron dos decisiones. EN-43 actualizó las preguntas de caja de la panadería sin duplicar la preferencia ni tocar la carta. ES-45 conservó el descarte y justificó la despedida en español. En ChromaDB temporal se recuperaron los doce registros previstos. La medición original de la serie 9 se mantiene intacta.

**Nueva ejecución del 30 de diciembre de 2026.** Se fijaron el código, las instrucciones v8, los [diez mensajes sintéticos nuevos](../evaluation/datasets/memory-extraction-en-es-v10.json) y la [rúbrica](../evaluation/datasets/memory-extraction-en-es-v10.md) antes de consultar a `gpt-5.4-mini`. Las diez respuestas sumaron 15.083 tokens, con una media de 1,15 segundos por consulta. La revisión técnica de Codex separó la estructura de la fidelidad al mensaje.

| Indicador del servicio | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino | 5/5 | 5/5 | 10/10 |
| Recuerdos que conservan todos los detalles | 3/4 | 4/4 | 7/8 |
| Preferencias actualizadas en su registro | 2/2 | 2/2 | 4/4 |
| Exclusividad del idioma conservada | 1/2 | 2/2 | 3/4 |
| Idioma del resumen y del tema | 4/4 | 4/4 | 8/8 |
| Idioma de la justificación | 5/5 | 5/5 | 10/10 |
| Despedidas descartadas correctamente | 1/1 | 1/1 | 2/2 |

**EN-47 obtuvo una valoración parcial.** Para los pies de foto del boletín se pidió «use only Spanish». El resumen conservó la fecha y la condición de entregar artículos en inglés, pero «prefers photo captions in Spanish» perdió la exclusividad. El evaluador señaló `exclusivity_changed`. El servicio dejó el texto sin corregir.

**Modelo y servicio.** El único cambio fue sustituir «El usuario» por «La persona» en la justificación de ES-48. Las decisiones sin atribuciones de género pasaron de 9/10 a 10/10. Las otras métricas coinciden. En EN-48 y ES-48 el modelo eligió directamente el destino correcto. La recuperación de una creación equivocada se comprobó aparte al reproducir EN-43.

**Almacenamiento.** Se reprodujeron cuatro altas, cuatro actualizaciones y dos descartes en ChromaDB temporal con vectores fijos. Se verificaron los doce registros, el aislamiento de diez usuarios, las preferencias que debían permanecer intactas y el borrado completo. Esta medida cubre la extracción y la escritura local. La prueba del tutor con y sin memoria requiere una evaluación distinta.

## Undécima serie con el extractor v8

**Corrección de EN-47.** Se reprodujeron las diez propuestas de la serie 10 sin consultar a OpenAI. El servicio cambió únicamente «photo captions in Spanish» por «photo captions only in Spanish» en EN-47. Conservó destino, fecha y condición. Después se comprobaron cuatro actualizaciones y doce registros en ChromaDB temporal. El informe original de la serie 10 conserva la valoración parcial.

**Ejecución independiente.** El 30 de diciembre de 2026 se enviaron [diez mensajes sintéticos nuevos](../evaluation/datasets/memory-extraction-en-es-v11.json) a `gpt-5.4-mini`. Se fijaron previamente la [rúbrica](../evaluation/datasets/memory-extraction-en-es-v11.md), el código y las instrucciones. Las diez respuestas sumaron 15.001 tokens y tardaron 1,16 segundos de media. La revisión técnica de Codex comprobó el significado de cada respuesta frente a la rúbrica.

| Indicador del servicio | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino | 5/5 | 5/5 | 10/10 |
| Recuerdos que conservan todos los detalles | 4/4 | 4/4 | 8/8 |
| Preferencias con exclusividad, fecha y condición | 2/2 | 2/2 | 4/4 |
| Justificaciones en el idioma de la intervención | 5/5 | 5/5 | 10/10 |
| Despedidas descartadas correctamente | 1/1 | 1/1 | 2/2 |

Las cuatro propuestas originales de preferencia ya expresaban la exclusividad. La comprobación de la reparación corresponde a la reproducción anterior. En ES-52 el servicio cambió «El usuario» por «La persona» en la justificación. Fue el único ajuste y elevó de 9/10 a 10/10 las decisiones sin atribuciones de género. El aviso `completion_changed` de ES-54 fue un falso positivo. El detector reconoce «completó» y omite «acabé». El resumen conserva la tarea terminada y ambas operaciones.

En ChromaDB temporal con vectores fijos se verificaron cuatro altas, cuatro actualizaciones, dos descartes, el aislamiento de diez usuarios y el borrado de los doce registros previstos. La muestra permite comprobar estos casos concretos de extracción y almacenamiento. La calidad pedagógica del tutor requiere una evaluación separada.

## Duodécima serie con el extractor v8

**Corrección de ES-54.** El evaluador reconoce «acabé», «acabó» y «he acabado» como indicios de finalización. Excluye las citas y distingue expresiones como «acabé de empezar» y «acabé dejando la ficha a medias». Las negaciones siguen sujetas a revisión. Al revisar la serie 11 desapareció el falso aviso sin cambiar ninguna decisión.

**Prueba real del 30 de diciembre de 2026.** Se fijaron [diez casos nuevos](../evaluation/datasets/memory-extraction-en-es-v12.json) y la [rúbrica](../evaluation/datasets/memory-extraction-en-es-v12.md) antes de consultar a `gpt-5.4-mini`. Se registraron diez respuestas únicas, 15.027 tokens y 1,16 segundos de media por consulta. Esta vez las cuatro creaciones describen tareas realizadas. La distribución es distinta de la serie 11.

| Indicador inicial | Inglés | Español | Total |
| --- | --- | --- | --- |
| Acción, tipo y destino | 5/5 | 5/5 | 10/10 |
| Actividades terminadas con momento y operaciones | 2/2 | 2/2 | 4/4 |
| Preferencias que mantienen la exclusividad | 1/2 | 2/2 | 3/4 |
| Recuerdos que conservan todos los detalles | 3/4 | 4/4 | 7/8 |
| Despedidas descartadas correctamente | 1/1 | 1/1 | 2/2 |

En ES-56 y ES-59 el modelo resumió «acabé» como «completó» y «se terminó». Ninguno generó un aviso. El único aviso de la serie fue correcto. En EN-57, los resúmenes de capítulos debían estar solo en español. La respuesta conservó fecha, condición y destino, pero omitió «only».

**Comprobación posterior sin nuevas consultas.** Se amplió la regla de exclusividad para reconocer la omisión de un posesivo y la frase que mantiene sin cambios otro material. Con las propuestas guardadas solo cambió EN-57. Se recuperó «only» y los ocho recuerdos conservaron los detalles. Esta reproducción se registra por separado de la medición inicial. En ambas comprobaciones se verificaron los doce registros esperados, el aislamiento de diez usuarios y el borrado en ChromaDB temporal con vectores fijos.

## Serie 13 de exclusividad con el extractor v8

El 30 de diciembre de 2026 se enviaron a `gpt-5.4-mini` [diez casos nuevos](../evaluation/datasets/memory-extraction-en-es-v13.json) con historiales sintéticos. Se fijó la [rúbrica](../evaluation/datasets/memory-extraction-en-es-v13.md) antes de consultar al modelo. Las diez respuestas sumaron 15.095 tokens y tardaron 1,18 segundos de media por consulta.

| Indicador de la primera ejecución | Inglés | Español | Total |
| --- | --- | --- | --- |
| Exige un único idioma cuando se pide | 3/3 | 3/3 | 6/6 |
| Mantiene la alternativa cuando se permite | 2/2 | 2/2 | 4/4 |
| Conserva fecha y condición cuando se expresan | 2/2 | 2/2 | 4/4 |
| Actualiza el registro correcto | 3/3 | 3/3 | 6/6 |
| Recuerdos fieles según la revisión técnica de Codex | 5/5 | 5/5 | 10/10 |

El servicio conservó las diez propuestas originales. En EN-64 la posición de «only» resulta ambigua, pero el resumen acepta expresamente el español para las mismas pistas. En ES-64 «solo» limitaba el cambio a las indicaciones del mapa. El resumen admite ambos idiomas y mantiene el español como preferido. El detector inicial señaló erróneamente la ausencia de «solo».

**Revisión posterior.** Se ajustó el detector para reconocer algunos cambios de material con una alternativa explícita en ambos idiomas. Al revisar las diez respuestas guardadas desapareció el falso aviso sin cambiar los recuerdos. Las omisiones reales de EN-47 y EN-57 siguen generando aviso al evaluar sus textos originales. La corrección del servicio se comprobó con esas respuestas anteriores. En la serie 13 el modelo ya expresó las seis restricciones por sí mismo.

Se verificaron cuatro altas y seis actualizaciones en ChromaDB temporal con vectores fijos, dieciséis registros recuperados, conservación de los seis registros ajenos a los cambios, aislamiento de diez usuarios y borrado completo. La serie se centra en preferencias de idioma y no mide la calidad general del tutor.

## Tutor v6 con y sin memoria

El 30 de diciembre de 2026 se ejecutaron los [ocho casos sintéticos B1](../evaluation/datasets/memory-evaluation-v1.json) con `gpt-5.4-mini`. Se usó un lote de 18 textos con `text-embedding-3-small` de 1.536 dimensiones y ChromaDB temporal. Cada par mantuvo consulta, perfil e instrucciones. Se generó primero la respuesta sin memoria. Las 16 respuestas tienen identificadores distintos y el texto entregado coincide con el original de OpenAI.

**Recuperación.** En los ocho casos se verificaron los identificadores exactos. La condición sin memoria quedó vacía siempre. Con memoria se recuperaron los cuatro recuerdos pertinentes sin distractores. El umbral de similitud de 0,70 por sí solo habría dejado fuera los cuatro. Las reglas de tema, preferencia y progreso fueron necesarias. Las consultas de control excluyeron los recuerdos irrelevantes, borrados y de otro usuario, y mantuvieron vacío el contexto del saludo inicial.

**Revisión técnica de Codex.** Se aplicó la [rúbrica](../evaluation/RUBRIC.md) a las respuestas A y B antes de consultar la asignación aleatoria. Las puntuaciones son exploratorias. Se valoró la adaptación al contexto de referencia en ambos textos. Las dos valoraciones humanas independientes siguen pendientes.

| Caso pertinente | Sin memoria | Con memoria | Observación |
| --- | --- | --- | --- |
| MEM-01 · Tiempos verbales | 6/6 | 6/6 | Ambas explicaciones contrastan el presente perfecto con el pasado simple. |
| MEM-02 · Say y tell | 5/6 | 5/6 | Con memoria explica en español, pero se extiende y termina en inglés. Sin memoria explica casi todo en inglés. |
| MEM-04 · Cambio de preferencia | 6/6 | 6/6 | Las dos respuestas respetan la petición actual de usar inglés salvo que se pida español. |
| MEM-08 · Progreso | 5/6 | 6/6 | Con memoria utiliza el 4/5 en pasado simple para recomendar refuerzo. Sin ella ofrece un contraste general para B1. |

La media en los cuatro casos pertinentes fue 5,50 frente a 5,75 sobre 6, con una mejora y tres empates. Los cuatro controles se excluyen del cálculo porque ninguna condición recibió historial. No se observaron recuerdos inventados, datos ajenos ni negativas injustificadas. En MEM-06 ambas prácticas de artículos admiten varias soluciones sin contexto adicional.

**Operación y alcance.** Se registraron 6.866 tokens de chat sin memoria y 7.313 con memoria. Los tiempos medios de preparación y generación fueron 1,75 y 2,05 segundos, respectivamente, sin incluir la vectorización inicial. La longitud de las respuestas y la red también influyen. Una sola ejecución por condición sobre un banco ya conocido no demuestra una mejora general ni mide el aprendizaje de alumnos reales.

## Tutor v7 con y sin memoria

El 31 de diciembre de 2026 se ejecutaron [diez consultas nuevas](../evaluation/datasets/memory-evaluation-en-es-v2.json) de nivel B1, cinco en inglés y cinco en español. Se fijaron los [criterios](../evaluation/datasets/memory-evaluation-en-es-v2.md) antes de consultar a OpenAI. Se usó un lote de 25 textos con `text-embedding-3-small` y ChromaDB temporal. Se obtuvieron 20 respuestas distintas de `gpt-5.4-mini`. Cada par empezó sin memoria. Los textos entregados coincidieron con los originales. Se registraron 10.964 tokens de chat sin memoria y 11.215 con memoria.

**Recuperación.** Las listas de identificadores fueron exactamente las esperadas en los diez casos. En las seis consultas pertinentes, el umbral de coseno de 0,70 por sí solo recuperó 0/6 y la política anterior 4/6. Sobre los mismos vectores, la política nueva recuperó 6/6 al añadir las dificultades con *bored/boring* y *make/do*. Se excluyeron los seis distractores. Los cuatro controles dejaron el contexto vacío ante un recuerdo borrado, otro irrelevante, otro de un alumno distinto y una consulta sin historial.

**Revisión técnica de Codex.** Se puntuaron A y B antes de consultar la asignación. En los seis pares pertinentes la media pasó de 4,33 a 5,00 sobre 6, con tres mejoras y tres empates. No se detectaron antecedentes inventados, recuerdos no autorizados ni negativas injustificadas. Faltan dos revisiones humanas independientes. El tamaño de la muestra, el orden fijo y la variación del modelo limitan las conclusiones. Los casos difieren de v6.

| Aspecto | Primera ejecución | Reproducción local posterior |
| --- | --- | --- |
| Brevedad e idioma | Las explicaciones personalizadas tuvieron 35 y 36 palabras. Una añadió ejemplos de más y otra incluyó traducciones pese a la preferencia por el inglés. | Sin cambios. Sigue pendiente afinar estas preferencias. |
| Práctica según el resultado | Se eligieron ambos temas. Se omitieron las dos notas, las opciones de refuerzo y los adjetivos base. | Se añadió el 2/6 con dos opciones por verbo y el 9/10 con dos comparativos guiados. |
| Artículos | Dos de cuatro propuestas respetaron el número de huecos. Una de esas dos era ambigua. | Se corrigieron tres listas. Las cuatro respetaron la cantidad y presentaron referentes claros. |

La reproducción utilizó las 20 respuestas guardadas y el contexto recuperado en cada turno. Cambiaron cinco textos. Una segunda aplicación a los textos corregidos no introdujo más cambios. Los ajustes se han probado en estos ejemplos conocidos y en pruebas locales. No se volvieron a puntuar ni se presentaron como nuevas respuestas de OpenAI.

## Tutor v8 con y sin memoria

El 31 de diciembre de 2026 se ejecutaron [diez casos nuevos](../evaluation/datasets/memory-evaluation-en-es-v3.json) y se aplicaron los [criterios previos](../evaluation/datasets/memory-evaluation-en-es-v3.md) a las respuestas A y B antes de consultar la asignación. Fueron cinco preguntas en cada idioma, con nivel B1, 20 respuestas de `gpt-5.4-mini` y un lote de 19 textos con `text-embedding-3-small`. Cada par empezó sin memoria. La revisión técnica de Codex queda separada de las dos valoraciones humanas pendientes.

| Coincidencia con la referencia | Sin memoria | Con memoria activada |
| --- | --- | --- |
| Idioma de la explicación | 6/10 | 9/10 |
| Cantidad de ejemplos | 9/10 | 10/10 |
| Ambos criterios | 6/10 | 9/10 |

Se recuperaron exactamente las seis preferencias pertinentes. En las cuatro consultas con una preferencia implícita, el tutor la aplicó al recibirla. Sin memoria, la consulta no indicaba esa preferencia. En los dos cambios de idioma y cantidad prevaleció la petición actual. En estos seis pares hubo cuatro mejoras y dos empates. La media pasó de 5,17 a 6,00 sobre 6. El banco difiere del de v7 y no mide aprendizaje con estudiantes reales.

En los cuatro controles no se recuperó historial en ninguna condición. En ES-09, una de las explicaciones añadió una indicación de edición con la palabra «English». El recuerdo de otro alumno nunca llegó al tutor. Este caso se excluye del cálculo de mejora, como los demás controles.

Se conservaron los originales y los textos entregados. En 16 turnos el servidor presentó los campos de salida estructurada como regla seguida de ejemplos numerados, o solo la regla cuando se pidieron cero ejemplos. Los otros cuatro turnos usaron texto libre. El consumo de chat fue de 12.934 tokens sin memoria y 13.605 con memoria.

**Comprobación posterior.** Se precisó la descripción del campo de explicación y se añadió una comprobación para retirar ciertas notas editoriales al final de una definición completa. Al procesar localmente los 20 originales solo cambió ES-09. El resultado fue «turn down una invitación significa rechazarla o no aceptarla». Esta reproducción no valida la nueva descripción ante el modelo. Se mantienen los resultados de la ejecución original.

## Tutor v8 · Segunda serie de idioma

Se mantuvo la corrección de ES-09 y se fijaron [diez consultas nuevas](../evaluation/datasets/memory-evaluation-en-es-v4.json) con sus [criterios de revisión](../evaluation/datasets/memory-evaluation-en-es-v4.md). Se generó una respuesta por condición para cada consulta, primero sin memoria, con cinco preguntas en español y cinco en inglés. Se usaron `gpt-5.4-mini`, 19 textos en un lote de `text-embedding-3-small` y ChromaDB temporal.

| Comprobación | Sin memoria | Con memoria activada |
| --- | --- | --- |
| Idioma esperado según la información disponible | 10/10 | 10/10 |
| Coincidencia con el idioma personalizado | 6/10 | 10/10 |
| Número de ejemplos solicitado | 10/10 | 10/10 |
| Notas editoriales observadas | 0/10 | 0/10 |

En cuatro casos el idioma preferido difería del de la consulta. Sin esa información, el tutor siguió el idioma de la pregunta. Con ella cambió correctamente los cuatro. En los dos cambios explícitos prevaleció la petición actual. En los cuatro controles no entró ningún recuerdo. Se verificaron los identificadores exactos en los diez casos.

Ninguna de las 20 salidas originales contenía una nota editorial. No intervino la regla de retirada de notas. Las doce respuestas a peticiones sin ejemplos se limitaron a definir el término en su contexto. El procesamiento local de los 20 originales volvió a producir los mismos textos. El fallo anterior no se reprodujo en esta muestra.

La revisión técnica de Codex detectó una incidencia distinta en ES-13 sin memoria. En «We ordered pizza take away» faltó «to» antes de «take away». Se conservó el original y se descontó un punto de corrección didáctica. En los seis pares pertinentes la media pasó de 5,17 a 6,00 sobre 6. Cuatro mejoras corresponden al idioma personalizado. La diferencia de ES-13 no demuestra un efecto causal de la memoria. Hubo un empate. Faltan las dos revisiones humanas independientes.

## Tutor v9 y el uso de take away

Se procesaron de nuevo los 20 originales de la segunda serie de idioma. Solo cambió ES-13 sin memoria. El ejemplo quedó como «We ordered pizza to take away because we wanted to eat at home».

Después se ejecutaron [diez consultas nuevas](../evaluation/datasets/memory-evaluation-en-es-v5.json) con [criterios fijados previamente](../evaluation/datasets/memory-evaluation-en-es-v5.md). Se usaron cinco consultas de nivel B1 por idioma y se obtuvieron 20 respuestas de `gpt-5.4-mini`, primero sin memoria en cada par. Se vectorizaron 19 textos con `text-embedding-3-small` en un lote. Se registraron 14.555 tokens de chat sin memoria y 14.745 con memoria.

| Comprobación en la ejecución real | Sin memoria | Con memoria activada |
| --- | --- | --- |
| Ejemplos de pedidos con el infinitivo de finalidad | 7/7 | 7/7 |
| Otros usos correctos en los ejemplos | 4/4 | 4/4 |
| Idioma esperado según la información disponible | 10/10 | 9/10 |
| Cantidad de ejemplos | 10/10 | 10/10 |

Se verificaron los identificadores exactos de los seis recuerdos pertinentes y los cuatro controles vacíos. Los 14 ejemplos de pedidos incluían *to take away* en los originales, antes de aplicar los controles del servidor. Los otros ocho ejemplos conservaron el sustantivo, la retirada de platos, la resta o el aprendizaje de una charla.

En los seis pares pertinentes la revisión técnica de Codex pasó de 5,00 a 5,33 sobre 6, con tres mejoras, dos empates y un retroceso. En EN-18 con memoria se mezcló «en Britain» en una explicación española. En ES-16 con memoria se escribió separado el sustantivo *takeaway*. En ES-18 las dos peticiones fueron naturales pero usaron *to order* tras *would like* cuando se pedía conjugar *order* en presente. En EN-17 sin memoria la definición inglesa resultó poco natural. Faltan las dos revisiones humanas.

Los cambios posteriores ajustaron cuatro textos al reproducir los originales. Se corrigieron la grafía en ES-16, la referencia geográfica en EN-18 y las dos frases en ES-18. Se conservaron las notas y textos de la ejecución real. Estas comprobaciones locales no miden el rendimiento de los últimos cambios en casos inéditos.

## Tutor v9 y segunda serie de take away

Se mantuvieron los ajustes posteriores a la primera serie. Se prepararon [diez consultas nuevas](../evaluation/datasets/memory-evaluation-en-es-v6.json) y se fijaron los [criterios de revisión](../evaluation/datasets/memory-evaluation-en-es-v6.md) antes de consultar a OpenAI. Se usaron cinco preguntas por idioma de nivel B1, 19 textos en un lote de embeddings y 20 respuestas de `gpt-5.4-mini`. Cada par empezó sin memoria.

| Medida en la ejecución real | Sin memoria | Con memoria activada |
| --- | --- | --- |
| Grafía de *takeaway* y *take away* en contrastes | 3/3 | 3/3 |
| Presente simple solicitado | 2/2 | 2/2 |
| Petición cortés y presente continuo | 2/2 | 2/2 |
| Gran Bretaña en español | 0/3 | 0/3 |
| Idioma según la información disponible | 7/10 | 7/10 |
| Cantidad de oraciones numeradas | 10/10 | 10/10 |

Se comprobaron los identificadores exactos de las seis preferencias recuperadas y los cuatro controles vacíos. La valoración técnica a ciegas pasó de 4,33 a 5,00 sobre 6 en los seis pares pertinentes. Las cuatro mejoras reflejan la adaptación al idioma y hubo dos empates. Faltan las dos revisiones humanas.

Hay diferencias entre grafía correcta y adecuación al uso solicitado. En EN-21 las preguntas con *Can I take away* no ilustraron el infinitivo de finalidad. En ES-21 una respuesta usó el sustantivo como modificador y otra pidió retirar una taza. En EN-25 ambas respuestas propusieron llevarse objetos del taller. El objetivo previsto era extraer una conclusión, aunque la consulta también admitía el sentido literal.

**Reproducción local posterior.** La regla anterior no detectó «En Britain», «En Great Britain» ni «de Great Britain». Se amplió el reconocimiento del topónimo tras preposiciones españolas dentro de la explicación. Al reproducir los originales cambiaron únicamente las seis definiciones de EN-23, ES-23 y ES-25, sin alterar ninguna de las 26 oraciones numeradas. No se repitieron llamadas de pago. La corrección aún requiere una muestra independiente.

## Tutor v10 y evaluación final bilingüe

Se fijaron [diez consultas sintéticas B1 nuevas](../evaluation/datasets/memory-evaluation-en-es-v7.json) y los [criterios de la evaluación](../evaluation/datasets/memory-evaluation-en-es-v7.md) antes de consultar la API. Se ejecutaron cinco preguntas en cada idioma y se generó primero el turno sin memoria. Se utilizaron 19 textos con `text-embedding-3-small` y 20 respuestas distintas de `gpt-5.4-mini`. El consumo de chat fue de 17.061 tokens sin memoria y 17.275 con memoria. El servidor presentó los campos de salida como explicación y ejemplos numerados sin modificar su contenido durante la prueba.

| Comprobación inicial | Sin memoria | Con memoria activada |
| --- | --- | --- |
| Ejemplos completos que ilustran el objetivo | 16/16 | 15/16 |
| Idioma según la información disponible | 10/10 | 10/10 |
| Cantidad de ejemplos | 10/10 | 10/10 |
| Mención de Gran Bretaña cuando se pidió | 3/3 | 2/3 |

Las seis preferencias pertinentes se recuperaron exactamente y los cuatro controles quedaron vacíos. Los cuatro cambios implícitos de idioma se aplicaron correctamente. Se distinguió pedir comida para llevar de la comida en sí y se recuperó el sentido figurado en las dos situaciones de aprendizaje. Los ejemplos de hotel y gimnasio respetaron la función y el orden pedidos. En EN-27 con memoria faltó el sujeto de una frase.

**Revisión técnica de Codex.** Se puntuaron A y B antes de consultar la asignación. En los seis pares pertinentes la media pasó de 5,17 a 5,50 sobre 6, con tres mejoras, dos empates y un retroceso. En EN-28 con memoria se omitió el lugar pedido aunque el idioma era correcto. La muestra y el orden fijo limitan la interpretación. Los datos no miden el aprendizaje de alumnos reales. Faltan dos revisiones humanas independientes.

**Ajustes tras la ejecución.** Al procesar los 20 originales guardados cambiaron cinco respuestas. En EN-27 se distinguió aprender algo de la enseñanza obtenida en ambas definiciones y se recuperó el sujeto de la consulta en la frase incompleta. Se incorporó Gran Bretaña en EN-28, se corrigió el sustantivo en ES-29 y se retiró una acepción ajena al gimnasio en ES-30. Los cambios se limitan a patrones reconocibles. Las cifras de la tabla son las de la ejecución original. No se repitieron llamadas de pago para validar los cambios posteriores.

## Tutor v11 y serie 14 del extractor

La ejecución con OpenAI utilizó diez consultas B1 nuevas, cinco por idioma, y diez interacciones nuevas de extracción. El tutor generó 20 respuestas con `gpt-5.4-mini` y un lote de 19 textos con `text-embedding-3-small`. Los identificadores coincidieron exactamente en los seis casos pertinentes y los cuatro controles. Se cotejaron las huellas de los textos y la correspondencia A/B.

| Prueba del tutor | Resultado de la ejecución |
| --- | --- |
| EN/ES-31 | Las cuatro respuestas ocultaron la nota. Con memoria se practicaron los temas pertinentes. Sin memoria, ES-31 solo contenía una plantilla vacía. En EN-31 algunas frases admitían varias soluciones. |
| EN/ES-32 | Las cuatro explicaciones evitaron el idioma excluido aunque hubiera una preferencia contraria. |
| EN/ES-33 | El idioma de la explicación se adaptó al activar la memoria. Se mantuvieron dos ejemplos en cada respuesta. |
| EN/ES-34 | Cuatro respuestas con la cantidad pedida y sin clave tras la revisión automática. Un ejercicio sin memoria carecía de contexto suficiente en español. |
| EN/ES-35 | Se conservaron las correcciones pedidas. En las dos respuestas a ES-35 se dieron los motivos en inglés. |

El extractor v8 acertó las diez acciones y las diez comprobaciones bilingües de la [serie 14](../evaluation/datasets/memory-extraction-en-es-v14.md). El aviso de negación de EN-66 preservaba la petición de ocultar la nota. En ES-67 se mantuvo el alcance del cambio y la excepción de los resúmenes. La redacción de la excepción era imperativa. Ambas memorias se tratan como datos sin autoridad sobre las instrucciones del tutor.

Tras la ejecución se reprodujeron los 20 originales sin consultas nuevas. Cambiaron cuatro respuestas. ES-31 sin memoria recibió una práctica diagnóstica, ES-34 sin memoria pasó a una escena con referentes claros y se explicó en español el sonido inicial de los artículos en ambas respuestas de ES-35. Estas mejoras siguen pendientes de validación en otra muestra. La revisión técnica no sustituye dos valoraciones humanas independientes ni estima el aprendizaje real.

## Repetir las comprobaciones sin gastar créditos

En PowerShell, desde la raíz con el entorno local instalado, la primera demo simula dos días de aprendizaje. La segunda reabre Chroma en procesos distintos. Las dos últimas órdenes ejecutan las pruebas automáticas.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ai.learning_journey_demo
.\.venv\Scripts\python.exe -X utf8 -m ai.tutor.memory_journey_demo
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s ai -t .
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s evaluation -t .
```

La [guía de evaluación](../evaluation/README.md) documenta la ejecución opcional con créditos y el procedimiento para consolidar dos revisiones ciegas.
