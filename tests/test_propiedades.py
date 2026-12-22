"""Pruebas basadas en propiedades (Hypothesis) de `correcciones.aplicar()` y de las reglas de identidad.

En lugar de ejemplos escritos a mano, Hypothesis inventa corpus y correcciones y busca un caso que
incumpla la propiedad; si lo encuentra, lo reduce al más pequeño que falla.
"""
import copy
import random
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from herramientas import correcciones, identidad
from herramientas.comun import CONFIG, RAIZ, leer_json, leer_yaml
from herramientas.construir import _finalizar, _materias_curso
from herramientas.importar_proideac import importar

settings.register_profile('repo', deadline=None, max_examples=300, derandomize=True)
settings.load_profile('repo')

IDS = [f'sb:{x}' for x in 'ABCDE']
CAMPOS = ['definition', 'scopeNote', 'broader']
TIPOS = ['SaberBasico', 'BloqueSaberes']
textos = st.sampled_from(['uno', 'dos', 'tres'])
valores = st.none() | textos

corpus = st.dictionaries(
    st.sampled_from(IDS),
    st.fixed_dictionaries({'tipo': st.sampled_from(TIPOS)}, optional={c: textos for c in CAMPOS}),
).map(lambda d: {nid: {'id': nid, **n} for nid, n in d.items()})

modificar = st.fixed_dictionaries({'nodo': st.sampled_from(IDS), 'campo': st.sampled_from(CAMPOS), 'valor': valores})
estructural = st.one_of(
    st.fixed_dictionaries({'nodo': st.sampled_from(IDS), 'accion': st.just('eliminar')}),
    st.fixed_dictionaries({'nodo': st.sampled_from(IDS), 'accion': st.just('retirar')},
                          optional={'sustituido_por': st.sampled_from(IDS)}),
    st.fixed_dictionaries({'nodo': st.sampled_from(IDS), 'accion': st.just('crear'),
                           'datos': st.fixed_dictionaries({'tipo': st.sampled_from(TIPOS)},
                                                          optional={c: textos for c in CAMPOS})}))


@st.composite
def lotes(draw, cambios=modificar | estructural, estados=('aprobada', 'aprobada', 'aprobada', 'propuesta')):
    """Correcciones cualesquiera, válidas o no, con sustituciones cualesquiera entre ellas (también circulares)."""
    ids = [f'{k:04d}' for k in range(1, draw(st.integers(1, 5)) + 1)]
    return [{'id': i, 'estado': draw(st.sampled_from(estados)),
             'sustituye': draw(st.lists(st.sampled_from(ids), max_size=2, unique=True)),
             'cambios': draw(st.lists(cambios, max_size=5))} for i in ids]


@contextmanager
def _ficheros(lote):
    """Las correcciones, en el orden en que `cargar()` las daría."""
    with mock.patch.object(correcciones, 'cargar', lambda: [(f"{c['id']}.yaml", c) for c in lote]):
        yield


def _aplicar(nodos, lote):
    nodos = copy.deepcopy(nodos)
    with _ficheros(copy.deepcopy(lote)):
        avisos, _ = correcciones.aplicar(nodos)
    return nodos, avisos


def _errores(avisos):
    return {(a['regla'], a['nodo']) for a in avisos if a['nivel'] == 'error'}


@given(corpus, lotes(), st.randoms(use_true_random=False))
def test_el_orden_nunca_cambia_el_resultado(nodos, lote, azar):
    """Ni el de los ficheros ni el de los cambios de cada uno, sean las correcciones válidas o no."""
    barajado = [{**c, 'cambios': azar.sample(c['cambios'], len(c['cambios']))} for c in lote]
    azar.shuffle(barajado)
    resultado, avisos = _aplicar(nodos, lote)
    otro, otros_avisos = _aplicar(nodos, barajado)
    assert otro == resultado
    assert _errores(otros_avisos) == _errores(avisos)


