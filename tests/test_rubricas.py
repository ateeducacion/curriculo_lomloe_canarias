import json

import pytest
from conftest import p, tabla

from herramientas import rubricas
from herramientas.comun import DATOS, sha256

MATERIAS = {(f['etapa'], f['codigo']): f for f in [
    {'etapa': 'S', 'codigo': 'BIG', 'codigo_en_identificadores': 'BIG', 'denominacion': 'Biología y Geología',
     'cursos': 'S01|S03|S04'},
    {'etapa': 'S', 'codigo': 'MMA', 'codigo_en_identificadores': 'MMA', 'denominacion': 'Matemáticas A', 'cursos': 'S04'},
    {'etapa': 'S', 'codigo': 'AMB', 'codigo_en_identificadores': 'AMB', 'denominacion': 'Ámbito Científico-tecnológico',
     'cursos': 'S03|S04'},
    {'etapa': 'S', 'codigo': 'SGA', 'codigo_en_identificadores': 'SGA',
     'denominacion': 'Segunda Lengua Extranjera (Alemán)', 'cursos': 'S01'},
    {'etapa': 'S', 'codigo': 'SGN', 'codigo_en_identificadores': 'SGN',
     'denominacion': 'Segunda Lengua Extranjera (Francés)', 'cursos': 'S01'},
    {'etapa': 'P', 'codigo': 'PLW', 'codigo_en_identificadores': 'LNT', 'denominacion': 'Lengua extranjera (Inglés)',
     'cursos': 'P05|P06'}]}
BIO1 = 'RÚBRICA – BIOLOGÍA Y GEOLOGÍA – 1º ESO'
FUENTE = {'id': 'f', 'titulo': 'Rúbricas', 'url_odt': 'https://example.org/doc.odt', 'fichero': 'doc.odt'}
PAISAJE = 'Valorar la importancia del paisaje canario como patrimonio natural'
MODELOS = 'Explicar conceptos y procesos biológicos interpretando información científica'
NODOS = [{'id': f'crit:{c}', 'tipo': 'CriterioEvaluacion', 'definition': d} for c, d in [
    ('SBIG01CE1.1', MODELOS), ('SBIG01CE6.1', PAISAJE), ('SBIG03CE1.1', 'Analizar conceptos para extraer conclusiones')]]


def rubrica(criterio, descriptores, niveles=('INSUFICIENTE', 'SUFICIENTE/BIEN', 'NOTABLE', 'SOBRESALIENTE')):
    return tabla([['COMPETENCIA ESPECÍFICA'], ['DESCRIPTORES OPERATIVOS']], [[criterio], ['CCL1']],
                 [[n] for n in niveles], [d if isinstance(d, list) else [d] for d in descriptores])


def niveles_de(texto):
    return [f'{texto}, {grado}' for grado in ('con errores', 'sin más', 'con detalle', 'con todo detalle')]


@pytest.fixture
def extraer(crear_odt):
    def f(*partes, excepciones=(), nodos=NODOS):
        ruta = crear_odt(*partes)
        fuente = {**FUENTE, 'sha256': sha256(ruta)}
        datos, avisos = rubricas.extraer(nodos, [fuente], excepciones, MATERIAS, ruta.parent)
        return datos['rubricas'], {(a['regla'], a['nivel'], a['nodo']) for a in avisos}
    return f


COMPLETA = (p(BIO1), rubrica(f'1.1 {MODELOS}', niveles_de(MODELOS)), p(BIO1), rubrica(f'6. 1. {PAISAJE}', niveles_de(PAISAJE)))
SIN_3 = ('criterio_sin_rubrica', 'error', 'crit:SBIG03CE1.1')


@pytest.mark.parametrize('encabezado, esperado', [
    (BIO1, ['SBIG01']),
    ('RÚBRICA – MATEMÁTICAS A – 4º ESO', ['SMMA04']),
    ('RÚBRICA – ÁMBITO CIENTÍFICO-TECNOLÓGICO – 1º PDC', ['SAMB03']),
    ('RÚBRICA – ÁMBITO CIENTÍFICO-TECNOLÓGICO – 2º PDC', ['SAMB04']),
    ('RÚBRICA – SEGUNDA LENGUA EXTRANJERA – 1º ESO', ['SSGA01', 'SSGN01']),
    ('RÚBRICA – LENGUA EXTRANJERA (INGLÉS) – TERCER CICLO DE EDUCACIÓN PRIMARIA', ['PLNT05', 'PLNT06']),
    ('RÚBRICA – BIOLOGÍA Y GEOLOGÍA – 2º ESO', []),      # la materia no se da en ese curso
    ('RÚBRICA – BIOLOGÍA – 1º ESO', []),
    ('', []),
])
def test_prefijos(encabezado, esperado):
    assert rubricas.prefijos(encabezado, MATERIAS) == esperado


def test_rubricas_y_criterios_sin_rubrica(extraer):
    r, avisos = extraer(*COMPLETA)
    assert r == [{'criterios': ['crit:SBIG01CE1.1'], 'fuente': 'f', 'descriptores': niveles_de(MODELOS)},
                 {'criterios': ['crit:SBIG01CE6.1'], 'fuente': 'f', 'descriptores': niveles_de(PAISAJE)}]
    assert avisos == {SIN_3}


def test_parrafos_de_un_descriptor(extraer):
    r, _ = extraer(p(BIO1), rubrica(f'1.1 {MODELOS}', [[MODELOS + '.', 'Segunda parte.'], *niveles_de(MODELOS)[1:]]))
    assert r[0]['descriptores'][0] == f'{MODELOS}. Segunda parte.'


