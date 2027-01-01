# Diseño del test inicial de inglés

## Objetivo y límite

La prueba inicial de Academia IA dura pocos minutos y solo estima el punto de partida entre A1, A2, B1 y B2+. No es un examen Cambridge, no concede certificaciones y no sustituye una prueba completa. Después, las actividades escritas y la conversación con el tutor aportarán evidencia para ajustar el nivel.

No se copian preguntas, respuestas ni textos de exámenes comerciales. Cada ítem del repositorio es original y se revisará antes de mostrarlo a alumnado real.

## Referencias de diseño

- [British Council: lectura A1](https://learnenglish.britishcouncil.org/free-resources/reading/a1): usa mensajes, carteles y horarios con información sencilla. Orienta la lectura explícita de PT-02.
- [Cambridge A2 Key: formato](https://www.cambridgeenglish.org/exams-and-tests/qualifications/key/format/): su Reading and Writing incluye textos breves de la vida diaria y preguntas sobre el mensaje principal. Orienta PT-06.
- [Cambridge B1 Preliminary: formato](https://www.cambridgeenglish.org/exams-and-tests/qualifications/preliminary/format/): su lectura incluye comprensión global, detalles e inferencias. Orienta PT-08.
- [Cambridge B2 First: formato](https://www.cambridgeenglish.org/exams-and-tests/qualifications/first/format/): Reading and Use of English incluye control de gramática y vocabulario, colocaciones y reformulación con el mismo significado. Orienta PT-10 a PT-12.
- [British Council: gramática A1-A2](https://learnenglish.britishcouncil.org/free-resources/grammar/a1-a2): aporta áreas de contenido iniciales, como artículos, pasado simple y continuo, cuantificadores y comparativos.
- [British Council: estructura de Grammar and Vocabulary](https://www.britishcouncil.org/exam/english/english-assessment-schools/secondary-english-test-prepare): usa elección múltiple contextual, definiciones, sinónimos, uso de palabra y colocaciones.

## Estructura del MVP

| Bloque | Ítems | Evidencia buscada | Referencia de formato |
| --- | ---: | --- | --- |
| A1 | 1-3 | PT-01: verbo básico; PT-02: dato explícito en un mensaje; PT-03: vocabulario cotidiano | lectura A1 del British Council |
| A2 | 4-6 | PT-04 y PT-05: tiempos verbales; PT-06: instrucción y cambio de lugar y hora en un mensaje | A2 Key |
| B1 | 7-9 | PT-07: condicional; PT-08: inferencia sobre un cambio de actitud; PT-09: significado de vocabulario | B1 Preliminary |
| B2 | 10-12 | PT-10: inversión; PT-11: equivalencia de significado con arrepentimiento pasado; PT-12: colocación léxica | B2 First |

Los doce ítems son originales, de respuesta cerrada y con cuatro opciones en el MVP. PT-11 adapta la idea de reformulación a elección múltiple; no reproduce el ejercicio abierto de Cambridge. El backend conserva las respuestas correctas y el frontend recibe únicamente el enunciado y las opciones. La puntuación produce una estimación inicial, no una certificación ni una equivalencia con la Cambridge English Scale. La etiqueta B2+ del resultado significa únicamente que se superó el tramo superior de este test breve.

## Evolución prevista

Cuando el flujo básico esté funcionando, se añadirá una microtarea escrita opcional y se usará una rúbrica explícita para valorar gramática, vocabulario y adecuación. La primera versión no afirmará medir listening ni speaking, porque no incluye audio ni una evaluación oral validada.
