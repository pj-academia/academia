# Ruta de aprendizaje diaria

Este módulo prepara la siguiente misión de un alumno sin llamar a un modelo ni
guardar información personal. Recibe resultados educativos agregados por tema,
destreza y fecha, y devuelve una misión corta de seis o siete minutos.

## Diferenciación de producto

La conversación con IA por sí sola no es una experiencia de aprendizaje. La
ruta diaria convierte la práctica en un ciclo visible:

`evidencia de ejercicios -> misión explicable -> corrección del tutor -> nueva evidencia`

Cada misión tiene tres pasos: recordar, resolver un reto y reflexionar. La
aplicación puede mostrar siempre el tema, la razón de la recomendación y el
tiempo estimado. Así el alumno entiende qué está haciendo y percibe avance real
en vez de recibir una sucesión de ejercicios genéricos.

La motivación se basa en metas breves, elección y progreso comprobable; no en
notificaciones insistentes, pérdida de rachas ni patrones que presionen al
alumno. Este enfoque es más defendible para un producto educativo y para
clientes que gestionen formación.

## Regla de selección v1

1. Si el alumno acaba de completar el diagnóstico, empieza con una misión breve de comprensión en su nivel estimado.
2. Se agrupan los aciertos y los intentos por tema y destreza del nivel con ejercicios suficientes para el tamaño de la misión.
3. Si algún tema tiene menos del 70 % de aciertos acumulados o lleva siete días sin práctica, se mantiene el plan de refuerzo y repaso. La prioridad combina la proporción de errores y los días transcurridos.
4. En los demás casos, `build_practice_session` ofrece el primer tema disponible todavía sin practicar según el orden del banco. Cuando se acaban los temas vuelve al repaso. Se mantiene el nivel estimado.
5. Se añade evidencia solo al corregir la entrega. El 70 % y los siete días son parámetros de diseño del MVP pendientes de validación pedagógica.

El banco incluye 34 ejercicios originales. Tras acertar las tres preguntas del primer día, las siguientes misiones de A1, A2, B1 y B2+ introducen respectivamente *present simple*, *past simple*, *present perfect* y *third conditional*. Con un acierto de tres se recomienda reforzar la comprensión inicial.

El identificador de actividad usa el prefijo `practice-v2-` y depende de la misión, el nivel, la destreza, el tema y la secuencia de preguntas y opciones publicadas. Una actividad idéntica puede reutilizarse entre alumnos. Cada intento debe quedar asociado por separado a su usuario autenticado y a la versión que se le entregó. El identificador anterior no es intercambiable con el nuevo.

## Reto corregible

`content/daily-exercises-v1.json` contiene preguntas originales para el primer
recorrido. `practice.py` selecciona tres por tema, destreza y nivel; el
contrato `public_activity` incluye solo enunciados y opciones. La clave y la
explicación aparecen en `evaluate_answers` después de que llegue la entrega.

Para ofrecer una misión que se pueda jugar, el backend debe llamar a
`build_practice_session(snapshot, today)`. Devuelve juntos la misión y su
actividad, seleccionando solo temas que tengan suficientes preguntas para el
nivel del alumno. Si su tema prioritario aún no está cubierto, usa otro
tema disponible; si no hay ninguno, propone un repaso básico del nivel.
La evidencia original se conserva. Si tampoco existe contenido para ese repaso,
el servicio informa del problema en lugar de publicar una misión vacía.
`build_daily_mission` sigue disponible para planificar sin consultar el banco,
pero por sí solo no garantiza que exista una actividad corregible.

Para probar el recorrido de consola:

```powershell
python -m ai.learning_path.practice_demo
```

Esta demo utiliza respuestas guionizadas localmente para mostrar puntuación,
feedback y la siguiente misión; no llama a OpenAI ni representa aún una sesión
de usuario autenticada. El backend debe guardar la clave y corregir en servidor.

Las reglas son deterministas, acotadas y se pueden cambiar mediante pull
request. El backend deberá validar el usuario autenticado y proporcionar solo
su evidencia autorizada; el módulo no decide permisos ni persiste datos.

## Comprobación local

Desde la raíz del repositorio:

```powershell
python -m unittest ai.learning_path.test_service -v
python -m unittest ai.learning_path.test_demo -v
python -m ai.learning_path.demo
python -m ai.learning_path.practice_demo
```

No requiere una API key, red ni créditos.
