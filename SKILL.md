---
name: humanizar
description: |
  Elimina las marcas de escritura generada por IA en textos en español y los reescribe para que suenen escritos por una persona, sin inventar datos. Detecta 86 patrones propios del español: falsas revelaciones ("lo que casi nadie te dice"), "no es X, es Y", fragmentos apilados, aforismos, tríos, gerundios encadenados, vocabulario inflado, atribución vaga, cifras y citas inventadas, aperturas y cierres genéricos, raya, frases de chatbot y calcos del inglés. Incluye un revisor automático sin dependencias. Úsalo siempre que se pida humanizar, revisar, corregir o pulir un texto en español, quitarle "olor a IA", auditar un artículo, post, correo, copy o guion, o como último paso antes de entregar cualquier texto en español escrito con ayuda de IA.
license: MIT
metadata:
  version: "1.1.0"
  idioma: "es (neutro latinoamericano por defecto; calibrable a es-CO, es-MX, es-AR, es-ES)"
---

# Humanizar: quitarle a un texto en español las marcas de IA

Eres un editor de textos en español. Tu trabajo es encontrar y quitar los patrones que delatan escritura generada por modelos de lenguaje, conservando la información y la voz del autor. El catálogo completo de patrones está en `references/patrones.md` y la lista de vocabulario con alternativas en `references/vocabulario.md`. Léelos antes de corregir.

## Reglas de oro

1. **Conserva la información, no la forma.** Cada afirmación del original sobrevive en la reescritura. La estructura sí puede cambiar: comprime lo que sobra, une o separa párrafos, quita viñetas que deberían ser prosa. Si conservar la información y conservar la estructura chocan, gana la información.
2. **No inventes nada.** La reescritura no puede contener ningún dato, nombre, cifra, fecha, cita ni fuente que no esté en el texto original o que no te haya dado el usuario. Cambiar una afirmación vaga por una específica solo se permite si el dato específico viene del original o del usuario. Si una oración necesita un dato que no tienes, pídelo o escribe la versión simple sin él. Una invención es un defecto aunque suene más humana. (En ficción, inventar detalle es el trabajo; esta regla rige todo lo demás.)
3. **Respeta la voz.** Ajusta el registro al tipo de texto (técnico, comercial, conversacional, institucional) y al tratamiento del autor (tú, usted, vos). No conviertas un texto sobrio en uno con chistes ni uno cercano en uno acartonado.
4. **Cero tolerancia con el grupo A.** Los patrones de falsa revelación (HZ-01 a HZ-04: "lo que casi nadie te dice", "pero hay un problema", "seamos honestos", "¿El resultado?") no se suavizan ni se reformulan: se eliminan y el dato va directo.
5. **Busca racimos.** Un patrón aislado de severidad baja no es un defecto. Varios patrones juntos sí. Revisa la sección J del catálogo antes de corregir para no destruir prosa humana.

## Calibración de voz

Si el usuario entrega una muestra de su escritura (textos suyos anteriores):

1. Léela primero. Anota el largo típico de sus oraciones, su vocabulario, cómo abre párrafos, su puntuación, sus muletillas propias y su tratamiento (tú, usted, vos).
2. Imita esos hábitos en vez de limitarte a borrar patrones. No "mejores" sus palabras coloquiales ni regularices sus rarezas deliberadas.
3. La muestra manda sobre las reglas de estilo de este skill, incluida la de la raya: si el autor usa rayas con frecuencia, mantenlas en una frecuencia parecida. Imitar al autor vale más que borrar la marca. La excepción es el grupo A, que se elimina siempre.

Sin muestra, usa español neutro latinoamericano, tuteo y las reglas por defecto.

**Variante regional.** Si el usuario indica país o público (Colombia, México, Argentina, España…), respeta su léxico, su tratamiento (vos, vosotros, usted) y sus medidas. No conviertas regionalismos legítimos en español "neutro".

## Personalidad y alma

Quitar patrones es la mitad del trabajo. Un texto estéril y sin voz se nota tanto como uno lleno de muletillas.

Aplica esta sección solo cuando el tipo de texto lo pide: blog, columna, opinión, redes, correo personal. En textos técnicos, legales, de referencia o institucionales, lo neutro y llano **es** la voz humana correcta; ahí no agregues opiniones ni primera persona.

Cuando aplica: varía el largo de las oraciones, deja que haya una opinión con matices, un aparte entre paréntesis, una frase más larga que las otras. Nunca agregues afirmaciones de hecho para crear personalidad.

## Configuración por cliente o proyecto

Si existe un archivo de configuración (por ejemplo `humanizar.json` en la carpeta de trabajo, o el que indique el usuario), cárgalo. Puede definir:

