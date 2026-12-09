# Cómo contribuir

Gracias por tu interés en mejorar Humanizar. El proyecto crece con ejemplos reales: cada patrón nuevo que aparece en los textos generados en español y cada falso positivo que se corrige lo hacen más útil para todos.

## Formas de contribuir

- **Proponer un patrón nuevo.** Usa la plantilla *Proponer un patrón nuevo* en Issues.
- **Reportar un falso positivo.** Si el revisor o el skill marcan como IA un uso correcto del español, usa la plantilla *Reportar un falso positivo*.
- **Mejorar el revisor.** Nuevas detecciones, menos falsos positivos, mejor rendimiento.
- **Mejorar la documentación o los ejemplos.**

## Qué hace bueno a un patrón

Antes de proponerlo, revisa que cumpla esto:

1. **Es frecuente en texto generado y raro en texto humano editado.** Una frase que también usan mucho las personas no es un buen patrón, o va con severidad baja.
2. **Tiene ejemplos reales.** Dos o tres, sin datos personales.
3. **Tiene una reescritura que no inventa nada.** El ejemplo "bien" conserva la información del "mal" sin agregar datos.
4. **No está ya en el catálogo** con otro nombre. Busca en `references/patrones.md`.

## Formato de un patrón en el catálogo

```markdown
### HZ-87 · Nombre corto del patrón · Severidad

Qué es, en una o dos oraciones.

Señales: *variante 1*, *variante 2*, *variante 3*.

Mal: *"Ejemplo con el patrón."*
Bien: *"El mismo contenido sin el patrón."*

Regla: qué hacer, con umbral si aplica.
```

Reglas de numeración:

- Los códigos existentes **nunca** cambian de número, aunque el patrón se mueva de familia.
- Un patrón nuevo toma el siguiente número libre y se ubica en la familia que le corresponde. El índice del catálogo lista los códigos de cada familia.

## Cambios en el revisor

- Cada detección nueva lleva una prueba en `tests/test_revisar.py` y, si hace falta, un archivo en `tests/fixtures/`.
- Agrega también un caso de falso positivo: una frase normal que **no** debe dispararla.
- El script no usa dependencias externas y debe funcionar con Python 3.10.
- Las expresiones regulares se escriben sobre texto en minúsculas y sin tildes (función `plano`).

Para correr las pruebas:

```bash
python3 -m unittest discover -s tests -v
```

## Estilo de la documentación

- Español con ortografía cuidada: tildes, ñ, signos de apertura ¿ ¡, mayúscula solo en la primera palabra de los títulos.
- Sin raya ni semirraya: usa coma, punto, dos puntos o paréntesis. La integración continua lo verifica.
- Ejemplos de sectores variados. Evita que todos los ejemplos sean del mismo tema.

## Flujo de trabajo

1. Haz un fork y crea una rama con un nombre descriptivo (`patron-falsa-urgencia`, `fix-hz10-falso-positivo`).
2. Haz tus cambios y corre las pruebas.
3. Actualiza `CHANGELOG.md` en la sección *Sin publicar*.
4. Abre un pull request y completa la lista de revisión de la plantilla.

## Código de conducta

Este proyecto sigue un [código de conducta](CODE_OF_CONDUCT.md). Al participar, aceptas respetarlo.
