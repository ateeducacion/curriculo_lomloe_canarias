# Cómo contribuir

Todo cambio entra por *pull request*. La CI pasa las pruebas (`python -m pytest`), construye
el corpus, lo valida, genera el RDF y lo valida con SHACL, lo contrasta con los documentos
oficiales y publica el resumen en la pestaña de la ejecución. Falla si `datos/` no está al
día, si hay errores de validación no aceptados, si el RDF no cumple las formas SHACL o si
queda alguna diferencia con los documentos sin explicar (`contrastar --estricto`).

Si cambias algo en `herramientas/`, añade o ajusta su prueba en `tests/` (el lector de ODT
se prueba con documentos mínimos construidos en memoria, ver `tests/conftest.py`). Las
correcciones y la identidad tienen además pruebas basadas en propiedades
(`tests/test_propiedades.py`, con Hypothesis): inventan corpus y correcciones y comprueban, entre
otras cosas, que el orden no cambia el resultado y que ningún conflicto pasa inadvertido.

## Registrar un documento oficial

1. Descarga el ODT desde la página oficial con el navegador (el portal no admite
   descargas automatizadas) y guárdalo en `fuentes/documentos/<etapa>/` con el mismo
   nombre que tiene en la URL.
2. Ejecuta `python -m herramientas.registrar_fuentes`: anota ruta, sha256 y fecha en el manifiesto.
3. Revisa en el manifiesto las `materias` propuestas para ese documento.
4. Ejecuta `python -m herramientas.contrastar` y revisa `informes/contraste.md`.

Las secciones del documento (qué rótulo corresponde a qué materia y curso) se deducen de
los cursos de cada materia en `config/materias.csv`: «1.º ESO», «2.º Bachillerato»,
«Tercer ciclo Educación Primaria» (que se contrasta con 5.º y 6.º)… Si varias materias del
documento comparten curso (Matemáticas A y B en 4.º ESO), la sección se busca por su
denominación. Solo si un documento usa otros rótulos hay que escribir `secciones` en el
manifiesto; sustituyen a las deducidas:

```yaml
secciones:
  1.º ESO: {materia: SMAT, curso: '01'}
  Tercer ciclo Educación Primaria: [{materia: PMAT, curso: '05'}, {materia: PMAT, curso: '06'}]
```

El lector de ODT está probado con los formatos de Infantil, Primaria, ESO, Bachillerato y
los ámbitos de diversificación (estos con `secciones` en el manifiesto, porque sus rótulos
—«Curso 1.º. Ámbito…»— no siguen el curso de la ESO).

## Rúbricas oficiales

Los ODT de las rúbricas se registran igual, pero van en `fuentes/rubricas/<etapa>/` y en la
sección `rubricas` del manifiesto (`id`, `etapa`, `titulo`, `norma` y `url_odt`). `construir` los
lee y escribe `datos/rubricas.json`. La materia, el curso y el número salen del encabezado y del
criterio que imprime cada tabla, y se comprueban con el corpus:

| Regla | Nivel | Qué pasa |
|---|---|---|
| `rubrica_fuente_alterada` | error | El fichero no es el del manifiesto: su sha256 es otro |
| `rubrica_no_reconocida` | error | La tabla no tiene criterio, los cuatro niveles y cuatro descriptores |
| `rubrica_sin_criterio` | error | El encabezado y el número no corresponden a ningún criterio del corpus |
| `rubrica_repetida` | error | Dos rúbricas dan el mismo criterio |
| `rubrica_de_otro_criterio` | error | El criterio impreso o los descriptores son los de otro criterio de la materia |
| `excepcion_rubrica_no_valida` | error | Una excepción ya no se aplica |
| `criterio_sin_rubrica` | error | Un criterio de Primaria o ESO no tiene rúbrica ni una excepción que lo explique |
| `rubrica_texto_distinto` | aviso | El criterio impreso no coincide palabra por palabra con el del corpus |
| `rubrica_niveles_iguales` | aviso | Dos niveles tienen el mismo descriptor |
| `rubrica_excluida` | aviso | Una excepción deja fuera la rúbrica |

Los detalles están en `informes/validacion.json`. Si el error es del documento, anótalo en
`config/excepciones_rubricas.yaml` con el motivo: ahí se asigna la rúbrica a su criterio o se
excluye. Los descriptores no se corrigen.