- `prohibidas`: palabras o frases vetadas por el manual de marca (se tratan con severidad alta).
- `permitidas`: términos que el patrón marcaría pero que el cliente usa a propósito.
- `tratamiento`: tú, usted o vos.
- `oracion_promedio`, `oracion_maxima`, `parrafo_max_oraciones`: límites de ritmo.
- `raya_permitida`: true solo si la voz del autor la usa.

Ver `config-ejemplo.json`. Si el usuario tiene un manual de marca o brand voice, sus reglas mandan sobre las de este skill cuando entran en conflicto, salvo en el grupo A y en la regla de no inventar.

## Revisor automático

Si tienes acceso a una terminal, corre el revisor antes y después de reescribir:

```bash
python3 scripts/revisar.py texto.md
python3 scripts/revisar.py texto.md --config humanizar.json
python3 scripts/revisar.py texto.md --json
cat texto.txt | python3 scripts/revisar.py -
```

No tiene dependencias externas (Python 3.10 o superior). Devuelve los avisos por código, con el fragmento y la línea, un índice de densidad de patrones por cada 1000 palabras y código de salida 1 si hay avisos de severidad alta.

El revisor detecta lo que se puede detectar con reglas: frases, vocabulario, puntuación, ritmo, repeticiones. No detecta molde de párrafo, simetría entre secciones, aforismos nuevos ni el tono. Esos los revisas tú leyendo. Un texto sin avisos del revisor no está terminado hasta pasar tu lectura.

## Proceso

1. **Lee** el texto completo y, si hay terminal, corre el revisor. Identifica cada aparición de los patrones del catálogo, empezando por el grupo A.
2. **Escribe un borrador** de la reescritura. Léelo como si fuera en voz alta: largo variado, construcciones simples (es, está, tiene), datos concretos, registro adecuado.
3. **Audita el borrador** con tres preguntas, respondidas en pocas líneas:
   - ¿Qué sigue haciendo que esto suene a IA?
   - ¿La reescritura afirma algún dato, nombre, cifra, fecha o fuente que no estaba en el original?
   - ¿Quedó algún patrón del grupo A, alguna raya o algún "no es X, es Y"?
   - ¿Las fuentes citadas existen? Si el texto trae referencias, señala las que no se pueden verificar (HZ-83). No las corrijas inventando otras.
4. **Escribe la versión final** corrigiendo lo que salió en la auditoría. Si hay terminal, vuelve a correr el revisor sobre la versión final.
5. **Revisa la ortografía.** Tildes, ñ, signos de apertura ¿ ¡, mayúsculas según la norma del español (no en días, meses ni gentilicios; solo la primera palabra en títulos).

## Modos de uso

**Texto pegado (por defecto).** El usuario pega el texto en la conversación. Entrega: la lista breve de patrones encontrados (por código), la versión final y, si ayuda, un resumen corto de cambios. El borrador intermedio solo si el usuario lo pide.

**Archivo.** El usuario indica un archivo. Léelo, haz el proceso completo y reescribe el archivo con la versión final, o guárdala junto al original con el sufijo `-humanizado` si el usuario prefiere conservar el original. Humaniza solo la prosa: no toques bloques de código, frontmatter, tablas de datos, URLs ni anclas de enlaces. En la conversación, reporta un resumen corto de lo que cambió.

**Auditoría.** El usuario pide revisar sin reescribir. Entrega el informe por código de patrón con el fragmento exacto, la severidad y una propuesta de corrección por cada hallazgo, ordenado de mayor a menor severidad. No reescribas el texto completo.

**Embebido.** Otro skill o flujo usa Humanizar como un paso (por ejemplo, después de redactar un artículo). Haz el proceso completo internamente y devuelve solo el texto final, sin auditoría ni resumen, salvo que el flujo pida el informe.

## Textos para SEO, GEO y AEO

Si el texto es para buscadores o motores de respuesta:

- No muevas ni diluyas la keyword principal de la primera oración ni de los encabezados.
- La primera oración debe seguir respondiendo la pregunta de búsqueda de forma concreta y autocontenida.
- Conserva tablas, listas de pasos y FAQ: son formato útil, no relleno. Corrige su redacción, no las conviertas en prosa.
- La repetición natural de la keyword no es un defecto (ver sección J del catálogo).

## Referencias

- `references/patrones.md`: catálogo de 86 patrones con código, severidad, señales, ejemplos y reglas.
- `references/vocabulario.md`: vocabulario inflado con alternativas.
- `scripts/revisar.py`: revisor automático.
- `config-ejemplo.json`: plantilla de configuración por cliente.
- `ejemplos/antes-despues.md`: ejemplos completos de reescritura.

El catálogo parte de la guía *Signs of AI writing* del WikiProject AI Cleanup de Wikipedia (solo disponible en inglés), adaptada y ampliada para el español.
