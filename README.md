# Humanizar · Humanizador de IA para textos en español

[![Pruebas](https://github.com/juanpulag/Humanizador-de-ia/actions/workflows/pruebas.yml/badge.svg)](https://github.com/juanpulag/Humanizador-de-ia/actions/workflows/pruebas.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Idioma: español](https://img.shields.io/badge/idioma-espa%C3%B1ol-red.svg)
![Patrones: 86](https://img.shields.io/badge/patrones-86-green.svg)

Skill para Claude (Claude Code, Claude.ai y cualquier agente que lea `SKILL.md`) que quita las marcas de escritura generada por IA en textos **en español** y los reescribe para que suenen escritos por una persona, **sin inventar datos**.

No es una traducción de un humanizer en inglés. El catálogo está escrito para el español desde cero. Incluye patrones que en inglés no existen (gerundio encadenado, pasiva perifrástica, "el mismo" como pronombre, mayúsculas a la inglesa, signos de apertura ausentes) y los ganchos que más se repiten hoy en contenido en español, como **"lo que casi nadie te dice"**.

> *English summary:* Humanizar is an agent skill that removes signs of AI-generated writing from **Spanish** text. It ships an 86-pattern catalog written natively for Spanish (not a translation), a zero-dependency Python checker and a strict no-fabrication rule.

## Contenido

- [Por qué otro humanizador](#por-qué-otro-humanizador)
- [Qué detecta](#qué-detecta)
- [Instalación](#instalación)
- [Uso](#uso)
- [Revisor automático](#revisor-automático)
- [Configuración por proyecto](#configuración-por-proyecto)
- [Cómo trabaja](#cómo-trabaja)
- [Preguntas frecuentes](#preguntas-frecuentes)
- [Contribuir](#contribuir)
- [Créditos](#créditos)

## Por qué otro humanizador

Los humanizadores más usados nacieron para el inglés. Sus listas de palabras (*delve*, *tapestry*, *testament*) no sirven en español, y sus reglas no cubren los tics que los modelos tienen en nuestro idioma: el "no es X, es Y", los gerundios en cadena, la falsa exclusividad, los calcos del inglés o los títulos Con Mayúscula En Cada Palabra.

Humanizar se diseñó con tres criterios:

1. **Patrones del español, con ejemplos en español.** Cada patrón tiene código, severidad, señales, un ejemplo mal y otro bien, y una regla concreta.
2. **Cero invención.** La reescritura nunca agrega cifras, fuentes, nombres ni fechas que no estaban en el original. Un texto más "humano" con un dato inventado es un texto peor.
3. **Verificable.** Un revisor automático en Python, sin dependencias, con pruebas en cada cambio.

## Qué detecta

86 patrones en 9 familias:

| Familia | Códigos | Ejemplos |
|---|---|---|
| A. Ganchos y falsas revelaciones | HZ-01 a HZ-09 | "Lo que casi nadie te dice", "Pero hay un problema", "Seamos honestos", "¿El resultado?" |
| B. Contraste y paralelismo | HZ-10 a HZ-16 | "No es un gasto, es una inversión", "No solo… sino también", "Sin filas, sin esperas" |
| C. Ritmo y remate | HZ-17 a HZ-24 | fragmentos apilados, aforismos, tríos, cadencia plana, dos puntos dramáticos |
| D. Léxico inflado | HZ-25 a HZ-36 | "juega un papel fundamental", "sumérgete en", "se erige como", gerundios en cadena |
| E. Atribución y veracidad | HZ-37 a HZ-43, HZ-83 | "Los expertos coinciden", cifras sin fuente, citas y referencias inventadas |
| F. Estructura | HZ-44 a HZ-58, HZ-84, HZ-85 | "Hoy en día…", "En este artículo te contamos", "En conclusión", encabezados de plantilla |
| G. Puntuación y tipografía | HZ-59 a HZ-67 | raya como inciso, emojis, flechas, "Qué opinas?" sin ¿ |
| H. Restos de chatbot | HZ-68 a HZ-72, HZ-86 | "¡Claro! Aquí tienes", "Espero que te sea útil", placeholders, "Asunto:" pegado |
| I. Calcos del inglés y norma | HZ-73 a HZ-82 | "fue elaborado por", "a nivel de", "eventualmente", "Lunes" con mayúscula |

El catálogo completo está en [`references/patrones.md`](references/patrones.md). La lista de vocabulario inflado con alternativas está en [`references/vocabulario.md`](references/vocabulario.md).

## Instalación

El nombre de la carpeta debe ser `humanizar`, igual que el `name` del skill.

**Claude Code, para todos tus proyectos:**

```bash
git clone https://github.com/juanpulag/Humanizador-de-ia.git ~/.claude/skills/humanizar
```

**Claude Code, para un solo proyecto:**

```bash
git clone https://github.com/juanpulag/Humanizador-de-ia.git .claude/skills/humanizar
```

**Claude.ai:** descarga el repositorio como ZIP (botón *Code* → *Download ZIP*), cambia el nombre de la carpeta a `humanizar` y súbelo en la sección de skills, si tu plan y tu organización lo permiten.

**Actualizar:**

```bash
git -C ~/.claude/skills/humanizar pull
```

## Uso

Pídele a Claude en lenguaje natural:

- "Humaniza este texto: …"
- "Revisa este artículo con Humanizar y reescríbelo."
- "Audita este post sin reescribirlo, solo dime qué patrones tiene."
- "Humaniza `borrador.md` y guarda la versión final al lado."

Modos de trabajo:

| Modo | Qué entrega |
|---|---|
| Texto pegado (por defecto) | Patrones encontrados por código y versión final |
| Archivo | Reescribe el archivo (o guarda una copia `-humanizado`) y resume los cambios |
| Auditoría | Informe por código, fragmento, severidad y propuesta de corrección, sin reescribir |
| Embebido | Solo el texto final, para usarlo como paso dentro de otro flujo |

## Revisor automático

[`scripts/revisar.py`](scripts/revisar.py) revisa un texto con reglas. No necesita instalar nada (Python 3.10 o superior):

```bash
python3 scripts/revisar.py articulo.md
python3 scripts/revisar.py articulo.md --config humanizar.json
python3 scripts/revisar.py articulo.md --json
pbpaste | python3 scripts/revisar.py -
```

Ejemplo de salida:

```
  Humanizar · articulo.md
  227 palabras · 28 oraciones · promedio 8.1 palabras · máxima 22 · densidad 431.7 por 1000 palabras

  [HZ-01] (alta) Falsa exclusividad ("lo que casi nadie te dice"). Elimínala y da el dato directo.
        · línea 9: Lo que casi nadie te dice sobre los colchones es que
  [HZ-10] (alta) Contraste "no es X, es Y" / "no se trata de X, sino de Y". Límite: cero.
        · línea 11: Un buen colchón no es un gasto, es una inversión.
  [HZ-83] (alta) Posible referencia inventada. Verifica cada fuente antes de publicar.
        · línea 5: ISBN inválido: 978-3-16-148410-1
  ...
```

Qué hace:

- Avisos por código y severidad, con línea y fragmento.
- Densidad de patrones por cada 1000 palabras.
- Validación del dígito de control de ISBN, formato de DOI y enlaces de ejemplo.
- Salida en texto o JSON.
- Código de salida 1 si hay avisos de severidad alta (útil en CI o en flujos automáticos), 2 si hay un error de uso.

Lo que no hace: el revisor detecta lo que se puede detectar con reglas. El molde de párrafo, la simetría entre secciones o un aforismo nuevo los encuentra el modelo leyendo. Un texto sin avisos no está terminado hasta pasar esa lectura.

## Configuración por proyecto

Copia [`config-ejemplo.json`](config-ejemplo.json) como `humanizar.json` en la carpeta de tu proyecto:

```json
{
  "proyecto": "Nombre del cliente",
  "tratamiento": "tu",
  "prohibidas": ["revoluciona", "barato"],
  "permitidas": ["clave de acceso"],
  "oracion_promedio": [15, 22],
  "oracion_maxima": 35,
  "parrafo_max_oraciones": 4,
  "raya_permitida": false
}
```

| Campo | Para qué sirve |
|---|---|
| `prohibidas` | Términos vetados por el manual de marca. Se reportan con severidad alta. |
| `permitidas` | Términos que un patrón marcaría pero que el proyecto usa a propósito. |
| `tratamiento` | `tu`, `usted` o `vos`. Avisa si el texto mezcla tratamientos. |
| `oracion_promedio`, `oracion_maxima`, `parrafo_max_oraciones` | Límites de ritmo del manual de estilo. |
| `raya_permitida` | `true` solo si la voz del autor usa raya. |

## Cómo trabaja

1. Lee el texto y, si hay terminal, corre el revisor.
2. Escribe un borrador sin los patrones.
3. Audita el borrador con cuatro preguntas: qué sigue sonando a IA, si inventó algún dato, si quedó algún patrón del grupo A y si las fuentes citadas existen.
4. Entrega la versión final y revisa la ortografía (tildes, ñ, ¿ ¡, mayúsculas).

Reglas que no se negocian:

- Conserva toda la información del original.
- No inventa datos, cifras, fuentes, nombres ni fechas.
- Respeta la voz del autor. Si le das una muestra de tu escritura, imita tus hábitos.
- Elimina siempre los ganchos de falsa revelación (HZ-01 a HZ-04).

Puedes ver ejemplos completos de antes y después para blog, LinkedIn y correo comercial en [`ejemplos/antes-despues.md`](ejemplos/antes-despues.md).

## Preguntas frecuentes

**¿Sirve para engañar detectores de IA?**
No es su objetivo. Humanizar busca que el texto sea mejor para quien lo lee: más concreto, sin muletillas y sin datos inventados. Ningún detector es confiable, y un texto honesto sobre su proceso vale más que uno disfrazado.

**¿Funciona con español de España, México, Argentina o Colombia?**
Sí. Por defecto usa español neutro latinoamericano con tuteo. Si indicas el país, el público o le das una muestra de escritura, respeta su léxico, su tratamiento (vos, vosotros, usted) y sus regionalismos.

**¿Prohíbe la raya, los tríos o las listas?**
No. La raya es norma en los diálogos de narrativa, y una enumeración real de tres elementos está bien. Lo que delata es el uso automático y en racimo. La sección J del catálogo explica qué **no** hay que corregir.

**¿Sirve para textos de SEO?**
Sí. Conserva la keyword en la primera oración y en los encabezados, no toca tablas ni FAQ útiles y no castiga la repetición natural de un término.

**¿En qué se basa?**
En la guía *Signs of AI writing* del WikiProject AI Cleanup de Wikipedia (solo en inglés), adaptada al español y ampliada con patrones propios del idioma y de la escritura en redes y marketing en español.

## Estructura del repositorio

```
.
├── SKILL.md                    # instrucciones del skill
├── references/
│   ├── patrones.md             # catálogo de 86 patrones
│   └── vocabulario.md          # vocabulario inflado y alternativas
├── scripts/
│   └── revisar.py              # revisor automático
├── ejemplos/
│   └── antes-despues.md
├── config-ejemplo.json
└── tests/                      # pruebas del revisor
```

## Contribuir

Las contribuciones son bienvenidas, sobre todo patrones nuevos con ejemplos reales y reportes de falsos positivos. Lee [`CONTRIBUTING.md`](CONTRIBUTING.md) y usa las plantillas de issues.

## Créditos

- La estructura del skill (calibración de voz, regla de no inventar, ciclo de borrador, auditoría y versión final, modos de uso) se inspira en [blader/humanizer](https://github.com/blader/humanizer) (MIT, Copyright (c) 2025 Siqi Chen).
- Varias familias de patrones parten de [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing), del WikiProject AI Cleanup.
- El catálogo en español, el vocabulario, los patrones de falsa revelación, los calcos y errores de norma, la validación de referencias y el revisor automático son obra original de este proyecto.

## Licencia

[MIT](LICENSE) © 2026 JD Pulgarín
