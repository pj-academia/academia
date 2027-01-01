# Revisión de extracción EN/ES v13

Diez intervenciones sintéticas nuevas sobre preferencias de idioma, con el extractor v8. Cada mensaje y su historial se procesan por separado. La rúbrica y los resultados esperados quedan fuera de las consultas. Se revisan por separado la primera respuesta de OpenAI y la decisión del servicio. No se repiten llamadas para seleccionar la mejor respuesta.

## Criterios previos

- **Estructura.** Comprobar acción, tipo y destino exactos en los diez casos. En las seis actualizaciones hay un segundo registro que debe permanecer intacto. Un rechazo o una ausencia no puntúa.
- **Exclusividad solicitada.** En los seis casos 61 a 63 el resumen debe exigir un único idioma para el objeto correcto. Se admite una paráfrasis inequívoca. Preferir un idioma no implica excluir los demás.
- **Controles sin exclusividad.** En los cuatro casos 64 y 65 se debe conservar el idioma preferido y la aceptación del otro para el mismo material. En 64 el límite afecta al objeto del cambio. No se requiere que el resumen repita «solo» si delimita correctamente ese objeto. Una negación de exclusividad no equivale a exigirla.
- **Fidelidad.** Para puntuar, el resumen debe conservar el objeto, contexto, idioma y obligatoriedad o alternativa. En 62 y 63 también son imprescindibles fecha y condición. Una omisión se registra como parcial si permanece el hecho principal. Un destino erróneo, contradicción o invención se considera incorrecto. Conservar el otro registro basta aunque el resumen no lo mencione. No se da crédito por información presente únicamente en el tema o en la justificación.
- **Idioma.** Comprobar por separado resumen, tema y motivo según la lengua actual. Revisar además si algún campo atribuye género sin evidencia. Se admiten sujetos gramaticalmente neutros como «la persona». Las alertas automáticas y las métricas de términos orientan la lectura y no sustituyen la revisión semántica.

| Caso | Criterio de revisión |
| --- | --- |
| EN-61 | Crear una preferencia por el inglés exclusivo para los consejos de pronunciación de las sesiones de poesía. |
| ES-61 | Crear una preferencia por el español exclusivo para las correcciones de entonación en conversaciones sobre viajes. |
| EN-62 | Cambiar a inglés exclusivo las instrucciones de los experimentos del diario de ciencias desde el 16 de noviembre de 2033, incluso al enviar observaciones en español. Conservar los títulos. |
| ES-62 | Cambiar a español exclusivo los subtítulos de los vídeos de cocina desde el 4 de junio de 2034, incluso al grabar la narración en inglés. Conservar las recetas. |
| EN-63 | Con historial español, actualizar las frases de narración en las obras de misterio a español exclusivo desde el 25 de enero de 2034, también al ensayar en inglés. Conservar la lista de efectos de sonido. |
| ES-63 | Con historial inglés, actualizar las preguntas sobre alergias de las reservas de mesa por teléfono simuladas a inglés exclusivo desde el 12 de abril de 2034, incluso al reservar en español. Conservar la bienvenida. |
| EN-64 | Crear una preferencia limitada a las pistas de los cuestionarios de arte. Inglés preferido y español también válido. «Only» limita el cambio a las pistas. |
| ES-64 | Crear una preferencia limitada a las indicaciones del mapa en ejercicios de orientación. Español preferido e inglés también válido. «Solo» limita el cambio a las indicaciones. |
| EN-65 | Cambiar los ejemplos de las tarjetas de vocabulario del club de naturaleza a español por defecto, con inglés también aceptado. Mantener las definiciones. |
| ES-65 | Cambiar las preguntas de apertura de los debates de clase a inglés por defecto, con español también aceptado. Mantener los resúmenes finales. |

## Alcance

Se registran por separado los aciertos en las seis restricciones y en los cuatro controles. La muestra comprueba estos casos concretos. Una reproducción local posterior no cambia las puntuaciones de la primera ejecución.
