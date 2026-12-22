
## Proponer cambios sin tocar la presentación

Llama a `proposal_open` con `uri: "hoard://cicero/deck/<id>"` y lo que se ha pedido. Desde ahí, `deck_update`, `slide_update`,
`slide_edit_text`, `slide_add`, `slides_add`, `slide_delete`, `slides_reorder`, `slides_move`, `slide_revert` y
`deck_rehearsal_notes` no escriben: quedan como cambios sueltos, y `deck_get` y `slide_get` enseñan la presentación con ellos
puestos. Las demás herramientas de escritura se guardan enteras y se harán si se conservan. Termina con `proposal_ready` y una
frase. `proposal_add` añade un cambio a mano, por ejemplo `{"path": "slides/<id>/notes", "quote": "un 12 %", "after": "un 9 %"}`.
La persona conserva o descarta cada uno en **Diapositivas**; `proposal_decide` es para cuando te diga ella cuáles.
# Cicero para Faustus

El puente MCP de Cicero permite crear, leer, editar, revisar y exportar presentaciones. Consulta el catálogo de herramientas de la instancia para conocer sus argumentos y los formatos disponibles.

Usa `deck_duplicate` para crear una variante editable de una presentación existente. Con `slide_ids` puedes indicar qué diapositivas incluir y en qué orden. La respuesta incluye el identificador de la copia. Las citas y los saltos entre diapositivas de la copia apuntan a sus propios elementos. Los datos enlazados parten de las instantáneas ya guardadas. Los ensayos medidos, votos y sesiones corresponden a la presentación en la que se hicieron.

`deck_rehearsal_notes` guarda en una operación las notas de varias diapositivas a partir de sus revisiones actuales. Usa `deck_rehearsal` para volver a calcular el plan con las notas guardadas.

`source_add_family` incorpora un documento legible a partir de su dirección, registra la procedencia y devuelve el identificador de la fuente dentro de la presentación.

Las direcciones `hoard://cicero/deck/<id>`, `hoard://cicero/source/<id>`, `hoard://cicero/slide/<id>` y `hoard://cicero/theme/<id>` abren el elemento correspondiente. Las fuentes admiten el localizador `chars:<desde>-<hasta>`. Para consultar contenido y metadatos usa `deck_get`, `source_get` y `slide_get`. El panel «Relacionado» usa el título guardado en Cicero y la esfera personal al consultar la memoria.

`deck_publish_memory` actualiza la ficha de una presentación en la memoria central. La respuesta distingue la publicación completada de la que queda en cola. La ficha recoge un resumen del encargo y los enlaces de procedencia.

`deck_archive_text` crea un documento de familia con el texto visible de las diapositivas y devuelve su dirección. Conserva en el archivo la dirección de la presentación y acepta `slide_ids` para enviar una selección en ese orden.

`deck_list` admite una consulta por palabras del título y un filtro por estado. También admite `pinned` para filtrar por fijado. Usa `deck_update` con `pinned` para fijar o desfijar una presentación. Sin filtros, la biblioteca devuelve primero las fijadas.

Con `source_search_family` puedes buscar pasajes de la memoria central. Entrega el resultado a `source_add_family_passage` para incorporar ese texto y su dirección exacta a una presentación.

`deck_from_family_passage` crea una presentación y su primera fuente en una sola operación a partir de un pasaje de la familia.

`slides_approve` aprueba una selección o la devuelve a borrador con `approved: false`. Si omites `slide_ids`, se aplica a todas las diapositivas de la presentación.

`deck_export_handout` exporta un PDF A4 con dos o cuatro diapositivas por página. El PDF se guarda en el historial de exportaciones de la presentación y la respuesta incluye la dirección de descarga.

`deck_export_booklet` exporta un cuadernillo plegable para imprimir a doble cara, doblar y grapar (`binding` left/right, `flip` short/long, `slide_ids` para una selección en el orden dado). La respuesta trae `booklet`: por cada hoja, qué página va a la izquierda y a la derecha del anverso y del reverso, y cuántas páginas en blanco se han añadido. Usa `deck_booklet_preview` con los mismos valores para consultar `booklet.sheets` sin guardar archivos. Cada cara usa posiciones desde 1 en `booklet.slide_ids` y `null` para el papel en blanco. La API ofrece `POST /api/decks/{deck_id}/export/booklet/preview`.

