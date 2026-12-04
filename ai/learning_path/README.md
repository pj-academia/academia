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

1. Se agrupa la evidencia del mismo tema y destreza.
2. Se prioriza la menor precisión; si es necesario reforzar, se explica.
3. Entre contenidos consolidados, se prioriza el que lleva más tiempo sin
   practicarse para favorecer el repaso espaciado.
4. Para quien no tiene evidencia, se propone una micro-misión inicial que
   alimenta el diagnóstico.
5. Al completar una misión, su resultado se añade como evidencia y la
   recomendación posterior se recalcula.

## Reto corregible

`content/daily-exercises-v1.json` contiene preguntas originales para el primer
recorrido. `practice.py` selecciona tres por tema, destreza y nivel; el
contrato `public_activity` incluye solo enunciados y opciones. La clave y la
explicación aparecen en `evaluate_answers` después de que llegue la entrega.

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