@given(corpus, lotes())
def test_invariantes_tras_aplicar(nodos, lote):
    resultado, avisos = _aplicar(nodos, lote)
    aprobados = [ch for c in lote if c['estado'] == 'aprobada' for ch in c['cambios']]
    tocados = {ch['nodo'] for ch in aprobados}
    # Cada nodo sigue guardado con su identificador y conserva su tipo.
    assert all(n['id'] == nid and n['tipo'] in TIPOS for nid, n in resultado.items())
    # Lo que ninguna corrección aprobada nombra no cambia.
    assert {k: n for k, n in resultado.items() if k not in tocados} == \
        {k: n for k, n in nodos.items() if k not in tocados}
    # Un nodo solo desaparece si alguien lo elimina, y solo aparece si alguien lo crea.
    assert nodos.keys() - resultado.keys() <= {c['nodo'] for c in aprobados if c.get('accion') == 'eliminar'}
    assert resultado.keys() - nodos.keys() <= {c['nodo'] for c in aprobados if c.get('accion') == 'crear'}
    # Ningún valor sale de la nada: es el de la base o el que da alguna corrección.
    dados = {(c['nodo'], c['campo'], c['valor']) for c in aprobados if 'campo' in c}
    dados |= {(c['nodo'], k, v) for c in aprobados if c.get('accion') == 'crear' for k, v in c['datos'].items()}
    for nid, n in resultado.items():
        for campo in CAMPOS:
            if campo in n and n[campo] != nodos.get(nid, {}).get(campo):
                assert (nid, campo, n[campo]) in dados


@given(corpus, lotes(cambios=modificar))
def test_sin_errores_cada_cambio_vigente_esta_en_el_corpus(nodos, lote):
    """Sin conflicto, lo que pide una corrección se cumple, salvo donde otra la sustituye."""
    resultado, avisos = _aplicar(nodos, lote)
    if _errores(avisos):
        return
    aprobadas = {c['id']: c for c in lote if c['estado'] == 'aprobada'}
    toca = {i: {(ch['nodo'], ch['campo']) for ch in c['cambios']} for i, c in aprobadas.items()}

    def sustituida_por(i, vistas=()):
        directas = {k for k, c in aprobadas.items() if i in c['sustituye'] and k not in vistas}
        return directas.union(*(sustituida_por(k, (*vistas, *directas)) for k in directas))

    for i, c in aprobadas.items():
        for ch in c['cambios']:
            clave = (ch['nodo'], ch['campo'])
            if not any(clave in toca[k] for k in sustituida_por(i)):
                assert resultado[ch['nodo']].get(ch['campo']) == ch['valor']


@given(corpus.filter(bool), st.data())
def test_correcciones_independientes(nodos, data):
    """Cada campo de cada nodo lo toca una sola corrección: no hay errores y el resultado es exacto."""
    huecos = [(nid, campo) for nid in sorted(nodos) for campo in CAMPOS]
    cambios = data.draw(st.dictionaries(st.sampled_from(huecos), valores))
    lote = [{'id': f'{k:04d}', 'estado': 'aprobada', 'cambios': []} for k in range(1, 5)]
    esperado = copy.deepcopy(nodos)
    for (nid, campo), valor in cambios.items():
        data.draw(st.sampled_from(lote))['cambios'].append({'nodo': nid, 'campo': campo, 'valor': valor})
        esperado[nid].pop(campo, None)
        if valor is not None:
            esperado[nid][campo] = valor
    resultado, avisos = _aplicar(nodos, lote)
    assert _errores(avisos) == set()
    assert resultado == esperado


@given(corpus.filter(bool), st.data())
def test_un_conflicto_siempre_se_detecta(nodos, data):
    """Se añaden dos valores distintos para un mismo campo, en uno o en dos ficheros, a un lote cualquiera."""
    lote = data.draw(lotes(cambios=modificar.filter(lambda c: c['nodo'] != 'sb:X')))
    nodos = {**nodos, 'sb:X': {'id': 'sb:X', 'tipo': 'SaberBasico', 'definition': 'base'}}
    a, b = data.draw(st.lists(valores, min_size=2, max_size=2, unique=True))
    nuevas = [{'id': i, 'estado': 'aprobada', 'cambios': []} for i in ('0101', '0102')]
    for valor in (a, b):
        data.draw(st.sampled_from(nuevas))['cambios'].append({'nodo': 'sb:X', 'campo': 'definition', 'valor': valor})
    resultado, avisos = _aplicar(nodos, data.draw(st.permutations(lote + nuevas)))
    assert ('correccion_en_conflicto', 'sb:X') in _errores(avisos)
    assert resultado['sb:X'] == nodos['sb:X']


@given(st.permutations(['0001', '0002', '0003', '0004']),
       st.lists(st.none() | st.tuples(valores), min_size=4, max_size=4).filter(any), st.data())
