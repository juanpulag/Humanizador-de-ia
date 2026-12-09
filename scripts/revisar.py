#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Humanizar: revisor automático de patrones de escritura generada por IA en español.

Uso:
    python3 revisar.py texto.md
    python3 revisar.py texto.md --config humanizar.json
    python3 revisar.py texto.md --json
    cat texto.txt | python3 revisar.py -

Sin dependencias externas. Python 3.10 o superior.
Código de salida: 0 sin avisos de severidad alta, 1 si hay alguno, 2 si hay un error de uso.

Los códigos HZ-xx corresponden a references/patrones.md.
El revisor detecta lo que se puede detectar con reglas. La lectura humana sigue siendo obligatoria.
"""

import argparse
import json
import re
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict

PESO = {'alta': 3, 'media': 2, 'baja': 1}
ORDEN = {'alta': 0, 'media': 1, 'baja': 2}


# ----------------------------------------------------------------- utilidades

def plano(texto):
    """Minúsculas sin tildes, conservando la longitud carácter a carácter."""
    out = []
    for c in texto:
        base = unicodedata.normalize('NFD', c)[0]
        out.append(base.lower() if base else c)
    return ''.join(out)


def limpiar_inline(t):
    t = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', t)            # imágenes
    t = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t)          # enlaces markdown
    t = re.sub(r'\[\[([^\]|]+)\|[^\]]+\]\]', r'\1', t)      # enlaces [[ancla|url]]
    t = re.sub(r'https?://\S+', '', t)
    t = re.sub(r'`[^`]*`', '', t)
    t = t.replace('**', '').replace('__', '')
    return t


def oraciones(t):
    t = limpiar_inline(t)
    partes = re.split(r'(?<=[.!?…])\s+', t.strip())
    return [p.strip() for p in partes if p.strip()]


def palabras(t):
    return re.findall(r"[a-záéíóúüñA-ZÁÉÍÓÚÜÑ0-9]+", limpiar_inline(t))


# ------------------------------------------------------------------ lectura

class Documento:
    def __init__(self, crudo):
        self.lineas = []        # (numero, texto) de prosa revisable
        self.parrafos = []      # (linea_inicio, texto)
        self.vinetas = []       # (linea, texto)
        self.encabezados = []   # (linea, nivel, texto)
        self.secuencia = []     # bloques en orden: ('h'|'p'|'v', linea, texto)
        self.tablas = []        # (linea_inicio, numero_de_filas)
        self.crudas = []        # (numero, texto original) fuera de bloques de código
        self._leer(crudo)

    def _leer(self, crudo):
        lineas = crudo.splitlines()
        i = 0
        # frontmatter
        if lineas and lineas[0].strip() == '---':
            for j in range(1, len(lineas)):
                if lineas[j].strip() == '---':
                    i = j + 1
                    break
        en_codigo = False
        buf, buf_ini = [], None
        tabla_ini, tabla_filas = None, 0

        def cerrar_tabla():
            nonlocal tabla_ini, tabla_filas
            if tabla_ini is not None:
                self.tablas.append((tabla_ini, tabla_filas))
            tabla_ini, tabla_filas = None, 0

        def cerrar():
            nonlocal buf, buf_ini
            if buf:
                texto = ' '.join(buf).strip()
                self.parrafos.append((buf_ini, texto))
                self.secuencia.append(('p', buf_ini, texto))
            buf, buf_ini = [], None

        for n in range(i, len(lineas)):
            ln = lineas[n]
            s = ln.strip()
            num = n + 1
            if s.startswith('```') or s.startswith('~~~'):
                cerrar()
                en_codigo = not en_codigo
                continue
            if en_codigo:
                continue
            self.crudas.append((num, s))
            if not s.startswith('|'):
                cerrar_tabla()
            if not s or s == '---' or s.startswith('<!--'):
                cerrar()
                continue
            if s.startswith('|'):
                cerrar()
                if tabla_ini is None:
                    tabla_ini = num
                if not re.match(r'^\|[\s:|-]+\|?$', s):
                    tabla_filas += 1
                self.lineas.append((num, s))
                continue
            m = re.match(r'^(#{1,6})\s+(.*)$', s)
            if m:
                cerrar()
                self.encabezados.append((num, len(m.group(1)), m.group(2).strip()))
                self.secuencia.append(('h', num, m.group(2).strip()))
                self.lineas.append((num, m.group(2).strip()))
                continue
            m = re.match(r'^(?:[-*+]|\d+[.)])\s+(.*)$', s)
            if m:
                cerrar()
                self.vinetas.append((num, m.group(1)))
                self.secuencia.append(('v', num, m.group(1)))
                self.lineas.append((num, m.group(1)))
                continue
            if s.startswith('>'):
                s = s.lstrip('> ').strip()
            if buf_ini is None:
                buf_ini = num
            buf.append(s)
            self.lineas.append((num, s))
        cerrar()
        cerrar_tabla()

    def prosa(self):
        return [t for _, t in self.parrafos] + [t for _, t in self.vinetas]

    def texto_total(self):
        return '\n'.join(t for _, t in self.lineas)


# ----------------------------------------------------------- registro de avisos

class Registro:
    def __init__(self, permitidas):
        self.items = defaultdict(lambda: {'severidad': None, 'mensaje': '', 'hallazgos': []})
        self.permitidas = [plano(p) for p in permitidas]

    def agregar(self, codigo, severidad, mensaje, linea=None, fragmento=None):
        if fragmento and any(p and p in plano(fragmento) for p in self.permitidas):
            return
        it = self.items[codigo]
        it['severidad'] = severidad
        it['mensaje'] = mensaje
        if fragmento is not None:
            frag = fragmento.strip()
            if len(frag) > 120:
                frag = frag[:117] + '...'
            par = (linea, frag)
            if par not in it['hallazgos']:
                it['hallazgos'].append(par)

    def total_peso(self):
        return sum(PESO[v['severidad']] * max(1, len(v['hallazgos'])) for v in self.items.values())

    def hay_alta(self):
        return any(v['severidad'] == 'alta' for v in self.items.values())


# ------------------------------------------------------- patrones por expresión

# Cada entrada: código, severidad, mensaje, lista de regex (sobre texto en minúsculas sin tildes).
REGLAS = [
    ('HZ-01', 'alta', 'Falsa exclusividad ("lo que casi nadie te dice"). Elimínala y da el dato directo.', [
        r'\blo que (?:casi |muy |realmente )?(?:nadie|pocos|pocas|casi nadie)\b',
        r'\blo que (?:la mayoria|la gente|muchos|casi todos)(?: de la gente| de las personas)? (?:no |ignora|desconoce|hace mal|olvida|pasa por alto)',
        r'\b(?:casi )?nadie te (?:dice|dira|cuenta|contara|explica|explico|conto|dijo|ensena|ensenara|ha dicho|ha contado)\b',
        r'\blo que no te (?:dicen|cuentan|explican|ensenan|han dicho|han contado)\b',
        r'\bel secreto (?:mejor guardado|que (?:nadie|pocos|los expertos))',
        r'\bla verdad (?:incomoda|que nadie)\b',
        r'\bel error que (?:casi )?todos\b',
        r'\bcasi nadie\b',
        r'\bmuy pocos (?:saben|conocen|aplican|hacen|entienden|usan)\b',
        r'\bpocos saben\b',
    ]),
    ('HZ-02', 'alta', 'Giro de guion fabricado antes de un dato común.', [
        r'\bpero hay un (?:problema|detalle|truco|pero)\b',
        r'\baqui viene lo (?:interesante|bueno|importante|mejor)\b',
        r'\baqui (?:esta|es donde esta) (?:el truco|la clave|lo interesante|el secreto)\b',
        r'\baqui es donde (?:se pone|la cosa se pone)\b',
        r'\bel verdadero (?:punto|problema|secreto|truco) (?:es|esta)\b',
        r'\bla realidad es otra\b',
        r'\bpero eso no es todo\b',
        r'\by esto es lo importante\b',
        r'\bte (?:va a )?sorprender(?:a|an)\b',
        r'\blo que (?:viene|sigue) (?:a continuacion )?te (?:va a )?sorprender',
    ]),
    ('HZ-03', 'alta', 'Franqueza teatral antes de una afirmación normal.', [
        r'\bseamos (?:honestos|sinceros|claros|realistas)\b',
        r'\bhablemos claro\b',
        r'\bte lo digo sin rodeos\b',
        r'¿\s*(?:la verdad|sinceramente|honestamente|en serio)\s*\?',
        r'\b(?:alerta de )?spoiler\s*:',
        r'\bte voy a ser (?:sincer|honest)[oa]\b',
    ]),
    ('HZ-05', 'media', '"Imagina que…" como gancho.', [
        r'(?:^|[.!?]\s+)imagina\b',
        r'\bimagina por un momento\b',
        r'\bpiensalo asi\b',
        r'\bvisualiza esto\b',
    ]),
    ('HZ-06', 'media', 'Empatía de plantilla.', [
        r'\bno eres (?:el|la) unic[oa]\b',
        r'\bno estas sol[oa]\b',
        r'\ba todos nos ha pasado\b',
        r'\bseguro (?:que )?te ha pasado\b',
        r'\bsi estas leyendo esto\b',
        r'\bsi eres como la mayoria\b',
        r'\bsabemos lo (?:frustrante|dificil|agotador)\b',
    ]),
    ('HZ-07', 'alta', 'Promesa de transformación sin dato.', [
        r'\besto lo cambia todo\b',
        r'\bun antes y un despues\b',
        r'\bcambia(?:r|ra)? las reglas del juego\b',
        r'\brevoluciona(?:r|ra|ras)?\b',
        r'\btransforma(?:ra|r)? tu (?:vida|forma|manera)\b',
        r'\bal siguiente nivel\b',
        r'\bte cambiara la vida\b',
        r'\bnunca volveras a\b',
    ]),
    ('HZ-09', 'media', 'Urgencia o autoridad impostada en títulos y ganchos.', [
        r'\btodo lo que (?:necesitas|debes|tienes que) saber\b',
        r'\blo que necesitas saber\b',
        r'\bla guia definitiva\b',
        r'\bla unica guia\b',
        r'\bno cometas (?:este|estos) error',
    ]),
    ('HZ-10', 'alta', 'Contraste "no es X, es Y" / "no se trata de X, sino de Y". Límite: cero.', [
        r'\bno (?:es|son|era|fue) (?!solo\b|solamente\b|nada\b)[^.;:!?\n]{1,60}?(?:,|\.)\s*(?:es|son|era|fue)\b',
        r'\bno se trata (?:solo )?de [^.;:!?\n]{1,70}?(?:,|\.)\s*(?:se trata de|sino)\b',
        r'\bno (?:es|son) (?:un|una) [^.;:!?\n]{1,40}?,\s*(?:es|son) (?:un|una)\b',
        r'\bno (?:es|son|era) [^.;:!?\n]{1,60}?\bsino\b',
        r'\bmas que (?:un|una) [^.;:!?\n]{1,40}?,\s*es\b',
        r'\bno es un lujo\b',
    ]),
    ('HZ-11', 'media', '"No solo… sino también".', [
        r'\bno (?:solo|solamente|unicamente) [^.;:!?\n]{1,90}?\bsino\b',
    ]),
    ('HZ-12', 'alta', 'Quiasmo o antítesis decorativa.', [
        r'\bno se trata de \w+ mas\b[^.]{0,20}se trata de \w+ mejor\b',
        r'\bmenos \w+,\s*mas \w+\b',
        r'\bno es lo que \w+,\s*es como\b',
    ]),
    ('HZ-13', 'media', 'Negación de cola o lista de negaciones.', [
        r'\bsin \w+(?:\s\w+)?,\s*sin \w+',
        r',\s*sin (?:complicaciones|rodeos|letra (?:pequena|chiquita)|excusas|estres|enredos|preocupaciones|tramites)\s*[.!]',
    ]),
    ('HZ-18', 'alta', 'Aforismo que suena sabio sin agregar precisión.', [
        r'\bes (?:el|la) (?:idioma|lenguaje|moneda|arquitectura|alma|esencia|motor) de\b',
        r'\bel verdadero lujo\b',
        r'\bes el nuevo \w+\b',
        r'\bse convierte en una trampa\b',
        r'\bes (?:el|un) reflejo de tu\b',
    ]),
    ('HZ-26', 'alta', 'Énfasis en trascendencia. Di qué hace y con qué efecto.', [
        r'\bjuega(?:n)? un papel (?:fundamental|crucial|clave|esencial|importante|vital|determinante)\b',
        r'\bdesempena(?:n)? un (?:rol|papel) (?:fundamental|crucial|clave|esencial|importante|vital)\b',
        r'\bes (?:un|el) pilar (?:de|fundamental)\b',
        r'\bpiedra angular\b',
        r'\bmarca(?:r|ndo)? un hito\b',
        r'\bsienta(?:n)? las bases\b',
        r'\bhuella (?:imborrable|indeleble)\b',
        r'\bes un testimonio de\b',
        r'\brefleja(?:n)? (?:el|su|nuestro) compromiso\b',
        r'\bsubraya(?:n)? la importancia\b',
        r'\bpone(?:n)? de manifiesto\b',
        r'\bde vital importancia\b',
    ]),
    ('HZ-27', 'alta', 'Verbos de exploración y metáforas de viaje.', [
        r'\bsumerg(?:e|i)(?:rse|rnos|rte|mos|te)?\b',
        r'\bnos sumergimos\b',
        r'\badentr(?:a|e)(?:rse|rnos|rte|mos|te)?\b',
        r'\bprofundiza(?:r|remos|mos)? en\b',
        r'\bdesentran(?:ar|aremos|amos|a)\b',
        r'\bnaveg(?:ar|a|amos) (?:por|el|la|los|las|en) (?:mundo|universo|panorama|complejidad|mar|laberinto)',
        r'\bembarcar(?:se|nos|te) en\b',
        r'\btu (?:viaje|travesia|camino) hacia\b',
        r'\bel camino hacia\b',
        r'\bun recorrido por\b',
        r'\bfascinante mundo\b',
        r'\bmundo de posibilidades\b',
    ]),
    ('HZ-29', 'media', 'Cópula evitada. Prefiere "es", "está" o "tiene".', [
        r'\bse erige(?:n)? como\b',
        r'\bse posiciona(?:n)? como\b',
        r'\bse consolida(?:n)? como\b',
        r'\bfunge(?:n)? como\b',
        r'\bse presenta(?:n)? como (?:una|un) (?:opcion|alternativa|solucion)\b',
    ]),
    ('HZ-31', 'media', 'Muletillas de transición que se pueden borrar.', [
        r'\bcabe (?:destacar|senalar|mencionar|resaltar|recordar)\b',
        r'\bes (?:importante|fundamental|clave|esencial|crucial) (?:senalar|destacar|tener en cuenta|recordar|mencionar|entender|comprender)\b',
        r'\bvale la pena (?:mencionar|destacar|senalar|recordar)\b',
        r'\bno esta de mas\b',
        r'\bdicho esto\b',
        r'\ben este sentido\b',
        r'\ben ultima instancia\b',
        r'\bal fin y al cabo\b',
        r'\bsin mas preambulos?\b',
    ]),
    ('HZ-36', 'media', 'Cobertura excesiva. Una cautela basta.', [
        r'\bpodria potencialmente\b',
        r'\ben cierta medida podria\b',
        r'\bparecer(?:ia|a) ser que\b',
        r'\bpodria llegar a (?:ser )?posiblemente\b',
        r'\bde alguna manera u otra\b',
    ]),
    ('HZ-37', 'alta', 'Atribución vaga. Nombra la fuente con año o elimina la afirmación.', [
        r'\blos expertos (?:coinciden|senalan|recomiendan|aseguran|afirman|sugieren|dicen|advierten)\b',
        r'\b(?:diversos|numerosos|varios|multiples|muchos) estudios\b',
        r'\bestudios (?:demuestran|sugieren|indican|revelan|muestran|confirman)\b',
        r'\binvestigaciones recientes\b',
        r'\bsegun (?:los )?especialistas\b',
        r'\bla ciencia (?:dice|demuestra|confirma)\b',
        r'\bse ha (?:comprobado|demostrado) que\b',
        r'\besta (?:documentado|demostrado|comprobado) que\b',
        r'\bla evidencia (?:sugiere|indica|muestra)\b',
    ]),
    ('HZ-39', 'alta', 'Relleno especulativo o referencia a fecha de corte.', [
        r'\baunque no (?:hay|existe) (?:mucha )?informacion\b',
        r'\bsegun la informacion disponible\b',
        r'\bhasta (?:la fecha de )?mi (?:ultima actualizacion|fecha de corte)\b',
        r'\btodo indica que\b',
        r'\bse cree que\b',
    ]),
    ('HZ-40', 'media', 'Énfasis en notoriedad sin contexto.', [
        r'\breconocid[oa]s? (?:por|en) (?:medios|la prensa)\b',
        r'\bmedios nacionales e internacionales\b',
        r'\bpresencia (?:activa )?en redes sociales\b',
    ]),
    ('HZ-42', 'media', 'Consenso fabricado.', [
        r'\btodos sabemos que\b',
        r'\bes bien sabido que\b',
        r'\bcomo todos (?:sabemos|saben)\b',
        r'\bes de conocimiento (?:general|comun|publico)\b',
    ]),
    ('HZ-44', 'media', 'Contexto global genérico (frase de apertura de cualquier marca).', [
        r'\ben la era (?:digital|moderna|actual|de la informacion)\b',
        r'\ben (?:el|un) mundo (?:actual|cada vez mas|tan|moderno|globalizado|acelerado)\b',
        r'\bdesde tiempos inmemoriales\b',
        r'\ba lo largo de la historia\b',
        r'\besta en constante evolucion\b',
    ]),
    ('HZ-46', 'alta', 'Anuncio de lo que viene en vez de decirlo.', [
        r'\ben este (?:articulo|post|texto|blog|video|hilo) (?:te )?(?:contamos|explicamos|vamos a|veremos|exploraremos|descubriras|aprenderas|te mostramos|encontraras)\b',
        r'\b(?:a continuacion|enseguida) (?:te )?(?:presentamos|mostramos|explicamos|contamos|veremos|encontraras)\b',
        r'\b(?:veamos|exploremos|descubramos|analicemos|repasemos|empecemos|comencemos)\b',
        r'\bvamos a (?:ver|explorar|descubrir|analizar|repasar)\b',
        r'\bcomo veremos (?:mas adelante|a continuacion)?\b',
        r'\ben (?:el|la) (?:siguiente|proxim[oa]) (?:apartado|seccion)\b',
        r'\bte explicamos todo\b',
    ]),
    ('HZ-49', 'alta', 'Cierre que resume lo ya dicho.', [
        r'(?:^|[.!?]\s+)en (?:conclusion|resumen|sintesis|definitiva)\b',
        r'\bcomo hemos visto\b',
        r'\bpara concluir\b',
        r'\ben pocas palabras,',
    ]),
    ('HZ-50', 'alta', 'Cierre positivo genérico.', [
        r'\bel futuro (?:es|se ve|luce) (?:prometedor|brillante)\b',
        r'\b(?:tu cuerpo|tu espalda|tu bolsillo|tu familia) te lo agradecera\b',
        r'\bel descanso que (?:te )?mereces\b',
        r'\blo que (?:te )?mereces\b',
        r'\brecuerda que lo (?:mas )?importante es\b',
        r'\bsin duda,? vale la pena\b',
    ]),
    ('HZ-51', 'media', 'Sección de "desafíos y perspectivas" de plantilla.', [
        r'\ba pesar de (?:estos|estas|sus|los|las) (?:desafios|retos|dificultades|obstaculos)\b',
        r'\benfrenta (?:varios|diversos|algunos|importantes) (?:desafios|retos)\b',
    ]),
    ('HZ-68', 'alta', 'Frase de asistente pegada en el texto.', [
        r'(?:^|[.!?]\s+)¡\s*(?:claro|por supuesto|con gusto|desde luego)\b',
        r'\baqui tienes\b',
        r'\ba continuacion te presento\b',
        r'\bespero (?:que esto te sea|haberte|que te sea|que le sea) (?:util|ayudado|de ayuda)',
        r'\bno dudes en (?:contactar|escribir|preguntar|consultar)',
        r'\bdejame saber si\b',
        r'\bsi necesitas (?:algo mas|mas informacion|ayuda adicional)\b',
    ]),
    ('HZ-69', 'alta', 'Tono servil.', [
        r'\b(?:excelente|muy buena|gran|buenisima) pregunta\b',
        r'\b(?:excelente|muy buena) observacion\b',
        r'\btienes toda la razon\b',
    ]),
    ('HZ-70', 'alta', 'Referencia al propio modelo.', [
        r'\bcomo (?:un )?modelo de lenguaje\b',
        r'\bcomo (?:una )?(?:ia|inteligencia artificial),',
        r'\bno tengo acceso a (?:informacion|internet|datos) en tiempo real\b',
    ]),
    ('HZ-71', 'alta', 'Placeholder sin llenar.', [
        r'\[(?:nombre|insertar|inserte|tu |su |empresa|dato|fecha|cliente|producto|ciudad|marca)[^\]]*\]',
        r'\blorem ipsum\b',
        r'\bxx\s?%',
    ]),
    ('HZ-72', 'media', 'Oferta de continuación al final de un texto publicable.', [
        r'\bte gustaria que (?:profundice|amplie|desarrolle|te explique)\b',
        r'\bpuedo ayudarte (?:con|a)\b',
        r'\bquieres que (?:te )?(?:prepare|redacte|amplie|profundice)\b',
    ]),
    ('HZ-76', 'media', '"A nivel de" o "en base a". Usa "en" o "con base en / según".', [
        r'\ba nivel (?:de )?(?:comodidad|precio|calidad|salud|usuario|tecnico|personal|general|empresa|marca|producto)\b',
        r'\ben base a\b',
    ]),
    ('HZ-77', 'baja', 'Galicismo "es por esto que" / "fue entonces que".', [
        r'\bes por (?:esto|eso|ello|esta razon) que\b',
        r'\bfue (?:entonces|asi|alli|ahi) que\b',
    ]),
    ('HZ-78', 'media', 'Falso amigo o calco del inglés.', [
        r'\beventualmente\b',
        r'\baplic(?:ar|o|a|aste) (?:para|a) (?:un |una |el |la )?(?:empleo|trabajo|beca|cargo|visa|vacante|puesto|credito)\b',
        r'\bhac(?:e|er|en) sentido\b',
        r'\bla data\b',
    ]),
]

# Listas por conteo (aparecen muchas veces en texto humano: cuentan por acumulación)
RELLENO = ['clave', 'fundamental', 'crucial', 'esencial', 'vital', 'primordial', 'imprescindible',
           'indispensable', 'integral', 'robusto', 'robusta', 'optimo', 'optima', 'holistico', 'holistica',
           'sinergia', 'paradigma', 'panorama', 'ecosistema', 'entramado', 'abanico', 'amplia gama',
           'sin precedentes', 'de vanguardia', 'innovador', 'innovadora', 'disruptivo', 'disruptiva',
           'revolucionario', 'revolucionaria', 'potenciar', 'potencia tu', 'optimizar', 'maximizar',
           'impulsar', 'fomentar', 'empoderar', 'empodera']

PUBLICIDAD = ['la solucion perfecta', 'ideal para', 'perfecto para', 'perfecta para', 'calidad excepcional',
              'experiencia unica', 'inigualable', 'incomparable', 'de primer nivel', 'impresionante',
              'asombroso', 'asombrosa', 'increible', 'fascinante', 'en el corazon de', 'enclavado',
              'enclavada', 'de ensueno']

GERUNDIOS = ['permitiendo', 'logrando', 'garantizando', 'reflejando', 'favoreciendo', 'contribuyendo',
             'generando', 'brindando', 'ofreciendo', 'destacando', 'promoviendo', 'facilitando',
             'asegurando', 'potenciando', 'convirtiendose', 'posicionandose', 'consolidandose',
             'impulsando', 'fomentando', 'proporcionando', 'optimizando', 'maximizando']

ABSOLUTOS = ['sin duda', 'sin lugar a dudas', 'definitivamente', 'absolutamente', 'indudablemente',
             'garantizado', 'cien por ciento', '100 %', '100%']

ADVERBIOS = ['realmente', 'verdaderamente', 'significativamente', 'notablemente', 'considerablemente',
             'increiblemente', 'extremadamente', 'sumamente', 'enormemente', 'profundamente',
             'particularmente', 'especialmente']

DIAS_MESES_IDIOMAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo',
                      'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto',
                      'Septiembre', 'Setiembre', 'Octubre', 'Noviembre', 'Diciembre',
                      'Español', 'Inglés', 'Francés', 'Portugués', 'Alemán', 'Italiano']

PREGUNTA_GANCHO = ['resultado', 'razon', 'respuesta', 'problema', 'clave', 'mejor', 'truco', 'secreto',
                   'porque', 'por que', 'como', 'consecuencia', 'diferencia', 'solucion', 'motivo',
                   'conclusion', 'peor', 'objetivo', 'idea', 'beneficio']

PALABRAS_MENORES = {'de', 'del', 'la', 'el', 'los', 'las', 'y', 'o', 'u', 'e', 'en', 'a', 'al', 'con',
                    'por', 'para', 'un', 'una', 'que', 'tu', 'su', 'mi', 'sin', 'sobre', 'entre', 'vs', 'se'}

EMOJI = re.compile('[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\U00002B50\U00002B06\U0000203C\U00002049]')
UNICODE_RARO = re.compile('[\u2192\u21D2\u2794\u279C\u27A1\u2713\u2714\u2717\u2718\u2248\u2265\u2264\u25B6\u25BA\u2605\u2606\u2022\u25CF\u2460-\u2473]')


# ------------------------------------------------------------------- chequeos

def chequear_reglas(doc, reg):
    for num, texto in doc.lineas:
        tl = plano(limpiar_inline(texto))
        for codigo, sev, msg, patrones in REGLAS:
            tramos = []
            for p in patrones:
                for m in re.finditer(p, tl):
                    if any(m.start() < b and a < m.end() for a, b in tramos):
                        continue
                    tramos.append((m.start(), m.end()))
                    ini = max(0, m.start() - 25)
                    fin = min(len(texto), m.end() + 35)
                    frag = limpiar_inline(texto)[ini:fin]
                    reg.agregar(codigo, sev, msg, num, frag)


def chequear_conteos(doc, reg):
    total = plano(limpiar_inline(doc.texto_total()))

    def contar(lista):
        c = Counter()
        for w in lista:
            n = len(re.findall(r'(?<![a-z])' + re.escape(w) + r'(?![a-z])', total))
            if n:
                c[w] = n
        return c

    c = contar(RELLENO)
    if sum(c.values()) >= 3:
        reg.agregar('HZ-25', 'media', f'Vocabulario de importancia acumulado ({sum(c.values())} apariciones). '
                    'Borra o reemplaza (ver vocabulario.md).', None,
                    ', '.join(f'{k} ×{v}' for k, v in c.most_common()))
    c = contar(PUBLICIDAD)
    if sum(c.values()) >= 2:
        reg.agregar('HZ-28', 'media', 'Lenguaje publicitario.', None,
                    ', '.join(f'{k} ×{v}' for k, v in c.most_common()))
    c = contar(GERUNDIOS)
    if len(c) >= 3:
        reg.agregar('HZ-30', 'alta', f'{len(c)} gerundios de relleno distintos. Parte la oración.', None,
                    ', '.join(c.keys()))
    c = contar(ABSOLUTOS)
    if sum(c.values()) >= 2:
        reg.agregar('HZ-35', 'media', 'Absolutismos.', None, ', '.join(f'{k} ×{v}' for k, v in c.most_common()))
    elif sum(c.values()) == 1:
        reg.agregar('HZ-35', 'baja', 'Un absolutismo. Revisa si el texto lo sostiene.', None, ', '.join(c.keys()))

    n_atraves = len(re.findall(r'\ba traves de\b|\bmediante\b', total))
    if n_atraves >= 3:
        reg.agregar('HZ-82', 'baja', f'"A través de" o "mediante" {n_atraves} veces.', None, None)

    n_pasivas = re.findall(r'\b(?:fue|fueron|es|son|ha sido|han sido|sera|seran)\s+\w+(?:ado|ada|ados|adas|ido|ida|idos|idas)\s+por\b', total)
    if len(n_pasivas) >= 2:
        reg.agregar('HZ-73', 'media', f'{len(n_pasivas)} pasivas con "ser… por". Prefiere activa o pasiva refleja.',
                    None, '; '.join(n_pasivas[:4]))


def chequear_frases_ad_hoc(doc, reg):
    for num, texto in doc.lineas:
        limpio = limpiar_inline(texto)
        tl = plano(limpio)

        # HZ-04 pregunta corta respondida enseguida
        for m in re.finditer(r'¿\s*((?:[\w]+\s){0,2}[\w]+)\s*\?\s+\S', tl):
            if any(k in m.group(1) for k in PREGUNTA_GANCHO):
                reg.agregar('HZ-04', 'alta', 'Pregunta corta que el texto responde enseguida ("¿El resultado? …").',
                            num, limpio[m.start():m.end() + 40])

        # HZ-14 falso rango sin números
        for m in re.finditer(r'\bdesde ([^.,;:\n]{3,50}?) hasta ([^.,;:\n]{3,50})', tl):
            if not re.search(r'\d', m.group(0)):
                reg.agregar('HZ-14', 'media', 'Falso rango "desde X hasta Y" entre cosas que no están en una escala.',
                            num, limpio[m.start():m.end()])

        # HZ-38 cifras redondas sin fuente
        for m in re.finditer(r'\b\d{1,3}(?:[.,]\d+)?\s?%\s+de (?:los|las|la) (?:personas|gente|colombianos|mexicanos|usuarios|adultos|consumidores|poblacion|mujeres|hombres|clientes)\b|\b\d+ de cada \d+\b', tl):
            if not re.search(r'\bsegun\b|\bfuente\b|\(\s*\d{4}\s*\)|\bde acuerdo con\b', tl):
                reg.agregar('HZ-38', 'alta', 'Cifra sin fuente en la misma oración. Agrega la fuente o quítala.',
                            num, limpio[max(0, m.start() - 20):m.end() + 30])

        # HZ-59 raya y semirraya
        for m in re.finditer('\u2014|\u2013| -- ', limpio):
            if m.group(0) == '\u2013':
                antes, despues = limpio[max(0, m.start() - 1):m.start()], limpio[m.end():m.end() + 1]
                if antes.isdigit() and despues.isdigit():
                    continue
            reg.agregar('HZ-59', 'alta', 'Raya o semirraya como inciso. Usa coma, punto, dos puntos o paréntesis.',
                        num, limpio[max(0, m.start() - 30):m.end() + 30])

        # HZ-61 emojis y HZ-62 Unicode raro
        if EMOJI.search(texto):
            reg.agregar('HZ-61', 'media', 'Emojis decorativos.', num, texto)
        if UNICODE_RARO.search(texto):
            reg.agregar('HZ-62', 'media', 'Símbolos Unicode poco habituales en prosa (flechas, checks, viñetas).', num, texto)

        # HZ-64 signos de apertura ausentes
        for sent in oraciones(texto):
            if sent.endswith('?') and '¿' not in sent:
                reg.agregar('HZ-64', 'alta', 'Falta el signo de apertura (¿ o ¡). En español es obligatorio.', num, sent)
            if sent.endswith('!') and '¡' not in sent:
                reg.agregar('HZ-64', 'alta', 'Falta el signo de apertura (¿ o ¡). En español es obligatorio.', num, sent)

        # HZ-75 "el mismo" como pronombre
        for m in re.finditer(r'\b(?:el|la|los|las) mism[oa]s?(?=\s*[.,;:)]|\s*$)', tl):
            reg.agregar('HZ-75', 'media', '"El mismo / la misma" como pronombre. Usa lo, la, este, ese.',
                        num, limpio[max(0, m.start() - 40):m.end()])

        # HZ-79 mayúsculas a la inglesa
        for w in DIAS_MESES_IDIOMAS:
            for m in re.finditer(r'\b' + w + r'\b', limpio):
                previo = limpio[:m.start()].rstrip()
                if previo and previo[-1] not in '.!?¿¡:"«(':
                    reg.agregar('HZ-79', 'alta', 'Mayúscula en día, mes o idioma a mitad de oración.',
                                num, limpio[max(0, m.start() - 25):m.end() + 10])


def chequear_ritmo(doc, reg, cfg):
    prosa = doc.prosa()
    todas = [s for t in prosa for s in oraciones(t)]
    largos = [len(palabras(s)) for s in todas if palabras(s)]

    # HZ-17 fragmentos apilados: tres o más oraciones seguidas de 6 palabras o menos en un párrafo
    for num, p in doc.parrafos:
        ss = oraciones(p)
        racha = []
        for s in ss:
            if 0 < len(palabras(s)) <= 6:
                racha.append(s)
                if len(racha) == 3:
                    reg.agregar('HZ-17', 'alta', 'Fragmentos cortos apilados para fabricar remate.', num, ' '.join(racha))
            else:
                racha = []

    # HZ-15 anáfora: tres oraciones seguidas con la misma primera palabra
    for num, p in doc.parrafos:
        ss = oraciones(p)
        primeras = [plano(palabras(s)[0]) if palabras(s) else '' for s in ss]
        for i in range(len(primeras) - 2):
            if primeras[i] and primeras[i] == primeras[i + 1] == primeras[i + 2]:
                reg.agregar('HZ-15', 'media', 'Tres oraciones seguidas empiezan igual (anáfora fabricada).',
                            num, ' '.join(ss[i:i + 3]))
                break

    # HZ-19 tríos
    trios = []
    for num, t in doc.parrafos + doc.vinetas:
        for s in oraciones(t):
            m = re.search(r'([^,.;:()]+),\s*([^,.;:()]+)\s+\b[yoe]\b\s+([^,.;:()]+)', s)
            if not m:
                continue
            items = [i.strip() for i in m.groups()]
            if any(len(i.split()) > 4 or not i for i in items):
                continue
            if s[:m.start()].rstrip().endswith(','):
                continue
            trios.append((num, s))
    n_pal = max(1, len(palabras(' '.join(prosa))))
    limite = max(2, n_pal // 400)
    if len(trios) > limite:
        reg.agregar('HZ-19', 'media', f'{len(trios)} tríos cortos para {n_pal} palabras. Máximo uno cada dos secciones.')
        for num, s in trios[:6]:
            reg.agregar('HZ-19', 'media', reg.items['HZ-19']['mensaje'], num, s)

    # HZ-23 cadencia plana
    if len(largos) >= 15:
        media = statistics.mean(largos)
        desv = statistics.pstdev(largos)
        if media and desv / media < 0.30:
            reg.agregar('HZ-23', 'baja', f'Cadencia plana: las oraciones tienen largo muy parecido '
                        f'(promedio {media:.1f}, variación {desv / media:.2f}). Alterna cortas y largas.')

    # Límites de configuración
    if largos:
        prom = statistics.mean(largos)
        rango = cfg.get('oracion_promedio')
        lo, hi = (rango[0], rango[1]) if isinstance(rango, list) and len(rango) == 2 else (None, None)
        if lo and hi and not (lo - 0.5 <= prom <= hi + 0.5):
            reg.agregar('CFG-RITMO', 'media', f'Promedio de {prom:.1f} palabras por oración. El rango del proyecto es {lo} a {hi}.')
        tope = cfg.get('oracion_maxima')
        if tope:
            for num, t in doc.parrafos + doc.vinetas:
                for s in oraciones(t):
                    if len(palabras(s)) > tope:
                        reg.agregar('CFG-RITMO', 'media', f'Oración de más de {tope} palabras.', num, s)
        tope_p = cfg.get('parrafo_max_oraciones')
        if tope_p:
            for num, p in doc.parrafos:
                if len(oraciones(p)) > tope_p:
                    reg.agregar('CFG-RITMO', 'media', f'Párrafo de más de {tope_p} oraciones.', num, p)

    # HZ-24 dos puntos dramáticos en prosa
    dramaticos = []
    for num, p in doc.parrafos:
        for s in oraciones(p):
            if re.search(r'\w:\s+\w', s) and not re.search(r'\d:\d', s):
                dramaticos.append((num, s))
    if len(dramaticos) > 4:
        msg = f'{len(dramaticos)} dos puntos usados como redoble en prosa. Techo orientativo: 4.'
        for num, s in dramaticos[:5]:
            reg.agregar('HZ-24', 'media', msg, num, s)

    # HZ-33 adverbios en -mente por párrafo
    for num, p in doc.parrafos:
        tp = plano(p)
        n = sum(len(re.findall(r'\b' + a + r'\b', tp)) for a in ADVERBIOS)
        if n > 2:
            reg.agregar('HZ-33', 'baja', 'Más de dos adverbios intensificadores en -mente en un párrafo.', num, p)


def chequear_estructura(doc, reg):
    # HZ-44 apertura genérica y HZ-45 definición de diccionario
    if doc.parrafos:
        num, p0 = doc.parrafos[0]
        t0 = plano(p0)
        genericas = ['hoy en dia', 'en la actualidad', 'el mundo del', 'el mundo de la', 'es uno de los pilares',
                     'en los ultimos anos']
        hits = [g for g in genericas if g in t0[:160]]
        if hits:
            reg.agregar('HZ-44', 'alta', 'La apertura usa contexto global genérico.', num, p0[:120])
        if re.search(r'^\W*(?:el|la|los|las)?\s*\w+(?:\s\w+)?\s+se define como\b|^\W*segun la rae\b', t0):
            reg.agregar('HZ-45', 'media', 'Arranque con definición de diccionario.', num, p0[:120])

    # HZ-47 encabezado fragmentado
    seq = doc.secuencia
    for i in range(len(seq) - 1):
        if seq[i][0] == 'h' and seq[i + 1][0] == 'p':
            ss = oraciones(seq[i + 1][2])
            if len(ss) == 1 and len(palabras(ss[0])) <= 6 and i + 2 < len(seq) and seq[i + 2][0] == 'p':
                reg.agregar('HZ-47', 'media', 'Encabezado seguido de una línea que solo lo repite.',
                            seq[i + 1][1], seq[i][2] + ' / ' + ss[0])

    # HZ-48 párrafos que cierran con pregunta retórica (fuera de la FAQ)
    en_faq = False
    for tipo, num, texto in seq:
        if tipo == 'h':
            en_faq = bool(re.search(r'frecuentes|faq', plano(texto)))
            continue
        if tipo == 'p' and not en_faq and texto.strip().endswith('?'):
            ss = oraciones(texto)
            if len(ss) > 1:
                reg.agregar('HZ-48', 'media', 'Párrafo que cierra con pregunta retórica.', num, ss[-1])

    # HZ-54 viñetas con molde idéntico
    if len(doc.vinetas) >= 4:
        con_etiqueta = sum(1 for _, v in doc.vinetas if re.match(r'^\*\*[^*]+\*\*\s*:?', v))
        if con_etiqueta == len(doc.vinetas):
            reg.agregar('HZ-54', 'media', f'Las {len(doc.vinetas)} viñetas usan el mismo molde de etiqueta en negrita.')

    # HZ-55 encabezados con mayúscula en cada palabra
    for num, nivel, t in doc.encabezados:
        ws = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", t)
        cont = [w for w in ws[1:] if w.lower() not in PALABRAS_MENORES]
        if len(cont) >= 2 and not t.isupper():
            mayus = sum(1 for w in cont if w[0].isupper())
            if mayus >= 2 and mayus / len(cont) >= 0.6:
                reg.agregar('HZ-55', 'alta', 'Encabezado con mayúscula en cada palabra. En español solo la primera y los nombres propios.',
                            num, t)

    # HZ-60 negritas sueltas en párrafos
    sueltas = []
    for num, p in doc.parrafos:
        for m in re.finditer(r'\*\*(.+?)\*\*', p):
            if len(m.group(1).split()) < 6:
                sueltas.append((num, m.group(1)))
    if len(sueltas) > 2:
        for num, s in sueltas[:6]:
            reg.agregar('HZ-60', 'media', f'{len(sueltas)} negritas sueltas dentro de párrafos.', num, s)

    # HZ-67 exclamaciones en serie
    excl = [(n, s) for n, t in doc.parrafos for s in oraciones(t) if s.endswith('!')]
    if len(excl) > 2:
        for n, s in excl[:5]:
            reg.agregar('HZ-67', 'media', f'{len(excl)} exclamaciones en prosa.', n, s)

    # HZ-22 arranque uniforme de párrafos
    tipos = []
    for _, p in doc.parrafos:
        w = palabras(p)
        tipos.append('art' if w and plano(w[0]) in ('el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas') else 'otro')
    racha = 1
    for i in range(1, len(tipos)):
        racha = racha + 1 if tipos[i] == tipos[i - 1] == 'art' else 1
        if racha == 3:
            reg.agregar('HZ-22', 'baja', 'Tres o más párrafos seguidos empiezan con artículo.', doc.parrafos[i][0],
                        doc.parrafos[i][1][:80])
            break

    # HZ-57 secuencias de 8 palabras repetidas
    ws = [plano(w) for w in palabras(' '.join(doc.prosa()))]
    n = 8
    c = Counter(' '.join(ws[i:i + n]) for i in range(max(0, len(ws) - n + 1)))
    rep = [g for g, k in c.items() if k > 1]
    if rep:
        for g in rep[:5]:
            reg.agregar('HZ-57', 'media', f'{len(rep)} secuencia(s) de {n} palabras repetidas en el texto.', None, g)


def isbn_valido(cad):
    d = re.sub(r'[^0-9Xx]', '', cad).upper()
    if len(d) == 10:
        if not d[:9].isdigit() or not (d[9].isdigit() or d[9] == 'X'):
            return False
        total = sum((10 - i) * int(c) for i, c in enumerate(d[:9])) + (10 if d[9] == 'X' else int(d[9]))
        return total % 11 == 0
    if len(d) == 13 and d.isdigit():
        total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d[:12]))
        return (10 - total % 10) % 10 == int(d[12])
    return False


ENCABEZADOS_PLANTILLA = ['conclusion', 'conclusiones', 'conclusiones finales', 'reflexiones finales',
                         'reflexion final', 'por que es importante', 'puntos clave', 'resumen',
                         'en resumen', 'desafios y oportunidades', 'retos y oportunidades',
                         'consideraciones finales', 'palabras finales', 'para cerrar']


def chequear_fuentes_y_formato(doc, reg):
    for num, s in doc.crudas:
        sl = plano(s)
        # HZ-83 ISBN con dígito de control inválido
        for m in re.finditer(r'isbn(?:-1[03])?\s*:?\s*([0-9xX][0-9xX\-\s]{8,16}[0-9xX])', sl):
            if not isbn_valido(m.group(1)):
                reg.agregar('HZ-83', 'alta', 'Posible referencia inventada. Verifica cada fuente antes de publicar.',
                            num, 'ISBN inválido: ' + m.group(1).strip())
        # DOI con formato imposible
        for m in re.finditer(r'\bdoi\s*:?\s*(\S+)', sl):
            valor = m.group(1)
            if 'doi.org' in valor:
                valor = valor.split('doi.org/')[-1]
            if not re.match(r'10\.\d{4,9}/\S+', valor):
                reg.agregar('HZ-83', 'alta', 'Posible referencia inventada. Verifica cada fuente antes de publicar.',
                            num, 'DOI con formato inválido: ' + m.group(1))
        # Enlaces de ejemplo
        for m in re.finditer(r'https?://(?:www\.)?(?:ejemplo|example|tusitio|misitio|dominio)\.(?:com|org|co|net)\S*', sl):
            reg.agregar('HZ-83', 'alta', 'Posible referencia inventada. Verifica cada fuente antes de publicar.',
                        num, 'Enlace de ejemplo: ' + m.group(0))
        # Estudio de universidad sin año ni título
        for m in re.finditer(r'\bun (?:estudio|informe|reporte|analisis) (?:reciente )?(?:de|realizado por) la universidad de \w+', sl):
            if not re.search(r'\b(?:19|20)\d{2}\b', sl):
                reg.agregar('HZ-83', 'alta', 'Posible referencia inventada. Verifica cada fuente antes de publicar.',
                            num, s[m.start():m.end() + 40])
        # HZ-86 línea de asunto pegada
        if re.match(r'^(?:\*\*)?(?:asunto|subject)\s*:', sl):
            reg.agregar('HZ-86', 'alta', 'Línea de asunto pegada en el texto ("Asunto:").', num, s)

    # HZ-84 tablas de una o dos filas de datos
    for num, filas in doc.tablas:
        if 0 < filas <= 3:
            reg.agregar('HZ-84', 'baja', 'Tabla con muy pocas filas. Revisa si se lee mejor como oración.',
                        num, f'{filas - 1 if filas > 1 else filas} fila(s) de datos')

    # HZ-85 encabezados de plantilla
    for num, nivel, t in doc.encabezados:
        tl = re.sub(r'[^a-z ]', '', plano(t)).strip()
        if tl in ENCABEZADOS_PLANTILLA:
            reg.agregar('HZ-85', 'media', 'Encabezado de plantilla. Di de qué trata la sección.', num, t)


def chequear_config(doc, reg, cfg):
    total = plano(limpiar_inline(doc.texto_total()))
    for w in cfg.get('prohibidas', []):
        pw = plano(w)
        if re.search(r'(?<![a-z])' + re.escape(pw) + r'(?![a-z])', total):
            for num, t in doc.lineas:
                if re.search(r'(?<![a-z])' + re.escape(pw) + r'(?![a-z])', plano(t)):
                    reg.agregar('CFG-MARCA', 'alta', 'Término prohibido por el manual de marca del proyecto.', num, t)

    trat = cfg.get('tratamiento')
    if trat == 'tu':
        if re.search(r'\busted(?:es)?\b', total):
            reg.agregar('CFG-TRATO', 'media', 'El proyecto usa tuteo y aparece "usted".')
    elif trat == 'usted':
        if re.search(r'\b(?:tu|tienes|puedes|quieres|sabes|necesitas)\b', total):
            reg.agregar('CFG-TRATO', 'media', 'El proyecto usa "usted" y aparecen formas de tuteo.')


# ----------------------------------------------------------------------- main

def revisar(crudo, cfg):
    doc = Documento(crudo)
    reg = Registro(cfg.get('permitidas', []))
    chequear_reglas(doc, reg)
    chequear_conteos(doc, reg)
    chequear_frases_ad_hoc(doc, reg)
    chequear_ritmo(doc, reg, cfg)
    chequear_estructura(doc, reg)
    chequear_fuentes_y_formato(doc, reg)
    chequear_config(doc, reg, cfg)

    if cfg.get('raya_permitida') and 'HZ-59' in reg.items:
        del reg.items['HZ-59']

    prosa = doc.prosa()
    largos = [len(palabras(s)) for t in prosa for s in oraciones(t) if palabras(s)]
    n_pal = len(palabras(' '.join(prosa)))
    densidad = reg.total_peso() / max(1, n_pal) * 1000
    stats = {
        'palabras': n_pal,
        'oraciones': len(largos),
        'promedio_palabras_por_oracion': round(statistics.mean(largos), 1) if largos else 0,
        'oracion_mas_larga': max(largos) if largos else 0,
        'densidad_por_1000_palabras': round(densidad, 1),
    }
    return doc, reg, stats


def veredicto(stats, reg):
    d = stats['densidad_por_1000_palabras']
    if reg.hay_alta() or d > 25:
        return 'Olor a IA evidente. Corrige los avisos de severidad alta primero.'
    if d > 10:
        return 'Quedan patrones. Revisa los avisos de severidad media.'
    return 'Sin patrones fuertes detectados por reglas. Falta tu lectura final.'


def imprimir(reg, stats, nombre):
    print(f"\n  Humanizar · {nombre}")
    print(f"  {stats['palabras']} palabras · {stats['oraciones']} oraciones · "
          f"promedio {stats['promedio_palabras_por_oracion']} palabras · "
          f"máxima {stats['oracion_mas_larga']} · densidad {stats['densidad_por_1000_palabras']} por 1000 palabras\n")
    if not reg.items:
        print("  Sin avisos.\n  " + veredicto(stats, reg) + "\n")
        return
    items = sorted(reg.items.items(), key=lambda kv: (ORDEN[kv[1]['severidad']], kv[0]))
    for codigo, it in items:
        print(f"  [{codigo}] ({it['severidad']}) {it['mensaje']}")
        for linea, frag in it['hallazgos'][:8]:
            pref = f"línea {linea}: " if linea else ''
            if frag:
                print(f"        · {pref}{frag}")
        if len(it['hallazgos']) > 8:
            print(f"        · … y {len(it['hallazgos']) - 8} más")
    print(f"\n  {len(reg.items)} tipo(s) de aviso. {veredicto(stats, reg)}\n")


def main():
    ap = argparse.ArgumentParser(description='Revisor de patrones de escritura generada por IA en español.')
    ap.add_argument('archivo', help='Ruta del texto (.md o .txt) o "-" para leer de la entrada estándar.')
    ap.add_argument('--config', help='JSON de configuración del proyecto (ver config-ejemplo.json).')
    ap.add_argument('--json', action='store_true', help='Salida en JSON.')
    args = ap.parse_args()

    try:
        crudo = sys.stdin.read() if args.archivo == '-' else open(args.archivo, encoding='utf-8').read()
        cfg = json.load(open(args.config, encoding='utf-8')) if args.config else {}
    except (OSError, json.JSONDecodeError) as e:
        print(f'Error: {e}', file=sys.stderr)
        return 2

    _, reg, stats = revisar(crudo, cfg)

    if args.json:
        salida = {
            'estadisticas': stats,
            'veredicto': veredicto(stats, reg),
            'avisos': [
                {'codigo': k, 'severidad': v['severidad'], 'mensaje': v['mensaje'],
                 'hallazgos': [{'linea': l, 'fragmento': f} for l, f in v['hallazgos']]}
                for k, v in sorted(reg.items.items(), key=lambda kv: (ORDEN[kv[1]['severidad']], kv[0]))
            ],
        }
        print(json.dumps(salida, ensure_ascii=False, indent=2))
    else:
        imprimir(reg, stats, args.archivo if args.archivo != '-' else 'entrada estándar')
    return 1 if reg.hay_alta() else 0


if __name__ == '__main__':
    sys.exit(main())