## Textos del BOC

`fuentes/boletines/` guarda el texto de cada norma tal como lo extrae `pdftotext` (poppler,
sin opciones) del PDF del BOC. El enlace y el sha256 del PDF están en el manifiesto
(`boletin_pdf`, `boletin_pdf_sha256`). Sirven para decidir qué versión de un texto es la
publicada cuando el documento y la exportación no coinciden.

En las resoluciones de las rúbricas, `pdftotext` mezcla las líneas de los cuatro descriptores,
que van en columnas: una frase puede no aparecer seguida. Busca la página por su número y, si hay
dudas, mira el PDF.

## Crear una materia que no está en la exportación

Añádela a `config/materias.csv` (código, código en identificadores, denominación, cursos y
documento), pon su código en las `materias` del documento en el manifiesto y ejecuta:

```bash
python -m herramientas.materia_desde_odt <id-del-documento>
```

Escribe una corrección `propuesta` que crea todos sus nodos desde el ODT, pasándolo por el
importador para que tengan la misma forma que los importados.

## Proponer una corrección

**Criterio:** el corpus refleja el documento oficial (el ODT de la web de currículos). Ante
una diferencia, lo normal es corregir el corpus con el documento. Hay dos excepciones, que se
deciden caso a caso y se documentan:

- El documento tiene una errata que el BOC desmiente (p. ej. un código de descriptor que no
  existe): el corpus conserva el valor correcto y la diferencia se explica con una nota en
  `config/notas_contraste.yaml` (`nodo`, `tipo` y `motivo`), salvo que el contraste ya la
  explique solo.
- El documento y el BOC no coinciden: se valida cuál prevalece y se anota en
  [`pendientes.md`](pendientes.md) («Diferencias con el BOC»).

Los huecos del corpus que un documento permite rellenar (enunciados de competencia y textos
de saber que faltan) no hace falta escribirlos a mano:

```bash
python -m herramientas.contrastar --proponer
```

escribe una corrección `propuesta` por documento y tipo de error, con la fuente y su sha256.
Tipos: textos de la versión publicada en el BOC (el del documento está en `fuentes/boletines/`
y el del corpus no), textos que solo difieren en espacios, textos ausentes en la exportación, explicaciones de bloque copiadas de otro curso,
textos de saber de otra materia y bloques de saberes con título y descripción juntos (ver
`CATEGORIAS` en `herramientas/contrastar.py`). Los saberes sin texto se emparejan por
contenido, no por número; los tramos que no casan uno a uno aparecen en el informe como
«revisar a mano». No toca las correcciones existentes ni repite cambios que ya cubren.

Para el resto, crea `correcciones/NNNN-descripcion-breve.yaml` (ver el formato en
`herramientas/correcciones.py` y los ejemplos 0001 y 0002) con `estado: propuesta`.
Para quitar un nodo ya publicado usa `accion: retirar` (con `sustituido_por` si otro lo
reemplaza): queda en el corpus como obsoleto y no se rompen los enlaces de quien lo use.
`accion: eliminar` es solo para nodos que nunca se publicaron.
La persona responsable del currículo la revisa y cambia el estado a `aprobada`, indicando
`aprobada_por`. Después:

```bash
python -m herramientas.construir
```

y sube también los cambios de `datos/` e `informes/`. Si la corrección resuelve
incidencias de `config/incidencias_aceptadas.yaml`, el informe lo indica: retíralas.

### Cuando dos correcciones tocan lo mismo

El orden de los ficheros no decide nada. Si dos correcciones aprobadas dan valores distintos al
mismo campo del mismo nodo, la construcción se detiene con `correccion_en_conflicto` y no aplica
ninguna de las dos. Se resuelve según el caso:

- **En ficheros distintos:** decide cuál prevalece y decláralo en ella con el `id` de la otra,
  entre comillas:

  ```yaml
  id: '0225'
  estado: aprobada
  aprobada_por: …
  sustituye: ['0208']
  ```

  La 0225 manda solo donde las dos coinciden; el resto de la 0208 se sigue aplicando. Si A
  sustituye a B y B a C, A también prevalece sobre C.

  **Ojo al editar una corrección que ya sustituye a otra, o que ya está sustituida:** la
  declaración vale para la corrección entera, no para un nodo concreto. Si añades un cambio que
  choca con la otra, no habrá error: prevalecerá la que tiene `sustituye`. Antes de editarla,
  revisa la columna «Sustituye a» del informe y comprueba que es lo que quieres.
