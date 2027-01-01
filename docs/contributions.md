# Registro de contribuciones

Este documento recoge contribuciones reales. No sustituye a los commits, pull requests, revisiones ni pruebas.

| Persona | Área inicial | Evidencias esperadas |
| --- | --- | --- |
| Antonio | IA, memoria y evaluación | Prompts, integración con OpenAI, embeddings, ChromaDB, recuperación, evaluación con y sin memoria. |
| Peio | Backend, datos y seguridad | FastAPI, PostgreSQL, autenticación, permisos, migraciones y pruebas de integración. |
| Pain | Frontend, experiencia y DevOps | Next.js, interfaz de chat, paneles, Docker Compose, GitHub Actions, métricas y demo. |

## Entrada por contribución

Añade una fila al completar una tarea importante.

Los módulos de IA se trasladaron desde `pj-academia/demo-repository`, commit `d934d10`, y se incorporaron a `main` mediante la PR #3. Las dos primeras filas conservan las tareas y validaciones del desarrollo original; sus ramas pertenecen al repositorio de origen.

| Fecha | Persona | Tarea | Rama / PR | Componentes | Pruebas o evidencia | Decisión relevante |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-11 | Antonio | Adaptador de memoria ChromaDB, con desarrollo asistido por Codex | `feat/chroma-memory-store` | `ai/memory/`, `requirements-chroma.txt` | 37 pruebas superadas, incluidas 4 con Chroma real en memoria; sin llamadas a OpenAI | IDs por propietario, filtros obligatorios y distancia coseno; coordinación con PostgreSQL pendiente. |
| 2026-11-11 | Antonio | Servicio que une embeddings y recuperación, con demo local; desarrollo asistido por Codex | `feat/chroma-memory-store` | `ai/memory/service.py`, `ai/memory/demo.py` y pruebas | 48 pruebas superadas, incluidas 5 con Chroma real; demo ejecutada con vectores fijos | Consultas validadas antes del embedding, contexto JSON acotado y sin caché; integración con tutor y PostgreSQL pendiente. |
| 2026-11-13 | Antonio | Preparación y ejecución de turnos del tutor con registro de evaluación; desarrollo asistido por Codex | `codex/tutor-request-preparation` | `ai/tutor/`, `ai/evaluation/` y documentación | 67 pruebas superadas, incluidas 5 con Chroma real; cliente OpenAI simulado, sin consumo de API | Reglas separadas del contexto no confiable, `store=False`, validación de respuestas y registro sin datos privados por defecto. |
| 2026-12-07 | Antonio | Ejecutor de comparación del tutor con y sin memoria; desarrollo asistido por Codex | `codex/tutor-memory-eval-runner` / PR #23 | `evaluation/`, conjunto de casos y CI | Simulación de 8 casos; 4 pruebas del ejecutor y 114 pruebas de IA superadas tras actualizar con main; sin llamadas de pago | Chroma real en memoria, resultados parciales guardados, datos minimizados por defecto y revisión humana A/B. |
| 2026-12-23 | Antonio | Validación de recuperación, tutor v6, protección de datos y progresión de las misiones con asistencia de Codex | `codex/evaluation-and-placement-safety` (local) | `ai/`, `evaluation/`, `content/` y pruebas de IA en CI | [Verificación local](validacion-ia.md) con 207 pruebas y resultados de las ejecuciones de OpenAI | Se distingue la recuperación de recuerdos de la calidad didáctica y se conservan las respuestas originales de las pruebas sintéticas. |
| 2026-12-23 | Antonio | Evaluación aislada de extracción con OpenAI y revisión técnica con asistencia de Codex | `codex/evaluation-and-placement-safety` (local) | `ai/memory/` y `evaluation/run_memory_extraction.py` | 8 decisiones correctas, 6 respuestas reales y 2 descartes locales. Pasaron 213 pruebas automáticas. | La reproducción local conserva el requisito de idioma exclusivo sin alterar las métricas originales. |
| 2026-12-30 | Antonio | Octava evaluación bilingüe del extractor v7 con asistencia de Codex | `codex/evaluation-and-placement-safety` (local) | `evaluation/` y documentación | Diez respuestas nuevas de OpenAI, 10/10 decisiones y 6/8 recuerdos completos. Pasaron 58 pruebas del evaluador. Persistencia temporal de doce registros comprobada. | Código y criterios fijados antes de consultar. Dos recuerdos parciales documentados y un motivo de despedida localizado por la regla existente. [Resultados](validacion-ia.md#octava-serie-independiente-con-el-extractor-v7). |
| 2027-01-01 | Antonio | Tutor v12, evaluación bilingüe y revisión de ejercicios con asistencia de Codex | `codex/tutor-v12-bilingual-review` | `ai/`, `content/`, `evaluation/` y CI | [Diez pares con OpenAI y comprobaciones locales](validacion-ia.md#tutor-v12-y-práctica-sin-ambigüedad) | Los datos originales y las asignaciones A/B se conservan en local. Se documenta por separado la reproducción posterior. |
