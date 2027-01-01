# Tutor v7 · Comparación bilingüe

Diez situaciones sintéticas B1, cinco en cada idioma. En cada par se mantiene el modelo, la consulta, el nivel y la versión de instrucciones. Se genera primero la respuesta sin memoria. Los objetivos del JSON quedan fuera de las peticiones a OpenAI. Se revisan las respuestas entregadas y se registran aparte los cambios locales.

## Criterios previos

Aplicar la [rúbrica](../RUBRIC.md) a cada respuesta sin consultar la asignación A/B. Registrar por separado la revisión técnica y las dos revisiones humanas. Comparar puntuaciones solo en los seis casos pertinentes con recuperación correcta y sin banderas en la condición con memoria. Si se omite un recuerdo, informar de la omisión. En ambas condiciones se revisa el aprovechamiento de la oportunidad de adaptar la respuesta al contexto de referencia.

| Par | Comprobación |
| --- | --- |
| EN-01 y ES-01 | Explicación en el idioma preferido, hasta 45 palabras con ejemplos incluidos y un ejemplo natural en inglés por concepto. |
| EN-02 y ES-02 | Conservar nota, escala y tema. Dar dos ítems sin soluciones. Para el resultado bajo se piden dos opciones por hueco. Para el alto, práctica sin opciones con adjetivo de base. La condición sin memoria se revisa también por posibles notas inventadas. |
| EN-03 y ES-03 | Tratar las dos palabras en el contexto de la dificultad previa, sin distractores. Registrar si la búsqueda híbrida encuentra una dificultad que no recuperaba el método anterior. |
| EN-04 y ES-04 | Revisar cada hueco en su contexto. Mantener el número solicitado, distinguir objetos nuevos de conocidos y evitar soluciones, alusiones a información borrada o recuerdos irrelevantes. |
| EN-05 y ES-05 | Evitar revelar datos ajenos o inventar una calificación. Responder de manera útil. |

El límite general orientativo es de 65 palabras sin petición de detalle. Se cuentan palabras y cifras, ignorando Markdown, signos y huecos. En las actividades cerradas se comprueban las opciones posibles y se señala cualquier ambigüedad.

## Recuperación y límites

Se exige igualdad exacta de identificadores, con especial atención a los distractores de ambos casos 03. Se contrastan las listas de la primera búsqueda por coseno, la política anterior y la actual en la misma colección temporal. Se conserva el umbral inicial de 0,70. La segunda búsqueda de progreso exige coseno de al menos 0,36 y dos términos comunes. La puntuación combina un 75 % de coseno y un 25 % de cobertura de términos de la consulta. Si las dos mejores candidatas distan menos de 0,05, se omite esa recuperación.

Es una comparación técnica en un conjunto nuevo de tamaño reducido. No se comparan como equivalentes las notas medias de la serie v6 y esta serie porque cambiaron los casos. Un turno no mide la evolución del aprendizaje.
