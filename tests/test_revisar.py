# -*- coding: utf-8 -*-
"""Pruebas del revisor automático de Humanizar.

Ejecutar desde la raíz del repositorio:
    python3 -m unittest discover -s tests -v
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(RAIZ, 'scripts', 'revisar.py')
FIXTURES = os.path.join(RAIZ, 'tests', 'fixtures')

spec = importlib.util.spec_from_file_location('revisar', SCRIPT)
revisar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(revisar)


def leer(nombre):
    with open(os.path.join(FIXTURES, nombre), encoding='utf-8') as f:
        return f.read()


def codigos(texto, cfg=None):
    _, reg, _ = revisar.revisar(texto, cfg or {})
    return reg


class TextoGeneradoPorIA(unittest.TestCase):
    def setUp(self):
        self.reg = codigos(leer('texto-ia.md'))

    def test_detecta_patrones_de_severidad_alta(self):
        esperados = ['HZ-01', 'HZ-02', 'HZ-03', 'HZ-04', 'HZ-10', 'HZ-17', 'HZ-26', 'HZ-27',
                     'HZ-30', 'HZ-37', 'HZ-38', 'HZ-44', 'HZ-46', 'HZ-49', 'HZ-50', 'HZ-55',
                     'HZ-59', 'HZ-64']
        for codigo in esperados:
            with self.subTest(codigo=codigo):
                self.assertIn(codigo, self.reg.items)

    def test_hay_alta(self):
        self.assertTrue(self.reg.hay_alta())


class TextoHumano(unittest.TestCase):
    def test_sin_avisos_de_severidad_alta(self):
        reg = codigos(leer('texto-humano.md'))
        altas = [k for k, v in reg.items.items() if v['severidad'] == 'alta']
        self.assertEqual(altas, [])

    def test_frases_normales_no_disparan_avisos(self):
        reg = codigos(leer('falsos-positivos.txt'))
        self.assertEqual(dict(reg.items), {})


class FalsaExclusividad(unittest.TestCase):
    def test_todas_las_variantes_se_detectan(self):
        texto = leer('falsa-exclusividad.txt')
        reg = codigos(texto)
        lineas_detectadas = {linea for linea, _ in reg.items['HZ-01']['hallazgos']}
        total = len([l for l in texto.splitlines() if l.strip()])
        self.assertEqual(len(lineas_detectadas), total)


class FuentesYFormato(unittest.TestCase):
    def setUp(self):
        self.reg = codigos(leer('fuentes-y-formato.md'))

    def test_referencias_dudosas(self):
        fragmentos = ' '.join(f for _, f in self.reg.items['HZ-83']['hallazgos'])
        self.assertIn('ISBN inválido: 978-3-16-148410-1', fragmentos)
        self.assertNotIn('148410-0', fragmentos)
        self.assertIn('DOI con formato inválido', fragmentos)
        self.assertIn('Enlace de ejemplo', fragmentos)
        self.assertNotIn('10.1038', fragmentos)

    def test_asunto_encabezado_y_tabla(self):
        for codigo in ('HZ-84', 'HZ-85', 'HZ-86'):
            with self.subTest(codigo=codigo):
                self.assertIn(codigo, self.reg.items)

    def test_isbn(self):
        self.assertTrue(revisar.isbn_valido('978-3-16-148410-0'))
        self.assertFalse(revisar.isbn_valido('978-3-16-148410-1'))
        self.assertTrue(revisar.isbn_valido('0-306-40615-2'))
        self.assertFalse(revisar.isbn_valido('0-306-40615-3'))


class Configuracion(unittest.TestCase):
    def test_prohibidas_tratamiento_y_ritmo(self):
        cfg = {'prohibidas': ['barato'], 'tratamiento': 'tu', 'oracion_promedio': [15, 22]}
        reg = codigos('Este plan es barato y usted lo puede pagar en cuotas.', cfg)
        self.assertEqual(reg.items['CFG-MARCA']['severidad'], 'alta')
        self.assertIn('CFG-TRATO', reg.items)
        self.assertIn('CFG-RITMO', reg.items)

    def test_permitidas_silencian_un_hallazgo(self):
        reg = codigos('Lo que casi nadie sabe es la clave.', {'permitidas': ['casi nadie sabe']})
        self.assertNotIn('HZ-01', reg.items)

    def test_raya_permitida(self):
        texto = 'El informe, según el equipo — y con razón — llegó tarde.'
        self.assertIn('HZ-59', codigos(texto).items)
        self.assertNotIn('HZ-59', codigos(texto, {'raya_permitida': True}).items)

    def test_semirraya_entre_numeros_es_valida(self):
        self.assertNotIn('HZ-59', codigos('La temperatura ideal está entre 15–19 grados.').items)


class LineaDeComandos(unittest.TestCase):
    def correr(self, *args, entrada=None):
        return subprocess.run([sys.executable, SCRIPT, *args], input=entrada,
                              capture_output=True, text=True, encoding='utf-8')

    def test_codigo_de_salida(self):
        self.assertEqual(self.correr(os.path.join(FIXTURES, 'texto-ia.md')).returncode, 1)
        self.assertEqual(self.correr(os.path.join(FIXTURES, 'texto-humano.md')).returncode, 0)

    def test_salida_json(self):
        r = self.correr(os.path.join(FIXTURES, 'texto-ia.md'), '--json')
        datos = json.loads(r.stdout)
        self.assertIn('estadisticas', datos)
        self.assertTrue(any(a['codigo'] == 'HZ-01' for a in datos['avisos']))

    def test_entrada_estandar(self):
        r = self.correr('-', entrada='Seamos honestos: esto lo cambia todo.')
        self.assertEqual(r.returncode, 1)
        self.assertIn('HZ-03', r.stdout)

    def test_config_desde_archivo(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump({'prohibidas': ['económico']}, f)
            ruta = f.name
        try:
            r = self.correr('-', '--config', ruta, entrada='Es un plan económico para toda la familia.')
            self.assertIn('CFG-MARCA', r.stdout)
        finally:
            os.unlink(ruta)

    def test_archivo_inexistente(self):
        self.assertEqual(self.correr('no-existe.md').returncode, 2)


if __name__ == '__main__':
    unittest.main()