def test_en_una_cadena_de_sustituciones_manda_la_primera(cadena, dados, data):
    """Manda la primera que toca el campo, aunque entre medias haya otras que no lo tocan (None)."""
    lote = [{'id': i, 'estado': 'aprobada', 'sustituye': [siguiente] if siguiente else [],
             'cambios': [{'nodo': 'sb:A', 'campo': 'definition', 'valor': v[0]}] if v else []}
            for i, siguiente, v in zip(cadena, [*cadena[1:], None], dados)]
    resultado, avisos = _aplicar({'sb:A': {'id': 'sb:A', 'tipo': 'SaberBasico'}}, data.draw(st.permutations(lote)))
    assert _errores(avisos) == set()
    assert resultado['sb:A'].get('definition') == next(v[0] for v in dados if v)


@given(corpus, lotes())
def test_las_no_aprobadas_no_influyen(nodos, lote):
    sin_ellas = [c for c in lote if c['estado'] == 'aprobada']
    ids = {c['id'] for c in sin_ellas}
    sin_ellas = [{**c, 'sustituye': [i for i in c['sustituye'] if i in ids]} for c in sin_ellas]
    assert _aplicar(nodos, lote)[0] == _aplicar(nodos, sin_ellas)[0]


# --- Identidad entre versiones ---------------------------------------------------------------

def _comprobar(publicados, actuales):
    with tempfile.TemporaryDirectory() as carpeta:
        identidad.registrar(list(publicados.values()), '1.0.0', Path(carpeta))
        return {(a['regla'], a['nodo']) for a in identidad.comprobar(list(actuales.values()), Path(carpeta))}


@given(corpus, corpus)
def test_identidad_informa_exactamente_de_lo_perdido_y_lo_cambiado(publicados, actuales):
    esperado = {('nodo_publicado_desaparecido', i) for i in publicados.keys() - actuales.keys()}
    esperado |= {('tipo_publicado_cambiado', i) for i in publicados.keys() & actuales.keys()
                 if publicados[i]['tipo'] != actuales[i]['tipo']}
    assert _comprobar(publicados, actuales) == esperado


@given(corpus, lotes())
def test_modificar_retirar_y_crear_nunca_rompen_la_identidad(publicados, lote):
    lote = [{**c, 'cambios': [ch for ch in c['cambios'] if ch.get('accion') != 'eliminar']} for c in lote]
    assert _comprobar(publicados, _aplicar(publicados, lote)[0]) == set()


@given(corpus.filter(bool), st.data())
def test_eliminar_un_nodo_publicado_siempre_se_detecta(publicados, data):
    nid = data.draw(st.sampled_from(sorted(publicados)))
    lote = [{'id': '0001', 'estado': 'aprobada', 'cambios': [{'nodo': nid, 'accion': 'eliminar'}]}]
    assert _comprobar(publicados, _aplicar(publicados, lote)[0]) == {('nodo_publicado_desaparecido', nid)}


# --- Las correcciones reales -----------------------------------------------------------------

@pytest.fixture(scope='module')
def base_real():
    return importar(leer_json(RAIZ / leer_yaml(CONFIG / 'corpus.yaml')['base']['fichero'])).nodos


@pytest.fixture(scope='module')
def lote_real():
    return [c for _, c in correcciones.cargar()]


@pytest.mark.parametrize('semilla', range(3))
def test_las_correcciones_reales_dan_lo_mismo_en_cualquier_orden(base_real, lote_real, semilla):
    azar = random.Random(semilla)
    barajado = [{**c, 'cambios': azar.sample(c['cambios'], len(c['cambios']))} for c in lote_real]
    azar.shuffle(barajado)
    resultado, avisos = _aplicar(base_real, lote_real)
    otro, otros_avisos = _aplicar(base_real, barajado)
    assert _errores(avisos) == _errores(otros_avisos) == set()
    # Se compara lo que se publica: la lista final de nodos, ya ordenada.
    for nodos in (resultado, otro):
        _materias_curso(nodos)
    assert _finalizar(otro) == _finalizar(resultado)


def test_las_correcciones_reales_necesitan_sus_sustituciones(base_real, lote_real):
    """Sin `sustituye` reaparecen los conflictos que antes decidía el nombre del fichero."""
    avisos = _aplicar(base_real, [{**c, 'sustituye': []} for c in lote_real])[1]
    conflictos = {nodo for regla, nodo in _errores(avisos) if regla == 'correccion_en_conflicto'}
    assert 'sb:BBIE02SBIII.3.1' in conflictos and 'ce:PC9NC1' not in conflictos
    assert len(conflictos) == 51
