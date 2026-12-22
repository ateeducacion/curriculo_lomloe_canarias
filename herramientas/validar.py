"""Reglas de validación sobre el corpus ya corregido.

Nivel «error»: el corpus no debería publicarse con ese problema, salvo que figure en
config/incidencias_aceptadas.yaml. Nivel «aviso»: se informa, pero no bloquea.

Las reglas de cobertura (`_cobertura`) comprueban que no falten piezas. Los casos en que la norma
deja una competencia fuera de un curso están en config/excepciones_cobertura.yaml.
"""
import re
from collections import defaultdict

import jsonschema

from .comun import ESQUEMA, leer_json


def _natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]


def _ciclo(curso):
    """Unidad que comparte la explicación oficial: el ciclo en Infantil y Primaria, el curso en el resto."""
    letra, n = curso.rsplit(':', 1)[1][0], int(curso[-2:])
    if letra == 'P':
        return f'P-{(n + 1) // 2}'
    if letra == 'I':
        return f'I-{1 if n <= 3 else 2}'
    return curso


def _cobertura(nodos, excepciones, a):
    """Que el currículo esté completo: lo que cada decreto promete tiene que estar en el corpus.

    - Cada competencia tiene al menos un criterio en cada curso de su materia: su grado de
      consecución en cada nivel «viene determinado por los criterios de evaluación» (artículo 2
      de los decretos 196/2022, 211/2022 y 30/2023).
    - Cada competencia que agrupa un bloque competencial tiene algún criterio en ese bloque,
      que «integra» las competencias y sus criterios.
    - Cada materia en un curso tiene saberes básicos.
    """
    vigentes = [n for n in nodos.values() if not n.get('obsoleto')]
    criterios = [n for n in vigentes if n['tipo'] == 'CriterioEvaluacion']
    por_curso = {(n.get('broader'), n.get('curso')) for n in criterios}
    por_bloque = {(n.get('broader'), n.get('bloque')) for n in criterios}
    con_saberes = {n.get('materia_curso') for n in vigentes if n['tipo'] == 'SaberBasico'}

    exceptuadas = set()
    for e in excepciones:
        ce = e.get('competencia')
        for dato in ('norma', 'motivo'):
            if not e.get(dato):
                a('excepcion_cobertura_no_valida', 'error', ce, f'A la excepción le falta «{dato}»')
        if ce not in nodos:
            a('excepcion_cobertura_no_valida', 'error', ce, 'La competencia de la excepción no existe')
            continue
        for curso in e.get('cursos') or []:
            exceptuadas.add((ce, curso))
            if curso not in nodos.get(nodos[ce].get('materia'), {}).get('cursos', []):
                a('excepcion_cobertura_no_valida', 'error', ce, f'La materia no se imparte en {curso}')
            elif (ce, curso) in por_curso:
                a('excepcion_cobertura_no_valida', 'error', ce,
                  f'La competencia sí tiene criterios en {curso}: quita la excepción')

    for n in vigentes:
        if n['tipo'] == 'CompetenciaEspecifica':
            faltan = [c for c in nodos.get(n.get('materia'), {}).get('cursos', [])
                      if (n['id'], c) not in por_curso and (n['id'], c) not in exceptuadas]
            if faltan:
                a('competencia_sin_criterios', 'error', n['id'],
                  f"Sin ningún criterio de evaluación en {', '.join(faltan)}, donde se imparte la materia")
        elif n['tipo'] == 'BloqueCompetencial':
            faltan = [ce for ce in n.get('agrupa', []) if (ce, n['id']) not in por_bloque]
            if faltan:
                a('bloque_sin_criterios', 'error', n['id'],
                  f"Agrupa {', '.join(faltan)}, pero no contiene ningún criterio suyo")
        elif n['tipo'] == 'MateriaCurso' and n['id'] not in con_saberes:
            a('materia_curso_sin_saberes', 'error', n['id'], 'La materia no tiene saberes básicos en este curso')


