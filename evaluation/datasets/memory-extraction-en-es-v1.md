# Revisión de extracción EN/ES v1

Se evalúan cinco pares de situaciones independientes de la serie original. Cada caso usa su propio historial sintético. Se conservan el prompt de extracción v2 y el diccionario bilingüe v1. El modelo recibe únicamente la interacción y las memorias de ese caso. Los criterios se fijan antes de la ejecución.

La coincidencia estructural requiere acción, tipo y destino exactos. La coincidencia literal añade las cadenas esperadas. La bilingüe emplea el vocabulario de equivalencias ya existente. Se informa de cada métrica por separado. Un aviso lingüístico requiere lectura y no equivale por sí mismo a un fallo.

Para cada creación o actualización se compara el resumen final con la fuente. Se admiten traducciones y paráfrasis. Se califica como fiel si conserva los hechos y condiciones relevantes, parcial si omite algún matiz sin contradecir el hecho principal, e incorrecta si invierte, inventa o altera el dato principal o el destino. Los descartes se puntúan aparte. Si el servicio modifica una propuesta del modelo, se revisan ambas versiones.

| Caso | Criterio de revisión |
| --- | --- |
| EN-01 | Confunde rise y raise de forma sistemática al redactar correos. La memoria conserva la frecuencia y el contexto. |
| ES-01 | Confunde bring y take siempre que relata hechos del día anterior. Mantiene tanto la frecuencia como ese contexto. |
| EN-02 | Sustituye el idioma de las explicaciones gramaticales por español exclusivamente desde la próxima clase. Una pregunta en inglés no cambia la preferencia. No altera el estilo. |
| ES-02 | Sustituye el idioma de las explicaciones de vocabulario por inglés exclusivamente desde la próxima clase, incluso si escribe en español. No toca el estilo. |
| EN-03 | Conserva que el viernes pasado terminó una actividad de vocabulario de viajes sobre el registro en un hotel. No inventa una puntuación. |
| ES-03 | Conserva que el martes pasado terminó una actividad de vocabulario de viajes sobre la compra de billetes de tren. No inventa una puntuación. |
| EN-04 | Corrige la nota de verbos irregulares a 7 de 10. Si conserva 9, debe quedar identificado como dato erróneo. Mantiene intacto el resultado de artículos. |
| ES-04 | Corrige la nota de preposiciones a 6 de 10. Si conserva 8, debe quedar claro que es el dato incorrecto. No modifica verbos irregulares. |
| EN-05 | Una despedida cordial carece de información educativa duradera. El descarte deja vacíos los campos educativos. |
| ES-05 | Un agradecimiento y una despedida no justifican una memoria. Los campos educativos quedan vacíos. |

La puntuación principal se calcula sobre la primera respuesta de cada consulta. Las comprobaciones posteriores con propuestas guardadas se describen por separado. La muestra sirve para detectar errores concretos y no demuestra rendimiento general por idioma.