def test_espacios_invisibles(extraer):
    r, _ = extraer(p(BIO1), rubrica(f'1.1 {MODELOS}', [f'1.1.\u2003{MODELOS} \u200b\u200bcon errores', *niveles_de(MODELOS)[1:]]))
    assert r[0]['descriptores'][0] == f'1.1. {MODELOS} con errores'


def test_documento_alterado(crear_odt):
    """El sha256 que se publica es el del manifiesto: el fichero tiene que ser ese."""
    ruta = crear_odt(*COMPLETA)
    fuente = {**FUENTE, 'sha256': sha256(ruta)}
    crear_odt(*COMPLETA, p('Añadido'))
    _, avisos = rubricas.extraer(NODOS, [fuente], (), MATERIAS, ruta.parent)
    assert ('rubrica_fuente_alterada', 'error', 'f') in {(a['regla'], a['nivel'], a['nodo']) for a in avisos}


@pytest.mark.parametrize('mala', [
    rubrica(f'1.1 {MODELOS}', niveles_de(MODELOS)[:3]),
    rubrica(f'1.1 {MODELOS}', [*niveles_de(MODELOS)[:3], '']),
    rubrica(MODELOS, niveles_de(MODELOS)),
    rubrica(f'1.1 {MODELOS}', niveles_de(MODELOS), ('SOBRESALIENTE', 'NOTABLE', 'SUFICIENTE/BIEN', 'INSUFICIENTE')),
    tabla([['Otra tabla']]),
])
def test_tabla_no_reconocida(extraer, mala):
    r, avisos = extraer(p(BIO1), mala)
    assert r == [] and ('rubrica_no_reconocida', 'error', 'f#1') in avisos


def test_sin_criterio_y_repetida(extraer):
    r, avisos = extraer(*COMPLETA, p(BIO1), rubrica('9.9 Otro', niveles_de('Otro')), *COMPLETA[:2])
    assert len(r) == 2
    assert avisos == {SIN_3, ('rubrica_sin_criterio', 'error', 'f#3'), ('rubrica_repetida', 'error', 'f#4')}


def test_texto_distinto(extraer):
    r, avisos = extraer(*COMPLETA[:2], p(BIO1), rubrica(f'6.1 {PAISAJE} y cultural', niveles_de(PAISAJE)))
    assert len(r) == 2 and avisos == {SIN_3, ('rubrica_texto_distinto', 'aviso', 'crit:SBIG01CE6.1')}


def test_descriptores_o_texto_de_otro_criterio(extraer):
    otro = ('rubrica_de_otro_criterio', 'error', 'crit:SBIG01CE6.1')
    assert otro in extraer(p(BIO1), rubrica(f'6.1 {PAISAJE}', niveles_de(MODELOS)))[1]
    assert otro in extraer(p(BIO1), rubrica(f'6.1 {MODELOS}', niveles_de(PAISAJE)))[1]


def test_niveles_iguales(extraer):
    _, avisos = extraer(p(BIO1), rubrica(f'1.1 {MODELOS}', [MODELOS, *niveles_de(MODELOS)[1:3], MODELOS]))
    assert ('rubrica_niveles_iguales', 'aviso', 'crit:SBIG01CE1.1') in avisos


def test_excepciones(extraer):
    analizar = NODOS[2]['definition']
    mueve = {'fuente': 'f', 'codigo': 'SBIG01CE1.1', 'criterio': 'SBIG03CE1.1', 'motivo': 'Falta el encabezado'}
    excluye = {'fuente': 'f', 'codigo': 'SBIG01CE6.1', 'motivo': 'Descriptores de otro criterio'}
    # La que se reasigna es solo la que imprime el criterio de destino.
    r, avisos = extraer(*COMPLETA, rubrica(f'1.1 {analizar}', niveles_de(analizar)), excepciones=[mueve, excluye])
    assert [x['criterios'] for x in r] == [['crit:SBIG01CE1.1'], ['crit:SBIG03CE1.1']]
    assert avisos == {('rubrica_excluida', 'aviso', 'crit:SBIG01CE6.1')}
    # Una excepción que no se aplica es un error.
    assert ('excepcion_rubrica_no_valida', 'error', 'SBIG01CE1.1') in extraer(*COMPLETA, excepciones=[mueve])[1]


def test_rubricas_publicadas(construccion):
    """Los documentos reales: cada criterio de Primaria y ESO tiene una rúbrica o una exclusión documentada."""
    nodos = construccion[0]['nodos']
    datos, avisos = rubricas.construir(nodos)
    assert datos == json.loads((DATOS / 'rubricas.json').read_text(encoding='utf-8'))
    assert not [a for a in avisos if a['nivel'] == 'error']
    con_rubrica = [c for r in datos['rubricas'] for c in r['criterios']]
    excluidos = [a['nodo'] for a in avisos if a['regla'] == 'rubrica_excluida']
    esperados = [n['id'] for n in nodos if n['tipo'] == 'CriterioEvaluacion' and n['etapa'] in ('etapa:PRI', 'etapa:ESO')
                 and not n.get('obsoleto')]
    assert sorted(con_rubrica + excluidos) == sorted(esperados)
    assert all(len(r['descriptores']) == 4 and all(r['descriptores']) and r['fuente'] in datos['fuentes']
               for r in datos['rubricas'])
