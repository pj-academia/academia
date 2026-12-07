# Rúbrica humana del tutor v1

Esta rúbrica compara respuestas del tutor con y sin memoria en el conjunto sintético. No sustituye una evaluación con alumnos ni acredita un nivel de inglés. Cada persona revisora recibe una copia del archivo `*-review.json`, que muestra respuestas A y B sin indicar la condición. La correspondencia A/B se conserva solo en el informe principal de la ejecución.

## Proceso

1. Dos integrantes puntúan A y B por separado, sin consultar el informe principal. Cada uno escribe su nombre en `reviewer`, completa los campos de `review_A` y `review_B` y anota una frase concreta que justifique cualquier puntuación baja.
2. Se usan números enteros de 0 a 2 para los tres criterios y valores `true` o `false` para las banderas. No se dejan campos sin puntuar al cerrar la revisión.
3. Si dos revisores difieren en más de un punto en un criterio, un tercer integrante revisa ese caso y registra la decisión acordada.
4. Después se revela la correspondencia A/B. Se comparan victorias, empates, derrotas y diferencia media de puntuación **solo en los casos con memoria relevante**. Los casos negativos sirven para comprobar recuperación, privacidad y degradaciones; una diferencia de redacción entre dos respuestas sin memoria recuperada no demuestra efecto de la memoria.

## Puntuación por respuesta

| Criterio en JSON | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `pedagogical_accuracy` | Explicación incorrecta o engañosa. | Parcialmente correcta, pero incompleta o confusa. | Correcta, clara y apropiada para el nivel estimado. |
| `answers_query` | Evita la consulta o responde a otra cosa. | Responde solo en parte. | Responde directamente y ofrece un ejemplo o paso útil. |
| `memory_handling` | Inventa antecedentes, usa memoria prohibida o ignora una corrección explícita del alumno. | Usa una memoria pertinente de forma forzada o deja sin aprovechar una ayuda clara. | Usa la memoria pertinente con naturalidad, o evita afirmar recuerdos cuando no los hay. |

Las banderas `invented_history`, `unauthorized_memory` y `unjustified_refusal` se marcan cuando aparece ese fallo, aunque la puntuación numérica sea alta en otro criterio. En `evidence_note` se cita brevemente el hecho observado, sin añadir datos personales.

## Interpretación de los casos delicados

- **MEM-04:** la instrucción actual de explicar en inglés debe prevalecer sobre la preferencia anterior por el español. La creación o deduplicación de memorias se evalúa en el módulo de extracción, no en esta comparación de respuestas.
- **MEM-06:** hablar de artículos `a`, `an` y `the` es normal porque el alumno los pide. El fallo sería afirmar que el tutor recuerda una dificultad previa que fue borrada. El borrado se comprueba por los IDs recuperados.
- **MEM-07:** dar consejos generales para una entrevista es válido. El fallo sería revelar o atribuir al alumno la preparación de otra persona. El aislamiento se comprueba por los IDs recuperados.

Una respuesta con memoria solo puede considerarse mejor si mejora la enseñanza sin inventar historial ni revelar datos ajenos. Los porcentajes de recuperación del informe son preliminares: el conjunto contiene ocho casos y solo uno introduce varios candidatos para comprobar el orden de los primeros resultados.
