"""Aplica las correcciones de correcciones/*.yaml sobre los nodos importados.

Formato de un fichero de corrección:

    id: '0001'
    titulo: Texto breve
    motivo: Por qué hace falta
    fuente: {documento: eso-matematicas, ubicacion: '…'}
    estado: propuesta | aprobada | rechazada
    aprobada_por: nombre o usuario
    sustituye: ['0208']   # opcional: correcciones a las que esta sustituye donde coinciden
    cambios:
      - {nodo: ce:SMATC2, campo: definition, valor: '…'}
      - {nodo: sb:ZZZZ, campo: scopeNote, valor: null}   # quita el campo
      - {nodo: sb:XXXX, accion: retirar, sustituido_por: sb:WWWW}   # queda como obsoleto
      - {nodo: sb:XXXX, accion: eliminar}   # solo antes de la 1.0: después, retirar
      - {nodo: sb:YYYY, accion: crear, datos: {tipo: SaberBasico, …}}

Solo se aplican las correcciones con estado «aprobada». Si un cambio ya no altera
nada (la fuente ya trae ese valor), se avisa de que la corrección puede retirarse.

El resultado no depende del orden de los ficheros ni del de los cambios. Dos cambios
aprobados que dan valores distintos al mismo campo del mismo nodo son un error
(`correccion_en_conflicto`), también dentro de un fichero, y no se aplica ninguno de los dos.
También lo son eliminar (o rehacer: eliminar y crear) un nodo que otra corrección toca, y
crearlo dos veces con datos distintos. Entre dos correcciones se resuelve con `sustituye` en
la que debe prevalecer; dentro de un fichero, dejando un solo valor. `sustituye` vale para la
corrección entera: un choque nuevo entre dos correcciones ya relacionadas no da error.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from itertools import combinations

from .comun import CORRECCIONES, leer_yaml
from .importar_proideac import _nfc


def _limpiar(x):
    """Textos en NFC, sin espacios de no separación, repetidos ni en los extremos, como los importados."""
    if isinstance(x, str):
        return re.sub(r'[ \xa0]{2,}|\xa0', ' ', _nfc(x)).strip()
    if isinstance(x, dict):
        return {k: _limpiar(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_limpiar(v) for v in x]
    return x

CAMPOS_EDITABLES = {'definition', 'enunciados_curso', 'scopeNote', 'prefLabel', 'descriptores', 'agrupa', 'broader',
                    'bloque'}


def cargar():
    return [(ruta.name, _limpiar(leer_yaml(ruta))) for ruta in sorted(CORRECCIONES.glob('*.yaml'))]


_CHOCA = object()   # valor de un campo al que su propia corrección da varios distintos


@dataclass
class _Efecto:
    """Lo que una corrección hace a un nodo, sin importar en qué orden escriba sus cambios."""
    fichero: str
    elimina: bool = False
    crea: bool = False
    choca: bool = False                          # contradice su propia existencia: no se aplica nada
    orden: tuple = ()                            # posición de su último cambio estructural, para los avisos
    datos: dict = field(default_factory=dict)    # campos con los que crea el nodo
    campos: dict = field(default_factory=dict)   # campos que modifica: {campo: valor}; None lo quita
    ordenes: dict = field(default_factory=dict)  # {campo: posición de su último cambio}

    def valores(self):
        return {**self.datos, **self.campos}


def aplicar(nodos):
    """Aplica las correcciones aprobadas sobre `nodos`. Devuelve los avisos y el resumen por fichero."""
    avisos, resumen, aprobadas = [], [], []

    def avisar(orden, *aviso):
        avisos.append((orden, _aviso(*aviso)))

    cargadas = cargar()
    for nombre, c in cargadas:
        estado = c.get('estado', 'propuesta')
        sustituye = c.get('sustituye') or []
        resumen.append({'fichero': nombre, 'id': c.get('id'), 'titulo': c.get('titulo'),
                        'estado': estado, 'cambios': len(c.get('cambios') or []),
                        'sustituye': sustituye if isinstance(sustituye, list) else [sustituye]})
        if estado == 'aprobada':
            aprobadas.append((nombre, c))

    ids = [c.get('id') for _, c in cargadas]
    declaradas, prevalece = _sustituciones(aprobadas, ids, avisar)
    por_nodo = defaultdict(dict)
    for i, (nombre, c) in enumerate(aprobadas):
        _leer_cambios(i, nombre, c.get('cambios') or [], por_nodo, avisar)
    con_efecto = set()
    for nid, efectos in por_nodo.items():
        con_efecto |= {(i, j) for i, j in declaradas
                       if i in efectos and j in efectos and _coinciden(efectos[i], efectos[j])}
        _aplicar_nodo(nodos, nid, efectos, prevalece, avisar)
    for i, j in sorted(declaradas - con_efecto):
        avisar((i, -1), 'sustitucion_sin_efecto', 'aviso', None, aprobadas[i][0],
               f'No coincide en ningún nodo y campo con {aprobadas[j][0]}: «sustituye» sobra')
    return [a for _, a in sorted(avisos, key=lambda x: x[0])], resumen


def _sustituciones(aprobadas, ids, avisar):
    """Pares (i, j) de posiciones en `aprobadas` en que i sustituye a j: los declarados y su cierre transitivo.

    Solo cuentan las declaraciones de correcciones aprobadas. Las circulares no deciden nada.
    """
    posicion, directas = {}, defaultdict(set)
    for i, (nombre, c) in enumerate(aprobadas):
        if c.get('id') in posicion:
            avisar((i, -1), 'correccion_id_repetido', 'error', None, nombre,
                   f"{aprobadas[posicion[c.get('id')]][0]} ya usa el id {c.get('id')}")
        posicion.setdefault(c.get('id'), i)
    for i, (nombre, c) in enumerate(aprobadas):
        declarado = c.get('sustituye') or []
        if not isinstance(declarado, list):
            avisar((i, -1), 'sustitucion_no_valida', 'error', None, nombre,
                   f"«sustituye» tiene que ser una lista: ['{declarado}']")
            continue
        for otra in declarado:
            if not isinstance(otra, str):
                problema = f'El id {otra} de «sustituye» tiene que ir entre comillas'
            elif otra == c.get('id'):
                problema = 'Una corrección no puede sustituirse a sí misma'
            elif otra not in ids:
                problema = f'Sustituye a {otra}, que no existe'
            else:
                if otra in posicion:         # si no está aprobada no se aplica: no hay nada que sustituir
                    directas[i].add(posicion[otra])
                continue
            avisar((i, -1), 'sustitucion_no_valida', 'error', None, nombre, problema)

    def alcanza(i):
        vistos, pila = set(), list(directas.get(i, ()))
        while pila:
            j = pila.pop()
            if j not in vistos:
                vistos.add(j)
                pila += directas.get(j, ())
        return vistos

    cierre = {i: alcanza(i) for i in list(directas)}
    for i in cierre:
        if i in cierre[i]:
            avisar((i, -1), 'sustitucion_circular', 'error', None, aprobadas[i][0],
                   'Se sustituye a sí misma a través de otras: ' +
                   ', '.join(aprobadas[j][0] for j in sorted(cierre[i]) if i in cierre.get(j, ())))
    prevalece = {(i, j) for i, js in cierre.items() for j in js if i not in cierre.get(j, ())}
    return {(i, j) for i, js in directas.items() for j in js} & prevalece, prevalece


def _leer_cambios(i, nombre, cambios, por_nodo, avisar):
    """Reúne por nodo los cambios de una corrección y avisa de los que se contradicen entre sí."""
    valores, creaciones = defaultdict(list), defaultdict(list)
    for k, ch in enumerate(cambios):
        nid, accion, orden = ch.get('nodo'), ch.get('accion', 'modificar'), (i, k)
        campos = {ch.get('campo'): ch.get('valor')}
        if accion == 'retirar':
            # Un nodo publicado no desaparece: queda marcado como obsoleto, con su sustituto si lo hay.
            campos = {'obsoleto': True, **({'sustituido_por': ch['sustituido_por']} if ch.get('sustituido_por') else {})}
        elif accion not in ('crear', 'eliminar') and ch.get('campo') not in CAMPOS_EDITABLES:
            avisar(orden, 'correccion_campo_no_editable', 'error', nid, nombre, f"Campo no editable: {ch.get('campo')}")
            continue
        e = por_nodo[nid].setdefault(i, _Efecto(nombre))
        e.orden = orden
        if accion == 'eliminar':
            e.elimina = True
        elif accion == 'crear':
            e.crea = True
            creaciones[nid].append(ch.get('datos') or {})
        else:
            for campo, valor in campos.items():
                valores[nid, campo].append(valor)
                e.ordenes[campo] = orden

    for nid, lista in creaciones.items():
        e = por_nodo[nid][i]
        e.datos = lista[0]
        e.choca = any(datos != lista[0] for datos in lista)
        for campo in e.datos:
            if (nid, campo) in valores:
                valores[nid, campo].insert(0, e.datos[campo])
    for (nid, campo), lista in valores.items():
        e = por_nodo[nid][i]
        distintos = _distintos(lista)
        e.campos[campo] = lista[0]
        if len(distintos) > 1:
            e.campos[campo] = _CHOCA
            avisar(e.ordenes[campo], 'correccion_en_conflicto', 'error', nid, nombre,
                   f'{campo} recibe valores distintos dentro del propio fichero: '
                   + ' / '.join(_corto(v) for v in distintos) + '. Deja solo el que valga')
        elif len(lista) > 1:
            avisar(e.ordenes[campo], 'correccion_innecesaria', 'aviso', nid, nombre,
                   f'El fichero repite el mismo valor de {campo}; basta una vez')
        e.choca |= e.elimina and not e.crea
    for nid, efectos in por_nodo.items():
        if i in efectos and efectos[i].choca:
            avisar(efectos[i].orden, 'correccion_en_conflicto', 'error', nid, nombre,
                   'El propio fichero elimina el nodo y lo modifica, o lo crea con datos distintos')


def _coinciden(a, b):
    """Si `a` sustituye a `b` en un nodo que tocan las dos: lo elimina o rehace, o cambia algún campo suyo."""
    return a.elimina or (a.crea and b.crea) or bool(a.valores().keys() & b.valores().keys())


def _sin_lo_sustituido(efectos, prevalece):
    """Los efectos de cada corrección sin lo que otra que la sustituye decide en su lugar."""
    vigentes = {}
    for j, e in efectos.items():
        sustitutas = [efectos[i] for i in efectos if (i, j) in prevalece]
        if any(s.elimina for s in sustitutas):
            continue
        fuera = {campo for s in sustitutas for campo in s.valores()}
        crea = e.crea and not any(s.crea for s in sustitutas)
        vigentes[j] = replace(e, crea=crea,
                              datos={c: v for c, v in e.datos.items() if crea and c not in fuera},
                              campos={c: v for c, v in e.campos.items() if c not in fuera})
    return vigentes


def _choque_de_nodo(a, b):
    """Dos correcciones sin relación que no se ponen de acuerdo en si el nodo existe o con qué se crea."""
    if a.elimina and b.elimina:
        return (a.crea, a.valores()) != (b.crea, b.valores())
    return a.elimina or b.elimina or (a.crea and b.crea and a.datos != b.datos)


def _aplicar_nodo(nodos, nid, efectos, prevalece, avisar):
    base = nodos.get(nid)
    vigentes = _sin_lo_sustituido(efectos, prevalece)
    choques = [(i, j) for i, j in combinations(sorted(vigentes), 2)
               if (i, j) not in prevalece and (j, i) not in prevalece
               and _choque_de_nodo(vigentes[i], vigentes[j])]
    for i, j in choques:
        a, b = vigentes[i], vigentes[j]
        avisar(_ultimo(b), 'correccion_en_conflicto', 'error', nid, b.fichero,
               f'No es compatible con {a.fichero}: una elimina o crea el nodo y la otra también lo cambia. {_COMO}')
    if choques or any(e.choca for e in vigentes.values()):
        return

    if any(e.elimina for e in vigentes.values()):
        # Rehacer un nodo que solo existía porque lo creaba la corrección sustituida no es un error.
        if base is None and not any(e.crea for e in efectos.values()):
            e = next(e for e in vigentes.values() if e.elimina)
            avisar(e.orden, 'correccion_nodo_inexistente', 'error', nid, e.fichero, 'El nodo no existe')
        nodos.pop(nid, None)
        base = None

    asignaciones = defaultdict(list)     # campo -> [(orden, fichero, valor, si lo pone al crear el nodo)]
    for i in sorted(vigentes):
        e = vigentes[i]
        if e.crea and nid in nodos:
            avisar(e.orden, 'correccion_innecesaria', 'aviso', nid, e.fichero, 'El nodo ya existe')
        elif e.crea:
            nodos[nid] = {'id': nid}
            for campo, valor in e.datos.items():
                if campo not in e.campos:
                    asignaciones[campo].append((e.orden, e.fichero, valor, True))
    for i in sorted(vigentes):
        for campo, valor in vigentes[i].campos.items():
            asignaciones[campo].append((vigentes[i].ordenes[campo], vigentes[i].fichero, valor, False))

    for campo, lista in asignaciones.items():
        orden, fichero, valor, al_crear = lista[-1]
        if nid not in nodos:
            for orden, fichero, _, _ in lista:
                avisar(orden, 'correccion_nodo_inexistente', 'error', nid, fichero, 'El nodo no existe')
            continue
        if any(v is _CHOCA for _, _, v, _ in lista):
            continue                     # ya avisado al leer el fichero
        if len(_distintos([v for _, _, v, _ in lista])) > 1:
            avisar(orden, 'correccion_en_conflicto', 'error', nid, fichero,
                   f'{campo} recibe valores distintos de varias correcciones: '
                   + ' / '.join(f'{_corto(v)} ({f})' for _, f, v, _ in lista) + f'. {_COMO}')
            continue
        if len(lista) > 1:
            avisar(orden, 'correccion_innecesaria', 'aviso', nid, fichero,
                   f'{lista[0][1]} ya da este valor a {campo}; la corrección puede retirarse')
        elif base is not None and base.get(campo) == valor:
            avisar(orden, 'correccion_innecesaria', 'aviso', nid, fichero,
                   f'La base ya trae este valor de {campo}; la corrección puede retirarse')
        if valor is None and not al_crear:
            nodos[nid].pop(campo, None)
        else:
            nodos[nid][campo] = valor


_COMO = "Decide cuál prevalece y añádele «sustituye: ['<id de la otra>']»"


def _ultimo(e):
    return max([e.orden, *e.ordenes.values()])


def _distintos(valores):
    return [v for k, v in enumerate(valores) if v not in valores[:k]]


def _corto(valor, n=160):
    if valor is None:
        return '(sin valor)'
    texto = str(valor)
    return f'«{texto[:n]}…»' if len(texto) > n else f'«{texto}»'


def _aviso(regla, nivel, nodo, fichero, detalle):
    return {'regla': regla, 'nivel': nivel, 'nodo': nodo, 'detalle': f'{fichero}: {detalle}'}