Con `dataset_connect` puedes pasar una dirección de gráfico o conjunto de Nightingale en `uri` cuando `kind` es `nightingale`. Usa `dataset_bind` con el vínculo resultante para mantener el visual actualizado con las instantáneas de origen; `mapping.kind` admite `chart`, `table` y `metrics` (cifras clave). Una actualización solo toca los visuales afectados y conserva las ediciones hechas a mano; `dataset_link_control` con `use_table` y `binding_id` recupera las cifras de la tabla.

Cuando una tabla cambia después de enseñar la presentación, `deck_data_renew` crea la versión siguiente con las cifras de hoy y deja congelada la anterior. `deck_data_status` devuelve la versión guardada y la dirección de las filas, las celdas que han cambiado, las ediciones que se conservan y los textos que aún citan una cifra anterior; `deck_data_texts_update` la corrige en esos textos.

`slide_revision_compare` devuelve una revisión guardada, la diapositiva actual y los campos que cambian. Incluye la previsualización de ambas y permite examinar las notas antes de restaurar.


`deck_family_links` consulta las relaciones de la presentación en la familia. `deck_family_link_add` relaciona un elemento por su dirección, con su fragmento si lo hay. `deck_family_candidates` busca en la memoria central candidatos por título o palabras del elemento. `deck_family_link_remove` quita una relación manual.


`deck_quick_preview` devuelve una ficha de la diapositiva con enlaces a su vista previa y a su editor. Acepta una diapositiva concreta y, si falta, elige la primera disponible. Incluye los identificadores de las diapositivas contiguas y el total de la presentación.


`slides_copy_to_deck` añade una selección ordenada de diapositivas como borradores a una presentación existente. Conserva el contenido editable, notas, fuentes citadas y recursos. Devuelve los identificadores nuevos para abrir el editor de destino.


`deck_archive_script` envía las notas guardadas y los tiempos estimados de Ensayo al archivo documental. Devuelve la dirección del documento, que incluye la dirección de la presentación de origen.


`slide_search` busca términos en el título, el texto visible y las notas guardadas de las diapositivas. Acepta `deck_id` para limitar la búsqueda a una presentación. Devuelve coincidencias con su fragmento, posición y enlaces directos a la vista previa y al editor.


`deck_export` acepta `slide_ids` para exportar una selección en ese orden y devolver el enlace de descarga. Si se omite, exporta la presentación completa.


`deck_from_family_address` lee un documento del archivo o recupera el texto que sirve la memoria para la dirección indicada. Crea una presentación con ese texto como primera fuente y conserva la dirección de origen.


`deck_from_markdown` convierte un borrador Markdown en diapositivas editables y devuelve la presentación y los identificadores para abrirlas. Usa `#` para los títulos, `##` para los subtítulos y `<!-- Notas: … -->` para las notas del orador. Un documento con un solo título y varios apartados `##` (un acta, un informe) se reparte solo: portada, unas pocas ideas por diapositiva, tablas como tablas y el párrafo entero en las notas; no hace falta rehacerlo antes con `#`.


`slides_move` mueve una selección ordenada dentro de su presentación. Indica `before_id` para colocarla antes de otra diapositiva o deja ese campo vacío para añadirla al final. Las diapositivas conservan sus identificadores y enlaces.


`deck_from_family_passages` crea una sola presentación con varios pasajes de la memoria central. Acepta un título opcional y conserva la dirección exacta de cada fuente, en el orden de selección. Con `as_slides=true` crea diapositivas editables que citan el pasaje correspondiente.


`deck_from_sections` recibe secciones en el sobre de la familia y crea una presentación editable con referencias a las citas y figuras exactas. Una figura de Atlas en JSON con categorías y series se incorpora como gráfico nativo con su revisión citada. `append_family_sections` inserta las secciones en una presentación existente tras la diapositiva indicada y devuelve los enlaces a las nuevas. `family_delivery_get` recupera el recibo confirmado por su clave de petición. `family_deliveries` lista las entregas recibidas y devuelve enlaces a sus diapositivas, con filtro opcional por presentación y búsqueda por título, sección, dirección de origen o identificador.


`deck_family_ref` devuelve la revisión de la presentación y `apply_style_revision` crea una variante con la paleta y las tipografías recibidas. Requiere la revisión base indicada en el contrato de familia.


`family_archive_dossiers` busca expedientes por título y devuelve su identificador. `family_archive_dossier_ref` obtiene la revisión vigente del expediente seleccionado para rellenar el destino del envío.

`deck_prepare_archive_dossier` crea un expediente desde Cicero y devuelve la referencia emitida por el archivo documental. El formulario la incorpora al envío de la presentación o diapositiva.

