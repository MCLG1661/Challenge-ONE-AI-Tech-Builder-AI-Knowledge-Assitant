# Prime Knowledge Intelligence | Revisión técnica con Raúl

PKI-GOV-06 · base dd49b70 · evaluación interna v1

**Recomendación: mantener la validación interna.** El flujo respondió según lo previsto en 15 de 15 casos de referencia y en 1 de 6 retos adicionales. La diferencia impide extrapolar la puntuación inicial a un entorno empresarial.

## Evidencia y alcance

Se usaron doce documentos sintéticos, dos caducados y uno restringido. El servicio aplicó permisos, vigencia, recuperación, validación de citas y registro de consultas. La búsqueda local comparó palabras mediante Jaccard con umbral de 0,28 y hasta cinco fragmentos. Un generador determinista copió evidencias y señaló valores incompatibles del mismo campo. No se ejecutaron Gemini ni Sentence Transformers.

Las cinco preguntas directas y las tres compuestas coincidieron con la referencia literal. Se recuperaron las 15 evidencias previstas, incluidas las de conflicto. Las 11 afirmaciones tenían citas correspondientes. Hubo cinco abstenciones correctas, dos derivaciones por conflicto y quince consultas trazables. No se observaron contenidos restringidos o caducados en la clasificación. Queda pendiente comprobar el dictamen de un revisor en condiciones operativas.

## Hallazgo para la reunión

Las tres paráfrasis quedaron sin respuesta. Al preguntar por el coste del canal de registro se obtuvo «portal interno». Al solicitar el nombre de la persona responsable se obtuvo su cargo. Solo se rechazó correctamente la pregunta sobre una multa no documentada. Una cita auténtica puede resultar irrelevante para el dato solicitado.

Proponemos comparar por separado la recuperación semántica y la capacidad para abstenerse cuando falta un atributo. El responsable del proceso deberá aprobar las referencias antes de la prueba. Un segundo evaluador revisará las discrepancias sin modificar los criterios tras conocer los resultados.

## Decisiones propuestas

1. ¿Qué evidencia mínima permite acreditar que la respuesta cubre el dato solicitado?
2. ¿Qué errores deben impedir el piloto aunque se alcancen 12 aciertos de 15?
3. ¿Quién valida vigencia, privacidad, revisión humana y gestión de incidentes?
4. ¿Cómo registrar la decisión humana sin duplicar información sensible?

Se propone un solo proceso, hasta cinco usuarios y veinte documentos autorizados durante diez días hábiles. Se exigirían cero accesos indebidos, cero usos de documentos caducados, trazabilidad y cobertura de citas completas, al menos un 90% de afirmaciones sustentadas y tratamiento correcto de todos los casos críticos. La reducción del 30% del tiempo mediano es una meta pendiente de medición.

La suite local superó 66 pruebas, incluidas cinco de evaluación. Los datos y resultados reproducibles están en evaluation/pilot_v1.json, challenge_v1.json y results_v1.json. Antes de colaborar se deberán acordar alcance, responsabilidades, entregables, confidencialidad, propiedad intelectual y condiciones económicas.
