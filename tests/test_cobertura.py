"""Reglas de cobertura: que a ninguna competencia, bloque o materia en un curso le falten sus piezas."""
from collections import Counter

import pytest

from herramientas.comun import CONFIG, leer_yaml
from herramientas.validar import validar

REGLAS = {'competencia_sin_criterios', 'bloque_sin_criterios', 'materia_curso_sin_saberes',
          'excepcion_cobertura_no_valida'}
EXCEPCION = {'competencia': 'ce:SMATC1', 'cursos': ['curso:S02'], 'norma': 'decreto', 'motivo': 'Lo dice el decreto.'}


def _nodos():
    """Una materia de dos cursos con una competencia y, en cada curso, su bloque, su criterio y un saber."""
    nodos = {
        'materia:SMAT': {'tipo': 'Materia', 'cursos': ['curso:S01', 'curso:S02']},
        'ce:SMATC1': {'tipo': 'CompetenciaEspecifica', 'broader': 'materia:SMAT', 'materia': 'materia:SMAT'},
    }
    for n in ('01', '02'):
        curso = {'materia': 'materia:SMAT', 'curso': f'curso:S{n}', 'etapa': 'etapa:ESO'}
        nodos[f'curso:S{n}'] = {'tipo': 'Curso'}
        nodos[f'asig:SMAT{n}'] = {'tipo': 'MateriaCurso', **curso}
        nodos[f'bc:SMAT{n}BC1'] = {'tipo': 'BloqueCompetencial', 'agrupa': ['ce:SMATC1'], **curso}
        nodos[f'crit:SMAT{n}CE1.1'] = {'tipo': 'CriterioEvaluacion', 'broader': 'ce:SMATC1',
                                       'bloque': f'bc:SMAT{n}BC1', **curso}
        nodos[f'sb:SMAT{n}SBI.1'] = {'tipo': 'SaberBasico', 'materia_curso': f'asig:SMAT{n}', **curso}
    return {k: {'id': k, 'notation': k.split(':')[1], **v} for k, v in nodos.items()}


def _errores(nodos, excepciones=()):
    avisos = validar({'corpus': {}, 'nodos': list(nodos.values())}, {}, excepciones)
    return [(a['regla'], a['nodo'], a['detalle']) for a in avisos if a['regla'] in REGLAS and a['nivel'] == 'error']


def test_corpus_completo():
    assert _errores(_nodos()) == []


@pytest.mark.parametrize('retirado', [False, True])
def test_competencia_sin_criterios_en_un_curso(retirado):
    nodos = _nodos()
    if retirado:      # un criterio retirado ya no evalúa nada
        nodos['crit:SMAT02CE1.1']['obsoleto'] = True
    else:
        del nodos['crit:SMAT02CE1.1']
    errores = _errores(nodos)
    assert [e[:2] for e in errores] == [('competencia_sin_criterios', 'ce:SMATC1'),
                                        ('bloque_sin_criterios', 'bc:SMAT02BC1')]
    assert 'curso:S02' in errores[0][2] and 'curso:S01' not in errores[0][2]


def test_competencia_que_no_se_trabaja_en_un_curso_segun_la_norma():
    nodos = _nodos()
    del nodos['crit:SMAT02CE1.1'], nodos['bc:SMAT02BC1']
    assert _errores(nodos, [EXCEPCION]) == []


def test_la_excepcion_solo_vale_para_su_curso():
    nodos = _nodos()
    for n in ('01', '02'):
        del nodos[f'crit:SMAT{n}CE1.1'], nodos[f'bc:SMAT{n}BC1']
    errores = _errores(nodos, [EXCEPCION])
    assert [e[:2] for e in errores] == [('competencia_sin_criterios', 'ce:SMATC1')]
    assert 'curso:S01' in errores[0][2] and 'curso:S02' not in errores[0][2]