`deck_family_send` envía una revisión completa o una selección ordenada con `slide_ids` al expediente documental, a una campaña o a una producción mediante Atlas. `deck_family_sends` conserva la dirección, el localizador y la revisión que devuelve el destino. El historial de la presentación y `slide_family_sends` devuelven un enlace a la revisión enviada cuando sigue guardada en Cicero. La vista enlaza de vuelta al recibo que la abrió. `deck_pending_family_sends` reúne los envíos en curso y los fallos recuperables de la presentación y devuelve el enlace directo a su recibo cuando la diapositiva sigue disponible. `deck_list` incluye `pending_deliveries` por presentación. La biblioteca enlaza al panel de Revisión desde ese recuento. `deck_family_send_retry` reanuda el mismo envío. El editor ofrece esa acción desde el recibo pendiente o recuperable de la diapositiva. `deck_family_send_repeat` envía la revisión actual o una nueva selección usando los datos de un destino confirmado. El campo `items[].settings` de `deck_family_sends` contiene los datos reutilizables de un envío confirmado. El formulario puede cargarlos y permite ajustarlos antes de enviar.


`replace_family_figure` renueva la figura de una diapositiva con la revisión de Atlas indicada en el sobre. Acepta una ficha de archivo completa o su `uri` con `revision` opcional. Los gráficos editables aceptan un archivo JSON con sus categorías y series. `insert_family_figure` incorpora directamente una figura sin sustituir el contenido existente. `slide_family_figures` devuelve la procedencia guardada de cada visual.


`slide_evidence` muestra qué valores aparecen en el texto guardado de las fuentes citadas y devuelve la referencia exacta de cada visual que la tenga registrada.

`deck_evidence` señala en `title_conflict` si la tendencia del título contradice los extremos de una serie enlazada. `slide_evidence.title_trend` compara la tabla actual con la anterior al último cambio del gráfico. Para abrir una fila de la instantánea, usa `dataset_get` con su `source_id`, `offset=row-1` y `limit=1`. Aplica una propuesta aceptada con `slide_update`, su `title` y `expected_revision` igual a la revisión consultada.
La comprobación reconoce afirmaciones directas en español e inglés que nombran una sola serie en gráficos de líneas, áreas o barras con años, trimestres, meses o fechas ISO en orden ascendente. Compara la dirección entre el primer y el último valor. Un resultado nulo indica que falta una comparación inequívoca.


`deck_style_variant` aplica la paleta y las tipografías de un sistema de diseño de la familia a una variante editable. La herramienta devuelve el recibo con la referencia base y el enlace directo a la copia. Repetir la misma combinación de revisiones devuelve la variante registrada.


`family_atlas_revisions` consulta la historia de una dirección de archivo de Atlas. Devuelve la revisión vigente y la lista de revisiones registradas. El editor permite seleccionar una y comprueba su disponibilidad al renovar la figura.


Al comparar o restaurar una revisión de una diapositiva, la procedencia acompaña al visual de esa revisión. El editor vuelve a mostrar la URI, el localizador y la revisión registrados para los datos restaurados.


`slide_family_chart_compare` compara las celdas por posición con el gráfico guardado. Devuelve los valores guardado y propuesto, el total y la referencia exacta del archivo de Atlas. Admite `change_offset`, `series_index`, `row_number` y la revisión guardada de la diapositiva en `slide_revision` para recorrer la misma comparación. También indica los cambios en los nombres de las series y en la unidad.

`slide_family_chart_export` devuelve en CSV todas las celdas que cambian según el filtro, con las revisiones exactas del archivo y la diapositiva.

`slide_family_chart_review` añade diapositivas con tablas editables a partir de las diferencias filtradas. Cita la revisión de Atlas, deja la revisión original en las notas y devuelve el enlace directo a la primera tabla. `slide_family_chart_review_origin` devuelve el bloque de origen, ambas revisiones, los filtros y el enlace que abre el comparador.

`slide_family_chart_archive` envía las diferencias filtradas como una cita del expediente elegido. Conserva la dirección, la revisión y el localizador de Atlas, así como la referencia a la diapositiva guardada. Devuelve el recibo del expediente y lo registra en el historial de la diapositiva y de la presentación, con las referencias exactas de Atlas y de la diapositiva.

`family_atlas_chart_preview` consulta hasta cinco filas de un gráfico editable de Atlas. Devuelve las categorías, las series y la revisión exacta de origen. El editor usa esa revisión al aplicar la sustitución.

