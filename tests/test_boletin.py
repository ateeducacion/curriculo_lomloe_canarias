import re

from herramientas.boletin import Boletin
from herramientas.comun import FUENTES, leer_yaml

TEXTO = '''Boletín Oficial de Canarias núm. 58
Jueves 23 de marzo de 2023
1.1. Diseñar soluciones sencillas a problemas de la vida cotidiana con herramien-
tas digitales, aplicando estrategias de diseño CCL1, STEM1, STEM2 utilizando
los recursos disponibles en el aula.
https://sede.gobiernodecanarias.org/boc
15478
4. Conocimiento básico de la normativa relativa a la protección de datos personales; gestión consciente
de la cesión de datos.
'''


def test_quita_cabeceras_y_une_palabras_partidas():
    b = Boletin(TEXTO)
    assert b.contiene('problemas de la vida cotidiana con herramientas digitales')
    assert not b.contiene('Boletín Oficial de Canarias')
    assert not b.contiene('Jueves 23 de marzo')


def test_quita_descriptores_intercalados():
    b = Boletin(TEXTO)
    assert b.exacto('aplicando estrategias de diseño utilizando los recursos disponibles en el aula')


def test_contiene_ignora_la_puntuacion_y_literal_no():
    b = Boletin(TEXTO)
    assert b.contiene('protección de datos personales, gestión consciente de la cesión de datos')
    assert b.contiene_literal('protección de datos personales; gestión consciente de la cesión de datos.')
    assert not b.contiene_literal('protección de datos personales, gestión consciente de la cesión de datos.')


def test_exacto_no_admite_prefijos_de_palabra():
    b = Boletin(TEXTO)
    assert not b.exacto('la cesión de dat')


def test_texto_largo_tolera_un_trozo_si_no_es_exacto():
    palabras = ' '.join(f'palabra{i}' for i in range(50))
    b = Boletin(palabras)
    alterado = palabras.replace('palabra15', 'otra')
    assert b.contiene(alterado)
    assert not b.exacto(alterado)


def test_descriptores_completos_sin_otros_pegados():
    b = Boletin(TEXTO)
    assert b.contiene_descriptores(['CCL1', 'STEM1', 'STEM2'])
    assert not b.contiene_descriptores(['CCL1', 'STEM1'])
    assert not b.contiene_descriptores(['STEM1', 'STEM2'])
    assert not b.contiene_descriptores([])


def test_numeros_de_criterio():
    b = Boletin('5.1. Valorar la diversidad lingüística y cultural de Canarias con respeto.\n'
                '6.1. Registrar los progresos de aprendizaje de la lengua extranjera.\n'
                'Otro texto sin número: valorar la diversidad lingüística y cultural de Canarias.')
    (pos, numero, iguales), = [a for a in b.numeros('Registrar los progresos de aprendizaje de la lengua extranjera.')]
    assert (numero, iguales) == ('6.1', 9)
    apariciones = b.numeros('Valorar la diversidad lingüística y cultural de Canarias con respeto.', n=8)
    assert [(n, i) for _, n, i in apariciones] == [('5.1', 10), (None, 8)]
    assert b.numeros('Texto que no está.') == []


def test_todas_las_normas_tienen_el_texto_del_boc():
    """Cada norma del manifiesto, y cada corrección, registra su PDF y el texto extraído de él."""
    normas = leer_yaml(FUENTES / 'manifiesto.yaml')['normas']
    for n in normas + [c for n in normas for c in n.get('correcciones', [])]:
        quien = n.get('id') or n['boletin']
        assert re.fullmatch('[0-9a-f]{64}', n.get('boletin_pdf_sha256', '')), quien
        # boc-a-2025-107-2005.pdf: el texto empieza con ese número de boletín y contiene ese anuncio.
        numero, anuncio = re.search(r'/boc-a-\d{4}-0*(\d+)-(\d+)\.pdf$', n['boletin_pdf']).groups()
        inicio = (FUENTES / n['boletin_texto']).read_text(encoding='utf-8')[:1000]
        assert re.search(rf'Boletín Oficial de Canarias núm\. {numero}$', inicio, re.M), quien
        assert re.search(rf'^{anuncio}\b', inicio, re.M), quien
