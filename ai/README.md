# Materiales de IA

Este directorio contiene los prompts, contratos y módulos independientes de IA. El proveedor de embeddings permite conectar OpenAI desde el servidor; sus pruebas usan un cliente simulado y no necesitan claves ni llamadas de pago.

## Estructura

- `prompts/`: prompts versionados para tutoría y extracción de memoria.
- `embeddings/`: adaptador comprobable para generar vectores con OpenAI.
- `evaluation/`: registros reproducibles y minimizados para comparar el tutor con y sin memoria.
- `memory/`: reglas de creación, actualización, recuperación y eliminación de memorias.
- `tutor/`: preparación de turnos que mantiene separadas las reglas, el contexto no confiable y la consulta del alumno.
- `placement/`: contrato seguro de la prueba diagnóstica inicial.
- `learning_path/`: motor determinista de misiones diarias personalizadas.

El directorio `memory/` incluye las reglas de recuperación y un adaptador de ChromaDB. La lógica se puede comprobar sin arrancar FastAPI. La [verificación de IA](../docs/validacion-ia.md) recoge los resultados y el alcance de cada prueba.

## Demostración de dos días

Desde la raíz, con las dependencias de `requirements-chroma.txt` instaladas, este comando simula los cuatro niveles y compara el recorrido tras uno o tres aciertos. Utiliza Chroma temporal y vectores fijos, sin consumir créditos.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ai.learning_journey_demo
```

Los prompts son una parte del producto y deben revisarse mediante pull request. Cualquier cambio que afecte la evaluación debe registrar su versión en los resultados.

## Test de nivel inicial

`placement/service.py` contiene la lógica de servidor para publicar las preguntas sin sus soluciones y calcular la estimación de nivel. El resultado devuelve la puntuación total, los aciertos por bloque A1–B2 y el rango que ha producido el nivel, para que el alumno pueda entenderlo. Es una estimación inicial de una prueba breve: no mide comprensión auditiva ni expresión oral. Todavía no es un endpoint ni guarda datos: el backend debe asociar el intento al alumno autenticado.

Para verificarlo sin instalar dependencias:

```powershell
python -m unittest ai.placement.test_service
```

## Misión diaria personalizable

`learning_path/service.py` transforma evidencia educativa agregada en una
misión breve y explicable. Prioriza una dificultad reciente o un concepto que
conviene repasar, sin llamadas de red ni API key.

```powershell
python -m unittest ai.learning_path.test_service -v
```
