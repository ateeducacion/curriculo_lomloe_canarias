# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
Versiones: **parche** = correcciones de texto; **menor** = nodos nuevos o retirados;
**mayor** = cambio de marco normativo o del modelo de datos.

## [Sin publicar]

## [1.1.7] - 2026-12-24

Los datos del currículo no cambian respecto a la 1.1.6 (mismos 15.438 nodos).

### Añadido
- `rubricas.json` (y su sha256): las rúbricas oficiales de los criterios de evaluación de Primaria, ESO y los ámbitos de diversificación, con los cuatro descriptores de cada una y los criterios a los que corresponde. Se extraen de los 51 ODT de la Consejería (resoluciones de 15 de mayo de 2025 y de 2 de octubre de 2026), que quedan en `fuentes/rubricas/`. `curriculo.json` no cambia (#33).
- Validación: cada rúbrica se comprueba con el texto de su criterio en el corpus. Las erratas de los documentos están en `config/excepciones_rubricas.yaml` (#33).
- Texto del BOC de las dos resoluciones de las rúbricas (`fuentes/boletines/`), con el enlace y el sha256 de su PDF en el manifiesto (#34).

## [1.1.6] - 2026-12-22

Los datos del currículo no cambian respecto a la 1.1.5 (mismos 15.438 nodos).

### Añadido
- Validación: dos correcciones aprobadas que se contradicen son un error (`correccion_en_conflicto`), también dentro de un mismo fichero. Una corrección declara que prevalece sobre otra con `sustituye: ['<id>']` (#30).
- Validación: reglas de cobertura. Cada competencia tiene criterios en cada curso de su materia, cada bloque competencial contiene criterios de las competencias que agrupa y cada materia en un curso tiene saberes. Las cuatro excepciones que establecen los decretos 30/2023 y 86/2025 están en `config/excepciones_cobertura.yaml` (#30).
- Pruebas basadas en propiedades (Hypothesis) de las correcciones y de la identidad entre versiones (#30).

### Cambiado
- El resultado de aplicar las correcciones ya no depende del orden de los ficheros ni del de sus cambios. Las seis correcciones que rehacían o cambiaban lo que otra había puesto lo declaran con `sustituye` (0212, 0214, 0216, 0221, 0225 y 0229), y la 0237 da un solo valor al enunciado de `ce:PC9NC1` (#30).

## [1.1.5] - 2026-11-30

Los datos del currículo no cambian respecto a la 1.1.4 (mismos 15.438 nodos).

### Añadido
- Sitio: tarjeta para compartir enlaces (`og:image` de 1200×630 con el logo del ATE y una captura de la portada) y etiquetas Open Graph y Twitter en todas las páginas.

### Corregido
- Documentación, «Cómo se organiza el currículo»: el esquema y sus definiciones siguen ahora el texto de los decretos. La vinculación con los descriptores operativos es de la competencia específica, y la contribución, de cada criterio; el bloque competencial las integra, no «moviliza» descriptores. En Infantil, sin descriptores, los criterios remiten directamente a las competencias clave. La explicación del bloque competencial orienta sobre los saberes básicos, que se establecen aparte (flecha discontinua).

## [1.1.4] - 2026-11-27

Los datos del currículo no cambian respecto a la 1.1.3 (mismos 15.438 nodos).

### Añadido
- `CITATION.cff`, para que GitHub ofrezca «Cite this repository».

### Cambiado
- Sitio: rediseño de las páginas para personas. La portada lleva el buscador delante, un recuadro que explica cómo se lee un código y un índice de etapas con todos los cursos a un clic. La materia en un curso permite saltar a la misma materia en otros cursos, muestra cuántos criterios, saberes y bloques hay en cada pestaña y tiene un índice de competencias. Cada criterio y cada ficha llevan un botón para copiar el código (y, en la ficha, el código con el texto). Los resultados de búsqueda resaltan las palabras encontradas. La tipografía (Atkinson Hyperlegible, licencia OFL) se sirve desde el propio sitio, sin peticiones a terceros.

## [1.1.3] - 2026-11-27

Los datos del currículo no cambian respecto a la 1.1.2 (mismos 15.438 nodos).

### Añadido
- Sitio: sección de documentación (`documentacion/`) para docentes y asesores: objetivos del proyecto, cómo se organiza el currículo (con un esquema de sus elementos y relaciones), fuentes, revisión y erratas detectadas en las fuentes oficiales, y cómo leer los códigos, enlazar elementos y descargar los datos. Las cifras y la versión se rellenan al generar el sitio.
- Sitio: logo del Área de Tecnología Educativa en la cabecera, que pasa a fondo blanco, con enlace a la documentación. El pie indica que es una herramienta informativa que no sustituye a la normativa publicada en el BOC.

### Cambiado
- Contrato de Omeka S (`docs/omeka.md`): los dos conjuntos llevan `dcterms:title` y se localizan por su `dcterms:identifier`; el de retirados es `<base>id/curriculo/retirados`. La nota «Retirado en la versión X» nombra la primera versión cargada en la que el nodo figura como retirado y no cambia después. Lo aplica el módulo EducationalCurriculum.

## [1.1.2] - 2026-11-10

Los datos del currículo no cambian respecto a la 1.1.1 (mismos 15.438 nodos).

### Añadido
- Sitio de GitHub Pages para personas: portada con buscador, navegación por etapa, curso y materia, la materia en un curso con pestañas (competencias y criterios, saberes básicos, bloques competenciales) y fichas con lo relacionado. Buscador estático con sugerencias y página de resultados filtrable por etapa, tipo y materia (`buscar.json` y MiniSearch 7.2.0). Las URIs y sus `index.ttl` no cambian.
- `curriculo.json` lleva la base de las URIs (`corpus.uri_base`), para que quien lo cargue en Omeka S u otro sistema construya las mismas URIs que el Turtle (contrato en `docs/omeka.md`).

### Cambiado
- Validación: el aviso `explicacion_repetida_entre_cursos` ya no cuenta los cursos de un mismo ciclo de Infantil o Primaria, que comparten la explicación oficial (de 184 avisos a 2; los dos que quedan, de Matemáticas y Matemáticas B de ESO, los repite el propio documento).
- Contraste: el informe lista los saberes que el documento oficial numera de otra forma (35: Matemáticas de 1.º y 2.º de Primaria, Lengua Castellana de 5.º y 6.º de Primaria y Filosofía). Sus códigos se mantienen para no romper identificadores publicados (tarea 6.5).

## [1.1.1] - 2026-11-08

### Corregido
- Sitio de las URIs: las fichas de etapa enlazan sus materias y las de curso, sus materias en curso, de modo que desde la portada se llega navegando a todas las URIs (en la 1.1.0 el recorrido se cortaba en los cursos).

## [1.1.0] - 2026-11-08

Datos enlazados publicados: las URIs del Turtle responden en GitHub Pages. El contenido del
corpus no cambia respecto a la 1.0.0 (mismos 15.438 nodos).

### Añadido
- Identidad entre versiones (`herramientas/identidad.py`): la construcción da error si falta un nodo de la última versión publicada o cambia de tipo. Lista de la 1.0.0 en `publicaciones/1.0.0.csv`.
- URIs resolubles (`herramientas/sitio.py`): cada URI del Turtle tiene en GitHub Pages una ficha HTML mínima y su Turtle (`<URI>/index.ttl`), y el vocabulario responde en `def/cur`. El flujo «Publicar versión» despliega el sitio y comprueba que las URIs responden; la validación de los PR detecta enlaces rotos.

## [1.0.0] - 2026-11-06

Primera versión estable. El corpus cubre Infantil, Primaria, ESO, Bachillerato (con sus
optativas) y los ámbitos de diversificación, y está contrastado con los 105 documentos
oficiales: 104 coinciden por completo y el otro difiere solo en 4 erratas de descriptores del
propio documento. Se publica en JSON, CSV y SKOS (Turtle).

Conocido: las URIs del RDF (GitHub Pages) aún no resuelven; se publicarán en una versión
posterior. Pendiente de revisar los códigos de ProIDEAC que no cuadran con la numeración de su
texto (tarea 3.5). Ver `docs/pendientes.md`.

### Añadido
- Estructura inicial del repositorio, esquema JSON y flujos de validación y publicación.
- Base: exportación n.º 1 de ProIDEAC (sin la credencial que contenía; ver `fuentes/proideac/exportacion-1/LEEME.md`).
- Manifiesto con los 105 documentos oficiales enlazados desde las páginas de la Consejería.
- Documento de Matemáticas de ESO y su contraste con el corpus.
- Correcciones 0001 y 0002 (Matemáticas ESO).
- Documentos oficiales de Matemáticas, Valores Cívicos y Éticos (Primaria), Tecnología y Digitalización (ESO)
  y de diez materias de Bachillerato, y su contraste con el corpus.
- Correcciones 0003–0016: textos de saber y enunciados de competencia ausentes en la exportación,
  descriptor CE7 de Valores Cívicos (Primaria) y saberes perdidos o mal codificados en Matemáticas (Primaria),
  Filosofía y Bioestadística. Se crean 6 saberes y se retira `sb:BBIE02SBIII.1.2` (pasa a III.3.2).
- `contrastar` deduce las secciones de los documentos y propone correcciones (`--proponer`).
- Documentos oficiales de diez materias de ESO y de Educación Física de Primaria, y su contraste con el corpus.
- Correcciones 0017–0035: 196 explicaciones de bloque copiadas de otro curso, 22 textos de saber de otra
  materia (3.º ESO), título y descripción de los bloques de saberes de Lengua Castellana (ESO), un saber de
  Lengua Castellana de 3.º ESO y el enunciado de la competencia 2 de Segunda Lengua Extranjera.

- Documentos oficiales de Infantil y de los ámbitos de diversificación; correcciones 0036–0041 (explicaciones de bloque copiadas de otro curso en Infantil y ámbitos, y bloques de saberes del Ámbito Lingüístico y Social).
- Optativas de 1.º de Bachillerato creadas desde su documento oficial: Juegos y Deportes Tradicionales de Canarias (`BJUI`) y Música, Expresión y Espectáculos (`BMUW`) (correcciones 0042 y 0043, herramienta `materia_desde_odt`).
- Licencia de los datos (CC BY 4.0) y verificación de `config/descriptores.csv` contra los anexos 1.
- Correcciones 0044–0136: 771 textos de la versión publicada en el BOC, 175 de puntuación publicada, 104 de espacios, 36 explicaciones copiadas de otro curso, 22 títulos y descripciones de bloques de saberes y 4 textos ausentes. Texto de los cinco decretos en el BOC (`fuentes/boletines/`).
- Correcciones 0137–0210: textos cortados y de otro curso, descriptores y saberes numerados de forma distinta.
- Correcciones 0211–0233: las 127 diferencias que el BOC no permitía decidir se corrigen con el documento oficial, que es la referencia; se rehacen los bloques de saberes en los que faltaban o sobraban saberes. El contraste queda sin diferencias por explicar.
- Pruebas automáticas (`tests/`, pytest) del importador, el lector de ODT, el texto del BOC, el contraste y las correcciones, ejecutadas en la CI.
- `contrastar --estricto`: la CI falla si queda alguna diferencia sin explicar.
- Una corrección con `valor: null` quita el campo.
- Correcciones 0234–0254: 183 textos con la puntuación del documento oficial (el BOC no permitía decidirla).
- Correcciones 0255–0262: 24 diferencias entre el BOC y el ODT validadas una a una; prevalece el ODT (ver `docs/pendientes.md`). Se retiran 3 saberes que el ODT omite.
- `contrastar` comprueba con qué número imprime el BOC cada criterio e informa aparte de las erratas: 24 criterios 5.1 y 6.1 intercambiados en Segunda Lengua Extranjera (ESO), documentados en `docs/pendientes.md`.

- Nodo `MateriaCurso` (`asig:SMAT01`): la materia en un curso, del que cuelgan los bloques de ese curso; atajo `materia_curso` en sus nodos.
- Enunciados de competencia por curso (`enunciados_curso`) cuando el documento oficial los varía (correcciones 0263–0266).
- Nodos retirados como obsoletos (`accion: retirar`, `obsoleto`, `sustituido_por`).
- Correcciones 0267–0269: enunciados de competencia de Griego I y II, Antropología y Sociología y Cultura Científica (la competencia 2 repetía la 1).

- Exportación RDF (`herramientas/exportar_rdf.py`): `curriculo.ttl` en SKOS con doble tipado schema.org, URIs en GitHub Pages (base configurable en `config/corpus.yaml`), descriptores operativos como esquema propio; vocabulario `vocabulario/cur.ttl` y formas SHACL validadas en la CI. El release incluye `curriculo.ttl`, su sha256 y `cur.ttl`.

### Cambiado
- Documentación revisada para la 1.0: README con el estado, el contenido y el criterio de referencia (el documento oficial); `docs/contribuir.md` con cuándo corregir y cuándo anotar; `docs/pendientes.md` con las erratas que conviene comunicar a la Consejería.
- Los bloques competenciales y de saberes cuelgan de su `MateriaCurso`, no de la materia (los identificadores no cambian).
- `contrastar` ya no da por explicada una competencia con otro enunciado en otro curso: el modelo guarda el de cada curso.
- Todos los textos se normalizan a Unicode NFC al importar (587 textos de la exportación traían las tildes descompuestas); no cambia ningún texto a la vista.
- Licencias: datos con CC BY 4.0 (con la aclaración del art. 13 TRLPI sobre los textos normativos) y código con GPL-3.0; `curriculo.json` incluye la licencia en su cabecera.
- El importador trata como aviso un saber repetido de forma idéntica y reconstruye el código de un saber
  repetido cuyo texto indica otro apartado (`sb:BBIE02SBIII.3.1`).
- `config/incidencias_aceptadas.yaml` queda vacío: el corpus no tiene errores.
