# Experiencia de producto v1: inglés que se adapta cada día

## Promesa que se puede demostrar

Academia IA no ofrece un chat genérico en inglés. Al abrir la aplicación, cada persona recibe una misión breve que responde a una pregunta concreta: **qué me conviene practicar ahora y por qué**. Después de resolverla, el tutor corrige, explica y usa la evidencia para preparar el siguiente paso.

El recorrido demostrable es:

```text
prueba inicial -> primera misión -> respuesta y corrección -> evidencia de progreso
-> nueva misión personalizada
```

## Principios de una experiencia memorable

| Decisión | Lo que percibe el alumno | Valor de producto |
| --- | --- | --- |
| Una misión al día de 6-7 minutos | Empieza sin decidir por dónde hacerlo | Reduce la fricción de empezar |
| Motivo visible de la recomendación | Entiende por qué practica un tema | Genera confianza en la personalización |
| Reto, aplicación y reflexión | No solo marca respuestas correctas | Convierte el ejercicio en aprendizaje activo |
| Tutor que recuerda dificultades autorizadas | La siguiente sesión no vuelve a empezar de cero | Diferencia frente a un chat genérico |
| Progreso basado en evidencia | Ve lo que ya domina y lo que está consolidando | Hace medible el avance |

La motivación debe venir de avances claros, autonomía y feedback útil. No se usarán recordatorios agresivos, pérdida de rachas ni mensajes que hagan sentir culpa por no entrar. Esta decisión protege al alumno y es coherente con un producto educativo que pueda presentarse a particulares, academias o equipos de formación.

## Qué ya soporta el núcleo de IA

El módulo [`ai/learning_path/`](../ai/learning_path/) implementa la parte determinista de esta promesa. Recibe resultados agregados por tema, destreza y fecha; prioriza primero una dificultad de precisión y después el repaso espaciado. Devuelve una misión con tres pasos, duración, tema y explicación. El banco original añade tres preguntas corregibles para el punto de partida A1–B2+, pasado simple, present perfect, condicionales y vocabulario de viajes o trabajo.

El contrato público entrega el enunciado y opciones con orden de opciones variable por misión. La clave y la explicación se quedan en servidor hasta recibir la entrega. La demostración local recorre preguntas, corrección, feedback y elección de la siguiente misión.

No llama a OpenAI, no persiste datos y no conoce identidades. Esto permite probar la regla sin coste y hace que la posterior API conserve el control de autorización y almacenamiento. Los tests cubren alumno nuevo, prioridades por dificultad, repaso espaciado, agregación y entradas inválidas.

## Cómo enseñarlo en una demo

1. Mostrar un diagnóstico que sitúa al alumno en A2.
2. Registrar dos resultados: dificultad en `past simple` y buen resultado en vocabulario de viajes.
3. Abrir la misión diaria: aparece `past simple`, con el motivo y los tres pasos de siete minutos.
4. Completar un reto y volver a abrir una sesión posterior: la nueva propuesta se adapta a la evidencia registrada.

El resultado que se debe defender es una experiencia personalizada, explicable y comprobable; no una promesa de certificación ni de aprendizaje instantáneo.