@pytest.mark.parametrize('cambio, detalle', [
    ({}, 'sí tiene criterios'),
    ({'competencia': 'ce:NOEXISTE'}, 'no existe'),
    ({'cursos': ['curso:S04']}, 'no se imparte'),
    ({'motivo': ''}, 'motivo'),
    ({'norma': None}, 'norma'),
])
def test_excepcion_que_no_procede(cambio, detalle):
    errores = _errores(_nodos(), [{**EXCEPCION, **cambio}])
    assert {e[0] for e in errores} == {'excepcion_cobertura_no_valida'}
    assert any(detalle in e[2] for e in errores)


def test_bloque_que_agrupa_una_competencia_sin_criterios_suyos():
    nodos = _nodos()
    nodos['ce:SMATC2'] = {**nodos['ce:SMATC1'], 'id': 'ce:SMATC2'}
    for n in ('01', '02'):
        nodos[f'bc:SMAT{n}BC2'] = {**nodos[f'bc:SMAT{n}BC1'], 'id': f'bc:SMAT{n}BC2', 'agrupa': ['ce:SMATC2']}
        nodos[f'crit:SMAT{n}CE2.1'] = {**nodos[f'crit:SMAT{n}CE1.1'], 'id': f'crit:SMAT{n}CE2.1',
                                       'notation': f'SMAT{n}CE2.1', 'broader': 'ce:SMATC2',
                                       'bloque': f'bc:SMAT{n}BC2'}
    assert _errores(nodos) == []
    nodos['bc:SMAT01BC1']['agrupa'] = ['ce:SMATC1', 'ce:SMATC2']
    assert [e[:2] for e in _errores(nodos)] == [('bloque_sin_criterios', 'bc:SMAT01BC1')]


def test_materia_en_un_curso_sin_saberes():
    nodos = _nodos()
    del nodos['sb:SMAT02SBI.1']
    assert [e[:2] for e in _errores(nodos)] == [('materia_curso_sin_saberes', 'asig:SMAT02')]


def test_una_competencia_retirada_no_necesita_criterios():
    nodos = _nodos()
    nodos['ce:SMATC2'] = {**nodos['ce:SMATC1'], 'id': 'ce:SMATC2', 'obsoleto': True}
    assert _errores(nodos) == []


def test_el_corpus_real_cumple_la_cobertura(construccion):
    assert [a for a in construccion[1] if a['regla'] in REGLAS] == []


def test_las_excepciones_son_las_unicas_competencias_sin_criterios(construccion):
    corpus = construccion[0]
    exc = leer_yaml(CONFIG / 'excepciones_cobertura.yaml')['excepciones']
    assert {(e['competencia'], c) for e in exc for c in e['cursos']} == {
        ('ce:SGEHC4', 'curso:S04'), ('ce:SGEHC8', 'curso:S04'),
        ('ce:SMBSC9', 'curso:S04'), ('ce:SMBSC10', 'curso:S04')}
    # Sin la lista, la validación las encuentra: la regla mira de verdad el corpus.
    sin_lista = {a['nodo'] for a in validar(corpus, {}) if a['regla'] == 'competencia_sin_criterios'}
    assert sin_lista == {'ce:SGEHC4', 'ce:SGEHC8', 'ce:SMBSC9', 'ce:SMBSC10'}


@pytest.mark.parametrize('asignatura, competencias, criterios', [
    ('asig:SGEH03', 9, 22), ('asig:SGEH04', 7, 19),      # Decreto 30/2023, Geografía e Historia
    ('asig:SMBS03', 10, 25), ('asig:SMBS04', 8, 22),     # Decreto 86/2025, Ámbito Lingüístico y Social
])
def test_las_cifras_son_las_que_dice_el_decreto(construccion, asignatura, competencias, criterios):
    por_ce = Counter(n['broader'] for n in construccion[0]['nodos']
                     if n['tipo'] == 'CriterioEvaluacion' and n['materia_curso'] == asignatura)
    assert (len(por_ce), sum(por_ce.values())) == (competencias, criterios)
