"""Rúbricas oficiales de los criterios de evaluación de Primaria y ESO.

Lee los ODT de la sección `rubricas` del manifiesto. Cada tabla es la rúbrica de un criterio:
el encabezado que la precede da la materia y el curso (o ciclo), y la fila del criterio, su número.
El identificador que resulta se comprueba con el corpus: el texto del criterio que imprime la
rúbrica se compara con el del nodo, y las diferencias se informan.

Nada se descarta en silencio: una tabla que no se puede leer o asignar es un error, salvo que
config/excepciones_rubricas.yaml diga qué hacer con ella y por qué.
"""
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from functools import lru_cache

from .comun import CONFIG, FUENTES, leer_yaml, materias_config, sha256
from .contrastar import _norma
from .odt import NS, TB, T, _parrafos_celda, _texto

NIVELES = ['Insuficiente', 'Suficiente/Bien', 'Notable', 'Sobresaliente']
RE_CRITERIO = re.compile(r'^(\d+)\.\s?(\d+)\.?\s*(.*)$')
RE_CURSO = re.compile(r'^(\d)\.?º (ESO|PDC)$|^(PRIMER|SEGUNDO|TERCER) CICLO DE EDUCACIÓN PRIMARIA$')
CICLOS = ['PRIMER', 'SEGUNDO', 'TERCER']


def leer(ruta):
    """Tablas del documento: encabezado, número y texto del criterio y los cuatro descriptores.

    Los textos son None si la tabla no tiene la estructura esperada.
    """
    with zipfile.ZipFile(ruta) as z:
        cuerpo = ET.fromstring(z.read('content.xml')).find('office:body/office:text', NS)
    tablas, encabezado = [], ''
    for el in cuerpo.iter():
        if el.tag in (T + 'p', T + 'h') and _texto(el).startswith('RÚBRICA'):
            encabezado = _texto(el)
        elif el.tag == TB + 'table':
            filas = [[' '.join(_parrafos_celda(c)) for c in fila if c.tag == TB + 'table-cell']
                     for fila in el.iter(TB + 'table-row')]
            criterio, niveles, descriptores = ([[], [], []] + filas)[-3:]
            m = RE_CRITERIO.match(criterio[0]) if criterio else None
            valida = (m and niveles == [n.upper() for n in NIVELES]
                      and len(descriptores) == len(NIVELES) and all(descriptores))
            tablas.append({'encabezado': encabezado, 'numero': f'{m[1]}.{m[2]}' if valida else None,
                           'texto': m[3] if valida else None, 'descriptores': descriptores if valida else None})
    return tablas


def prefijos(encabezado, materias):
    """«RÚBRICA – MATEMÁTICAS A – 4º ESO» -> ['SMMA04']; un ciclo de Primaria da sus dos cursos."""
    partes = encabezado.split(' – ')
    m = RE_CURSO.match(partes[-1])
    if len(partes) != 3 or not m:
        return []
    if m[3]:
        n = CICLOS.index(m[3])
        etapa, cursos = 'P', [2 * n + 1, 2 * n + 2]
    else:
        # El programa de diversificación (PDC) abarca 3.º y 4.º de la ESO.
        etapa, cursos = 'S', [int(m[1]) + (2 if m[2] == 'PDC' else 0)]
    materia = _norma(partes[1])
    # Las rúbricas de Segunda Lengua Extranjera valen para todos los idiomas de la materia.
    return [f"{etapa}{f['codigo_en_identificadores']}{c:02}" for f in materias.values() for c in cursos
            if f['etapa'] == etapa and f'{etapa}{c:02}' in f['cursos'].split('|')
            and materia in (_norma(f['denominacion']), _norma(re.sub(r'\s*\(.*\)$', '', f['denominacion'])))]


@lru_cache(maxsize=None)
def _raices(texto):
    return frozenset(p[:5] for p in _norma(texto).split() if len(p) > 3)


def _parecido(a, b):
    """Proporción de raíces de palabra comunes a los dos textos."""
    a, b = _raices(a), _raices(b)
    return len(a & b) / (len(a | b) or 1)


def _otro_criterio(texto, propio, criterios):
    """Criterio de la misma materia y curso al que el texto se parece claramente más que al suyo."""
    prefijo = propio.split('CE')[0] + 'CE'
    otro = max((c for c in criterios if c.startswith(prefijo)),
               key=lambda c: _parecido(texto, criterios[c]))
    return otro if _parecido(texto, criterios[otro]) > _parecido(texto, criterios[propio]) + 0.1 else None


