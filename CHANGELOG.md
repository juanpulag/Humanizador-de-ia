# Registro de cambios

Todos los cambios relevantes del proyecto se registran en este archivo. El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [versionado semántico](https://semver.org/lang/es/).

## Sin publicar

## 1.1.0 (diciembre de 2026)

### Agregado

- HZ-83: citas y referencias inventadas (autores, estudios, enlaces, DOI e ISBN que no existen). El revisor valida el dígito de control de ISBN, el formato de DOI, los enlaces de ejemplo y los estudios de universidad sin año.
- HZ-84: tablas innecesarias con una o dos filas de datos.
- HZ-85: encabezados de plantilla ("Conclusión", "¿Por qué es importante?", "Puntos clave").
- HZ-86: línea de "Asunto:" pegada en el texto.
- Nota sobre el vocabulario de IA que cambia con cada generación de modelos.
- Pruebas unitarias del revisor e integración continua con GitHub Actions (Python 3.10 y 3.13).
- Plantillas de issues para patrones nuevos y falsos positivos, plantilla de pull request, guía de contribución y código de conducta.

### Cambiado

- Ejemplos del catálogo de sectores variados (salud, finanzas, tecnología, turismo, legal, educación, comercio y descanso) en lugar de un solo sector. Se agregaron ejemplos a HZ-35, HZ-36 y HZ-46.
- Los avisos de configuración se separan en `CFG-MARCA`, `CFG-TRATO` y `CFG-RITMO`.
- El proceso de auditoría del skill incluye la verificación de fuentes.

## 1.0.0 (diciembre de 2026)

- Primera versión.
- Catálogo de 82 patrones en 9 familias, con código, severidad, señales, ejemplos y reglas.
- Familia A dedicada a ganchos y falsas revelaciones ("lo que casi nadie te dice" y variantes).
- Familia I con calcos del inglés y errores de norma frecuentes en texto generado.
- Vocabulario inflado con alternativas.
- Revisor automático `scripts/revisar.py` sin dependencias, con salida en texto o JSON y configuración por proyecto.
- Ejemplos de antes y después para blog, LinkedIn y correo comercial.