def validar(corpus, descriptores_validos, excepciones_cobertura=()):
    av = []

    def a(regla, nivel, nodo, detalle):
        av.append({'regla': regla, 'nivel': nivel, 'nodo': nodo, 'detalle': detalle})

    esquema = leer_json(ESQUEMA)
    for e in sorted(jsonschema.Draft202012Validator(esquema).iter_errors(corpus), key=lambda e: list(e.path)):
        ruta = list(e.path)
        nodo = corpus['nodos'][ruta[1]]['id'] if len(ruta) > 1 and ruta[0] == 'nodos' else None
        a('esquema', 'error', nodo, e.message[:200])

    nodos = {n['id']: n for n in corpus['nodos']}
    hijos = defaultdict(list)
    for n in corpus['nodos']:
        for campo in ('broader', 'bloque', 'materia', 'materia_curso', 'curso', 'etapa', 'sustituido_por'):
            if campo in n and n[campo] not in nodos:
                a('referencia_rota', 'error', n['id'], f'{campo} apunta a {n[campo]}, que no existe')
        for ref in n.get('agrupa', []):
            if ref not in nodos:
                a('referencia_rota', 'error', n['id'], f'agrupa apunta a {ref}, que no existe')
        if 'broader' in n:
            hijos[n['broader']].append(n)

    for n in corpus['nodos']:
        if not n.get('obsoleto') and nodos.get(n.get('broader'), {}).get('obsoleto'):
            a('padre_obsoleto', 'error', n['id'], f"Cuelga de {n['broader']}, que está retirado")
        if nodos.get(n.get('sustituido_por'), {}).get('obsoleto'):
            a('sustituto_obsoleto', 'error', n['id'], f"Su sustituto {n['sustituido_por']} también está retirado")

    _cobertura(nodos, excepciones_cobertura, a)

    criterios_por_ce_curso = defaultdict(list)
    explicaciones = defaultdict(list)
    for n in corpus['nodos']:
        t = n['tipo']
        if t == 'CompetenciaEspecifica' and not n.get('definition'):
            a('ce_sin_enunciado', 'error', n['id'], 'Falta el enunciado de la competencia específica')
        if t == 'CriterioEvaluacion':
            if not n.get('definition'):
                a('criterio_sin_texto', 'error', n['id'], 'Falta el texto del criterio')
            if not n.get('descriptores'):
                a('criterio_sin_descriptores', 'aviso', n['id'], 'El criterio no tiene descriptores')
            criterios_por_ce_curso[(n['broader'], n['curso'])].append(int(n['notation'].rsplit('.', 1)[1]))
        if t in ('CriterioEvaluacion', 'BloqueCompetencial'):
            validos = descriptores_validos.get(n['etapa'], set())
            for d in n.get('descriptores', []):
                if d not in validos:
                    a('descriptor_desconocido', 'error', n['id'], f'Descriptor no previsto para la etapa: {d}')
        if t == 'BloqueCompetencial' and n.get('scopeNote'):
            explicaciones[(n['materia'], n['notation'].rsplit('BC', 1)[1], n['scopeNote'])].append(n['id'])
        if t == 'BloqueCompetencial' and not n.get('scopeNote'):
            a('bloque_sin_explicacion', 'aviso', n['id'], 'El bloque competencial no tiene explicación')
        if t == 'SaberBasico':
            if not n.get('definition'):
                if hijos.get(n['id']):
                    a('encabezado_sin_texto', 'aviso', n['id'], 'Encabezado de saberes sin texto')
                else:
                    a('saber_sin_texto', 'error', n['id'], 'Falta el texto del saber')
        if t == 'BloqueSaberes' and not n.get('definition'):
            a('bloque_saberes_sin_titulo', 'error', n['id'], 'Falta el título del bloque de saberes')

    for (ce, curso), numeros in criterios_por_ce_curso.items():
        if sorted(numeros) != list(range(1, len(numeros) + 1)):
            a('numeracion_criterios', 'aviso', ce, f'Numeración de criterios no continua en {curso}: {sorted(numeros)}')
    for padre, lista in hijos.items():
        saberes = [h for h in lista if h['tipo'] == 'SaberBasico']
        if saberes:
            ult = sorted(int(h['notation'].rsplit('.', 1)[1]) for h in saberes)
            if ult != list(range(1, len(ult) + 1)):
                a('numeracion_saberes', 'aviso', padre, f'Numeración de saberes no continua: {ult}')
    for (materia, num, _), ids in explicaciones.items():
        if len({_ciclo(nodos[i]['curso']) for i in ids}) > 1:
            a('explicacion_repetida_entre_cursos', 'aviso', sorted(ids, key=_natural)[0],
              'Misma explicación del bloque competencial en ' + ', '.join(sorted(ids, key=_natural)))
    return av
