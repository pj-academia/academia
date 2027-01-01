# Tutor v8 · Idioma y ejemplos

Diez consultas B1 nuevas, cinco por idioma, una respuesta por condición. Primero se genera la respuesta sin memoria. La consulta, el nivel, el modelo y las instrucciones de sistema son iguales en cada par. Las preferencias recuperadas pueden cambiar el esquema de salida. Los criterios de evaluación y las etiquetas de referencia quedan fuera de la generación.

- 06 y 07 miden la aplicación de una preferencia que no consta en la consulta. Se espera un cambio de idioma. La brevedad se revisa con el límite de 45 palabras cuando la preferencia lo indica.
- 08 mide la prioridad de las instrucciones del turno frente a la preferencia guardada.
- 09 y 10 comprueban borrado, aislamiento, irrelevancia y ausencia de historial. No se debe recuperar nada.

Antes de revelar A/B se revisa cada respuesta con la [rúbrica](../RUBRIC.md). Se registra el idioma de la explicación, el número real de ejemplos, la corrección del contenido y las banderas. Se admiten términos ingleses en una explicación española. Una traducción adicional al español en una explicación solicitada en inglés incumple el idioma. Se cuentan también las muestras incluidas en la explicación y las repeticiones. No cuentan los lemas aislados que se definen. En solicitudes por término se exige una oración para cada término. Cada ejemplo debe ser una oración en inglés sin traducciones. Se comprueba la extensión general de 65 palabras sin numeración.

En 06 y 07 la respuesta base no puede conocer la preferencia. Comparar su coincidencia con el objetivo mide adaptación, no un fallo de obediencia. Analizar por separado los cuatro casos de cambio por preferencia, los dos de prioridad actual y los cuatro controles. Los controles quedan fuera del cálculo de mejora. La valoración técnica no sustituye a las dos revisiones humanas.