def extraer(nodos, fuentes, excepciones=(), materias=None, raiz=FUENTES):
    """Devuelve (datos, avisos). `fuentes`: sección `rubricas` del manifiesto."""
    materias = materias_config() if materias is None else materias
    criterios = {n['id']: n.get('definition') or '' for n in nodos
                 if n['tipo'] == 'CriterioEvaluacion' and not n.get('obsoleto')}
    avisos, rubricas, usadas, tratados = [], [], set(), set()
    por_codigo = defaultdict(list)
    for i, x in enumerate(excepciones):
        por_codigo[x['fuente'], x['codigo']].append((i, x))

    def aviso(regla, nivel, nodo, detalle):
        avisos.append({'regla': regla, 'nivel': nivel, 'nodo': nodo, 'detalle': detalle})

    for f in fuentes:
        ruta = raiz / f['fichero']
        if sha256(ruta) != f['sha256']:
            aviso('rubrica_fuente_alterada', 'error', f['id'], f"{f['fichero']}: el sha256 no es el del manifiesto")
        for n, t in enumerate(leer(ruta), 1):
            donde = f"{f['id']}, tabla {n} ({t['encabezado']}, {t['numero']})"
            if t['descriptores'] is None:
                aviso('rubrica_no_reconocida', 'error', f"{f['id']}#{n}", f'{donde}: no tiene la estructura esperada')
                continue
            ids = [f"crit:{p}CE{t['numero']}" for p in prefijos(t['encabezado'], materias)]
            excluida = False
            for i, x in por_codigo[f['id'], ids[0].split(':')[1] if ids else None]:
                destino = x.get('criterio')
                if not destino:
                    usadas.add(i)
                    tratados.update(ids)
                    aviso('rubrica_excluida', 'aviso', ids[0], f"{donde}: {x['motivo']}")
                    excluida = True
                elif _norma(criterios.get(f'crit:{destino}')) == _norma(t['texto']):
                    usadas.add(i)
                    ids = [f'crit:{destino}']
                    break
            if excluida:
                continue
            ausentes = [c for c in ids if c not in criterios]
            repetidos = [c for c in ids if c in tratados]
            if not ids or ausentes or repetidos:
                regla = 'rubrica_repetida' if repetidos else 'rubrica_sin_criterio'
                aviso(regla, 'error', f"{f['id']}#{n}", f"{donde}: {', '.join(repetidos or ausentes) or 'sin materia'}")
                continue
            tratados.update(ids)
            for c in ids:
                for que, texto in (('el criterio impreso', t['texto']), ('el descriptor', t['descriptores'][1])):
                    otro = _otro_criterio(texto, c, criterios)
                    if otro:
                        aviso('rubrica_de_otro_criterio', 'error', c, f'{donde}: {que} corresponde a {otro}')
                if _norma(t['texto']) != _norma(criterios[c]):
                    aviso('rubrica_texto_distinto', 'aviso', c,
                          f"{donde}. Rúbrica: «{t['texto']}» Corpus: «{criterios[c]}»")
            if len(set(t['descriptores'])) < len(NIVELES):
                aviso('rubrica_niveles_iguales', 'aviso', ids[0], f'{donde}: dos niveles tienen el mismo descriptor')
            rubricas.append({'criterios': ids, 'fuente': f['id'], 'descriptores': t['descriptores']})

    for c in criterios:
        if c.startswith(('crit:P', 'crit:S')) and c not in tratados:
            aviso('criterio_sin_rubrica', 'error', c, 'ningún documento publica su rúbrica')
    for i, x in enumerate(excepciones):
        if i not in usadas:
            aviso('excepcion_rubrica_no_valida', 'error', x['codigo'],
                  f"{x['fuente']}: ninguna rúbrica coincide con la excepción")
    datos = {'niveles': NIVELES,
             'fuentes': {f['id']: {'titulo': f['titulo'], 'url': f['url_odt'], 'sha256': f['sha256']} for f in fuentes},
             'rubricas': rubricas}
    return datos, avisos


def construir(nodos):
    return extraer(nodos, leer_yaml(FUENTES / 'manifiesto.yaml')['rubricas'],
                   leer_yaml(CONFIG / 'excepciones_rubricas.yaml').get('excepciones') or [])