- **Dentro de un mismo fichero:** deja un solo valor.

También hay que declarar la sustitución para eliminar o rehacer (`eliminar` y `crear`) un nodo que
otra corrección toca, y para cambiar un campo que otra corrección puso al crear el nodo.

| Regla | Nivel | Qué pasa |
|---|---|---|
| `correccion_en_conflicto` | error | Dos cambios aprobados se contradicen |
| `sustitucion_no_valida` | error | `sustituye` no es una lista de `id` entre comillas, o el `id` no existe |
| `sustitucion_circular` | error | Dos o más correcciones se sustituyen entre sí |
| `correccion_id_repetido` | error | Dos correcciones aprobadas usan el mismo `id` |
| `sustitucion_sin_efecto` | aviso | No coinciden en nada: la declaración sobra |

El informe (`informes/resumen.md`) indica a cuáles sustituye cada corrección.

## Reglas de cobertura

La validación comprueba que al currículo no le falten piezas:

| Regla (error) | Qué exige |
|---|---|
| `competencia_sin_criterios` | Cada competencia tiene al menos un criterio en cada curso en que se imparte su materia |
| `bloque_sin_criterios` | Cada competencia que agrupa un bloque competencial tiene algún criterio en ese bloque |
| `materia_curso_sin_saberes` | Cada materia tiene saberes básicos en cada uno de sus cursos |

Si es la norma la que deja una competencia fuera de un curso, anótalo en
`config/excepciones_cobertura.yaml` con la norma y el motivo. Hoy hay cuatro casos, los que
señalan los propios decretos: las competencias 4 y 8 de Geografía e Historia en 4.º de la ESO
(Decreto 30/2023) y la 9 y la 10 del Ámbito Lingüístico y Social en el segundo curso de los PDC
(Decreto 86/2025). Una excepción que ya no hace falta también es un error
(`excepcion_cobertura_no_valida`), para que la lista no se quede anticuada.

## Incorporar una exportación nueva de ProIDEAC

Sigue `fuentes/proideac/exportacion-1/LEEME.md`. El informe mostrará qué cambia y qué
correcciones ya no son necesarias.

## Ver el sitio en local

```bash
python -m herramientas.construir --dist
python -m herramientas.sitio --ttl dist/curriculo.ttl --destino dist/sitio --base http://localhost:8000/
python -m http.server 8000 -d dist/sitio
```

Con `--base` distinta de la de `config/corpus.yaml`, las URIs se reescriben para que los enlaces
funcionen en `http://localhost:8000/`. Si cambias `recursos/buscar.js` o `estilo.css`, recarga
sin caché.

## Publicar una versión

1. Actualiza `CHANGELOG.md` y la `version` de `config/corpus.yaml`, y registra los nodos de la
   versión: `python -m herramientas.identidad --registrar X.Y.Z` (escribe
   `publicaciones/X.Y.Z.csv`; súbelo en el mismo PR).
2. Fusiona en `main` con la CI en verde.
3. Crea la etiqueta: `git tag v1.0.0 && git push origin v1.0.0`. El flujo «Publicar versión»
   vuelve a comprobarlo todo, crea la *release* con `curriculo.json`, `rubricas.json`, los CSV,
   `curriculo.ttl` (con sus sha256) y el vocabulario `cur.ttl`, y despliega en GitHub Pages el
   sitio que hace resolubles las URIs y sirve de visor (`herramientas/sitio/`); al final comprueba que
   responden. Requiere Pages con *Source: GitHub Actions* y que el entorno `github-pages` admita las
   etiquetas `v*.*.*` (Settings → Environments).

Desde la 1.0, un nodo publicado no se borra: se retira (`accion: retirar`). La construcción
lo comprueba con la lista de nodos de la última versión publicada (`publicaciones/`): si
falta uno o cambia de tipo, da error. La numeración
de versiones está en el [README](../README.md#versiones-y-consumo).