`family_atlas_files` busca archivos registrados a partir de la dirección de un proyecto de Atlas. Devuelve sus títulos y direcciones. El editor usa ese catálogo para elegir el archivo antes de consultar sus revisiones.


`slide_cite_family_passage` incorpora en un solo paso el pasaje devuelto por la búsqueda de familia y lo cita en la diapositiva, conservando el localizador de origen.


`slide_evidence` también devuelve `section_origin` para una diapositiva recibida de la familia. Incluye la dirección con el localizador, la revisión de origen y el identificador de entrega.


`deck_figure_revisions` compara las referencias originales de las figuras guardadas con las revisiones vigentes de sus archivos en Atlas. Revisión abre el visual y prepara la revisión encontrada para que pueda aplicarse desde el editor.

`deck_evidence` resume la procedencia por diapositiva. Devuelve las cifras sin coincidencia en sus fuentes citadas y los visuales cuyo archivo de origen no está registrado. La vista Revisión abre el panel correspondiente.


`slide_family_sends` lista desde la diapositiva los envíos en los que participó. Devuelve el recibo de destino y la revisión enviada cuando quedó registrada.


`family_atlas_catalogue` busca archivos de los proyectos que Atlas ofrece al editor. El resultado identifica el proyecto y la dirección del archivo. Al insertar o renovar una figura por esa dirección, la revisión del archivo se resuelve en Atlas y el proyecto de la entrega es opcional.


`deck_style_preview` muestra la primera diapositiva guardada con la misma paleta y tipografías que se usarán al crear la variante de diseño. Devuelve la vista actual y el HTML de la propuesta sin crear una copia.


`slide_family_send` envía la revisión guardada de una sola diapositiva con los mismos destinos que los envíos de presentación. El recibo aparece en el historial de la diapositiva.


`reuse_family_section` toma una sección del recibo original y la añade a la presentación indicada con sus citas, figuras, proyecto y ámbito. Repetir la acción para el mismo recibo, sección y destino devuelve la misma entrega.

`append_family_passages` añade a una presentación existente los pasajes seleccionados como diapositivas editables con sus citas. Devuelve los identificadores de las diapositivas en el orden seleccionado. Repetir una petición con el mismo `batch_key` recupera el resultado. Al volver del resultado en la misma pestaña, el buscador recupera la consulta, las fuentes seleccionadas y el destino.

## Versiones de una charla

La misma charla para otro tiempo u otro público es una versión: `deck_version_create` con `minutes` (elige las diapositivas que más pesan y
caben) o con `slide_ids`, y `audience`. Antes, `deck_versions` con `minutes` enseña en `plan` cuáles serían y por qué. La versión se edita como
cualquier presentación y sigue a la original: `deck_versions` dice qué ha cambiado allí (`behind`), qué espera decisión (`waiting`) y qué se ha
adaptado aquí (`own`). `deck_version_update` no escribe nada: abre una propuesta con los cambios, y `direction: "to_original"` propone a la
original lo mejorado en la versión. No copies los cambios a mano ni dupliques la presentación para esto.

## El día de la charla

`deck_talk` lee lo que ve el presentador: notas, segundos por diapositiva y versión corta. `deck_live_start` abre la sesión y
`deck_live_control` la lleva: `next`, `goto`, `blackout`, `route` con `route: "short"` para seguir la versión corta, `ink` para marcar.
`deck_phone_remote` abre el mando del móvil. `deck_short_version` prepara la versión de la mitad de tiempo: `hold` y `drop` son lo que diga
la persona, y `fit` contesta qué cabe en los segundos que quedan. Antes de salir, `deck_preflight` pasa el paquete sin red; arregla lo que
venga como `stop` y luego `deck_package` hace el archivo, que lleva las notas dentro.

## Enseñar cosas de otras apps

`slide_embed` pone en una diapositiva una cosa de cualquier app a partir de su dirección `hoard://`. `part` elige el trozo (`rows=1-12;cols=Mes,Ventas`,
`show=bars`, `page=3`, `quote=<palabras exactas>`, `view=35,25`) y `mode`, si sigue al original (`live`) o se queda como está (`fixed`). El bloque es uno normal
de Cicero, con su origen en `embed`. `embed_check` con `host: "hoard://cicero/deck/<id>"` dice qué originales han cambiado; los que siguen al original dejan una propuesta
que la persona conserva o descarta. Para un dato que ya está en otra app, incrústalo en vez de copiarlo a mano.
