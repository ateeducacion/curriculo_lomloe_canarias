import pytest
import yaml

from herramientas import correcciones


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr(correcciones, 'CORRECCIONES', tmp_path)

    def escribir(nombre, cambios, estado='aprobada', **extra):
        (tmp_path / nombre).write_text(yaml.safe_dump({'id': nombre[:4], 'titulo': 't', 'estado': estado,
                                                       'cambios': cambios, **extra}, allow_unicode=True),
                                       encoding='utf-8')
    return escribir


def _nodos():
    return {'sb:A': {'id': 'sb:A', 'definition': 'Texto viejo.', 'scopeNote': 'Sobra.'},
            'sb:B': {'id': 'sb:B', 'definition': 'Otro.'}}


def test_aplica_modificar_quitar_eliminar_y_crear(carpeta):
    carpeta('0001-x.yaml', [
        {'nodo': 'sb:A', 'campo': 'definition', 'valor': 'Texto nuevo.  '},
        {'nodo': 'sb:A', 'campo': 'scopeNote', 'valor': None},
        {'nodo': 'sb:B', 'accion': 'eliminar'},
        {'nodo': 'sb:C', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico', 'definition': 'Creado.'}},
    ])
    nodos = _nodos()
    avisos, resumen = correcciones.aplicar(nodos)
    assert avisos == []
    # El valor se limpia como los textos importados: sin espacios de no separación ni sobrantes.
    assert nodos['sb:A'] == {'id': 'sb:A', 'definition': 'Texto nuevo.'}
    assert 'sb:B' not in nodos
    assert nodos['sb:C'] == {'id': 'sb:C', 'tipo': 'SaberBasico', 'definition': 'Creado.'}
    assert resumen[0]['cambios'] == 4


def test_solo_se_aplican_las_aprobadas(carpeta):
    carpeta('0001-x.yaml', [{'nodo': 'sb:A', 'campo': 'definition', 'valor': 'Propuesto.'}], estado='propuesta')
    nodos = _nodos()
    correcciones.aplicar(nodos)
    assert nodos['sb:A']['definition'] == 'Texto viejo.'


def test_avisos(carpeta):
    carpeta('0001-x.yaml', [
        {'nodo': 'sb:Z', 'campo': 'definition', 'valor': 'x'},
        {'nodo': 'sb:A', 'campo': 'tipo', 'valor': 'x'},
        {'nodo': 'sb:B', 'campo': 'definition', 'valor': 'Otro.'},
        {'nodo': 'sb:A', 'accion': 'crear', 'datos': {}},
    ])
    avisos, _ = correcciones.aplicar(_nodos())
    assert [(a['regla'], a['nivel']) for a in avisos] == [
        ('correccion_nodo_inexistente', 'error'), ('correccion_campo_no_editable', 'error'),
        ('correccion_innecesaria', 'aviso'), ('correccion_innecesaria', 'aviso')]


def _definicion(valor, nodo='sb:A'):
    return {'nodo': nodo, 'campo': 'definition', 'valor': valor}


def _reglas(avisos, nivel='error'):
    return [(a['regla'], a['nodo']) for a in avisos if a['nivel'] == nivel]


def test_dos_valores_distintos_son_un_conflicto_y_no_gana_ninguno(carpeta):
    carpeta('0002-b.yaml', [_definicion('Segunda.')])
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    nodos = _nodos()
    avisos, _ = correcciones.aplicar(nodos)
    assert _reglas(avisos) == [('correccion_en_conflicto', 'sb:A')]
    # El aviso dice qué ficheros chocan, en qué campo, con qué valores y cómo se resuelve.
    for texto in ('0001-a.yaml', '0002-b.yaml', 'definition', 'Primera.', 'Segunda.', 'sustituye'):
        assert texto in avisos[0]['detalle']
    assert nodos['sb:A']['definition'] == 'Texto viejo.'


def test_conflicto_dentro_de_un_mismo_fichero(carpeta):
    carpeta('0001-a.yaml', [_definicion('Con coma, sí.'), _definicion('Sin coma sí.'), _definicion('Con coma, sí.')])
    nodos = _nodos()
    avisos, _ = correcciones.aplicar(nodos)
    assert _reglas(avisos) == [('correccion_en_conflicto', 'sb:A')]
    assert 'dentro del propio fichero' in avisos[0]['detalle']
    assert nodos['sb:A']['definition'] == 'Texto viejo.'


def test_quitar_un_campo_y_darle_valor_es_un_conflicto(carpeta):
    carpeta('0001-a.yaml', [_definicion(None)])
    carpeta('0002-b.yaml', [_definicion('Segunda.')])
    assert _reglas(correcciones.aplicar(_nodos())[0]) == [('correccion_en_conflicto', 'sb:A')]


def test_un_conflicto_no_impide_aplicar_lo_demas(carpeta):
    carpeta('0001-a.yaml', [_definicion('Primera.'), _definicion('Otro nuevo.', 'sb:B')])
    carpeta('0002-b.yaml', [_definicion('Segunda.'), {'nodo': 'sb:A', 'campo': 'scopeNote', 'valor': 'Nota.'}])
    nodos = _nodos()
    correcciones.aplicar(nodos)
    assert nodos['sb:B']['definition'] == 'Otro nuevo.'
    assert nodos['sb:A'] == {'id': 'sb:A', 'definition': 'Texto viejo.', 'scopeNote': 'Nota.'}


def test_el_mismo_valor_o_campos_distintos_no_son_conflicto(carpeta):
    # Los valores se comparan ya limpios: un espacio sobrante no es una diferencia.
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    carpeta('0002-b.yaml', [_definicion('Primera.  '), {'nodo': 'sb:A', 'campo': 'scopeNote', 'valor': 'Nota.'}])
    nodos = _nodos()
    avisos, _ = correcciones.aplicar(nodos)
    assert _reglas(avisos) == []
    assert _reglas(avisos, 'aviso') == [('correccion_innecesaria', 'sb:A')]     # la repetida sobra
    assert nodos['sb:A'] == {'id': 'sb:A', 'definition': 'Primera.', 'scopeNote': 'Nota.'}


@pytest.mark.parametrize('estado', ['propuesta', 'rechazada'])
def test_solo_chocan_las_aprobadas(carpeta, estado):
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    carpeta('0002-b.yaml', [_definicion('Segunda.')], estado=estado)
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:A']['definition'] == 'Primera.'


@pytest.mark.parametrize('gana, pierde', [('0002', '0001'), ('0001', '0002')])
def test_la_sustitucion_declarada_decide_y_no_el_orden(carpeta, gana, pierde):
    carpeta(f'{pierde}-x.yaml', [_definicion('Pierde.'), _definicion('Se conserva.', 'sb:B')])
    carpeta(f'{gana}-x.yaml', [_definicion('Gana.')], sustituye=[pierde])
    nodos = _nodos()
    avisos, resumen = correcciones.aplicar(nodos)
    assert avisos == []
    assert nodos['sb:A']['definition'] == 'Gana.'
    assert nodos['sb:B']['definition'] == 'Se conserva.'    # solo se sustituye donde coinciden
    assert {c['id']: c['sustituye'] for c in resumen} == {gana: [pierde], pierde: []}


def test_la_sustitucion_es_transitiva(carpeta):
    carpeta('0001-a.yaml', [_definicion('Uno.')], sustituye=['0002'])
    carpeta('0002-b.yaml', [_definicion('Dos.')], sustituye=['0003'])
    carpeta('0003-c.yaml', [_definicion('Tres.')])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:A']['definition'] == 'Uno.'


def test_dos_sustitutas_de_la_misma_siguen_chocando_entre_si(carpeta):
    carpeta('0001-a.yaml', [_definicion('Uno.')])
    carpeta('0002-b.yaml', [_definicion('Dos.')], sustituye=['0001'])
    carpeta('0003-c.yaml', [_definicion('Tres.')], sustituye=['0001'])
    avisos, _ = correcciones.aplicar(_nodos())
    assert _reglas(avisos) == [('correccion_en_conflicto', 'sb:A')]
    assert '0001-a.yaml' not in avisos[0]['detalle']


def test_la_sustitucion_de_una_no_aprobada_no_cuenta(carpeta):
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    carpeta('0002-b.yaml', [_definicion('Segunda.')], estado='propuesta', sustituye=['0001'])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:A']['definition'] == 'Primera.'


@pytest.mark.parametrize('valor, detalle', [
    (['0009'], '0009'),            # no existe
    (['0001'], 'sí misma'),
    ('0002', 'lista'),             # un texto suelto se recorrería letra a letra
    ([145], 'comillas'),           # 0221 sin comillas es un número octal en YAML
])
def test_sustitucion_mal_declarada(carpeta, valor, detalle):
    carpeta('0001-a.yaml', [_definicion('Primera.')], sustituye=valor)
    carpeta('0002-b.yaml', [_definicion('Otro nuevo.', 'sb:B')])
    avisos, _ = correcciones.aplicar(_nodos())
    assert [a['regla'] for a in avisos] == ['sustitucion_no_valida']
    assert avisos[0]['nivel'] == 'error' and detalle in avisos[0]['detalle']


def test_sustitucion_circular(carpeta):
    carpeta('0001-a.yaml', [_definicion('Uno.')], sustituye=['0002'])
    carpeta('0002-b.yaml', [_definicion('Dos.')], sustituye=['0001'])
    nodos = _nodos()
    reglas = [a['regla'] for a in correcciones.aplicar(nodos)[0]]
    # No decide nada: además del ciclo, el conflicto sigue ahí.
    assert set(reglas) == {'sustitucion_circular', 'correccion_en_conflicto'}
    assert nodos['sb:A']['definition'] == 'Texto viejo.'


def test_sustitucion_que_no_sustituye_nada(carpeta):
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    carpeta('0002-b.yaml', [_definicion('Otro nuevo.', 'sb:B')], sustituye=['0001'])
    avisos, _ = correcciones.aplicar(_nodos())
    assert [(a['regla'], a['nivel']) for a in avisos] == [('sustitucion_sin_efecto', 'aviso')]


def test_identificador_de_correccion_repetido(carpeta):
    carpeta('0001-a.yaml', [_definicion('Primera.')])
    carpeta('0001-b.yaml', [_definicion('Otro nuevo.', 'sb:B')])
    assert [a['regla'] for a in correcciones.aplicar(_nodos())[0]] == ['correccion_id_repetido']


RECREAR = [{'nodo': 'sb:A', 'accion': 'eliminar'},
           {'nodo': 'sb:A', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico', 'definition': 'Recreado.'}}]


@pytest.mark.parametrize('cambios', [RECREAR, RECREAR[::-1], RECREAR[:1],
                                     [{'nodo': 'sb:A', 'accion': 'eliminar'}, _definicion('A la vez.')]])
def test_eliminar_choca_con_cualquier_otro_cambio_del_nodo(carpeta, cambios):
    carpeta('0001-a.yaml', [{'nodo': 'sb:A', 'campo': 'scopeNote', 'valor': 'Nota.'}])
    carpeta('0002-b.yaml', cambios)
    nodos = _nodos()
    avisos, _ = correcciones.aplicar(nodos)
    assert set(_reglas(avisos)) == {('correccion_en_conflicto', 'sb:A')}
    assert nodos == _nodos()


@pytest.mark.parametrize('numero', ['0001', '0003'])
def test_rehacer_un_nodo_con_sustitucion(carpeta, numero):
    """Eliminar y crear en la misma corrección rehace el nodo; lo que otra le hacía deja de contar."""
    carpeta('0002-b.yaml', [_definicion('Anterior.'), {'nodo': 'sb:A', 'campo': 'scopeNote', 'valor': 'Nota.'}])
    carpeta(f'{numero}-x.yaml', RECREAR, sustituye=['0002'])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:A'] == {'id': 'sb:A', 'tipo': 'SaberBasico', 'definition': 'Recreado.'}


def test_rehacer_un_nodo_que_solo_existia_por_la_sustituida(carpeta):
    carpeta('0001-a.yaml', [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico'}}])
    carpeta('0002-b.yaml', [{**c, 'nodo': 'sb:N'} for c in RECREAR], sustituye=['0001'])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:N']['definition'] == 'Recreado.'


def test_modificar_un_nodo_que_crea_una_correccion_posterior(carpeta):
    carpeta('0001-a.yaml', [{'nodo': 'sb:N', 'campo': 'scopeNote', 'valor': 'Nota.'}])
    carpeta('0002-b.yaml', [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'definition': 'Nuevo.'}}])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:N'] == {'id': 'sb:N', 'definition': 'Nuevo.', 'scopeNote': 'Nota.'}


def test_cambiar_lo_que_otra_correccion_crea_exige_sustituirla(carpeta):
    crear = [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico', 'definition': 'Nuevo.'}}]
    carpeta('0001-a.yaml', crear)
    carpeta('0002-b.yaml', [_definicion('Mejor.', 'sb:N')])
    assert _reglas(correcciones.aplicar(_nodos())[0]) == [('correccion_en_conflicto', 'sb:N')]
    carpeta('0002-b.yaml', [_definicion('Mejor.', 'sb:N')], sustituye=['0001'])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:N'] == {'id': 'sb:N', 'tipo': 'SaberBasico', 'definition': 'Mejor.'}


def test_crear_dos_veces_el_mismo_nodo_con_datos_distintos(carpeta):
    carpeta('0001-a.yaml', [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico'}}])
    carpeta('0002-b.yaml', [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'tipo': 'BloqueSaberes'}}])
    nodos = _nodos()
    assert _reglas(correcciones.aplicar(nodos)[0]) == [('correccion_en_conflicto', 'sb:N')]
    assert 'sb:N' not in nodos


@pytest.mark.parametrize('numero', ['0001', '0003'])
def test_crear_de_nuevo_lo_que_creaba_la_sustituida(carpeta, numero):
    def crear(**datos):
        return [{'nodo': 'sb:N', 'accion': 'crear', 'datos': {'tipo': 'SaberBasico', **datos}}]
    carpeta('0002-b.yaml', crear(definition='Anterior.', scopeNote='Sobra.'))
    carpeta(f'{numero}-x.yaml', crear(definition='Nuevo.'), sustituye=['0002'])
    nodos = _nodos()
    assert correcciones.aplicar(nodos)[0] == []
    assert nodos['sb:N'] == {'id': 'sb:N', 'tipo': 'SaberBasico', 'definition': 'Nuevo.'}


def test_retirar_con_dos_sustitutos_distintos(carpeta):
    carpeta('0001-a.yaml', [{'nodo': 'sb:A', 'accion': 'retirar', 'sustituido_por': 'sb:B'}])
    carpeta('0002-b.yaml', [{'nodo': 'sb:A', 'accion': 'retirar', 'sustituido_por': 'sb:C'}])
    assert _reglas(correcciones.aplicar(_nodos())[0]) == [('correccion_en_conflicto', 'sb:A')]


def test_retirar_deja_el_nodo_como_obsoleto(carpeta):
    carpeta('0001-x.yaml', [{'nodo': 'sb:A', 'accion': 'retirar', 'sustituido_por': 'sb:B'},
                            {'nodo': 'sb:B', 'campo': 'enunciados_curso', 'valor': {'curso:S02': 'Otro texto.'}}])
    nodos = _nodos()
    avisos, _ = correcciones.aplicar(nodos)
    assert avisos == []
    assert nodos['sb:A']['obsoleto'] is True and nodos['sb:A']['sustituido_por'] == 'sb:B'
    assert nodos['sb:A']['definition'] == 'Texto viejo.'
    assert nodos['sb:B']['enunciados_curso'] == {'curso:S02': 'Otro texto.'}
