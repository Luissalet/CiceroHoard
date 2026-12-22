<img src="app-icon.png" width="96" alt="">

# Cicero's Hoard

Espacio de trabajo local que convierte un encargo y unos documentos fuente en una presentación editable, para una persona y un asistente que trabajan juntos. [English](README.md)

## Qué es

Le das a Cicero un objetivo, un público y el material. Propone un esquema, escribe diapositivas con notas del orador, te deja revisar y aprobar cada una, aplica un tema y exporta el resultado. La interfaz incluida usa la API REST y las herramientas MCP ofrecen a los agentes las operaciones sobre presentaciones.

Para generar el esquema y las diapositivas, Cicero lee los documentos fuente en local y envía extractos numerados, el encargo y el contexto pertinente al modelo que resuelva Hoard Link. Si el modelo no está disponible, la generación del esquema y de diapositivas en lote usa reglas para crear un borrador a partir del material (`generator: fallback`). Regenerar una sola diapositiva con comentarios requiere un modelo.

## Qué hace

### Presentaciones, fuentes y diapositivas
- **Escribir en la propia diapositiva.** Pulsa un título, una viñeta, una celda, una cifra o el nombre de un nodo y escribe ahí mismo. Intro abre otra viñeta, Retroceso la une con la anterior y Tabulador pasa al texto siguiente. Un bloque elegido se agranda, se achica, se sube, se baja o se quita desde la barra que sale debajo; «Colocar a mano» deja mover y estirar cada bloque sobre la diapositiva. Ctrl Z deshace, Ctrl S guarda, y al cambiar de diapositiva se guarda solo. Las notas van debajo, con lo que se tarda en decirlas, y las diapositivas se ordenan arrastrándolas en la tira.
- **Versiones que siguen a la original.** La misma charla en ocho minutos, o para otro público: dices el tiempo y Cicero elige las diapositivas que más pesan y caben, con lo que dura cada una y por qué se queda; cambias la elección y la creas. Una versión es una presentación aparte. Cuando la original cambia, la versión lo dice y enseña cada cambio en su sitio, para conservarlo o descartarlo; lo que adaptaste se queda, y una frase cambiada en las dos se junta cuando se puede. Lo que mejora en una versión se lleva a la original de la misma manera.
- **Biblioteca con las diapositivas a la vista.** Cada presentación enseña su portada, en tablero o en lista ordenable, con su ficha al lado. Aspecto claro u oscuro.
- **Decidir cambio a cambio lo que propone un agente.** Un agente trabaja sobre la presentación sin tocarla: lo que cambia queda aparte. En **Diapositivas** ves cada cambio en la diapositiva y junto a su campo, con lo de antes, lo nuevo y el motivo, y lo conservas o lo descartas. Con el teclado, J y K pasan de uno a otro, A conserva, X descarta y Z deshace. Si has editado ese campo mientras tanto, el cambio caduca y tu texto se queda.
- **Comparar revisiones.** Desde el historial puedes ver una diapositiva guardada junto a la actual y leer las notas de las dos antes de restaurar una versión.
- **Biblioteca.** Busca por título, filtra por estado y retoma la última diapositiva que abriste en este navegador. Fija las presentaciones para verlas primero o mostrar solo las fijadas.
- **Memoria central.** Publica o actualiza desde la biblioteca una ficha con la dirección de la presentación, título, resumen del encargo, idioma y enlaces a las fuentes aportadas por la familia.
- **Cifras y procedencia.** Elige las citas de la diapositiva y consulta cuáles contienen cada cifra. Abre la fuente, la revisión del visual o el origen de una sección recibida. Busca pasajes de la memoria central y cítalos directamente. Revisión señala las cifras sin coincidencia y los visuales sin archivo de origen.
- **Por dónde ibas.** Una presentación que llevas días sin abrir vuelve a su pestaña y a su diapositiva, y un aviso dice qué escribiste lo último, qué diapositivas siguen vacías o sin aprobar y qué tenías abierto al lado (con el Hub de la familia en marcha).
- **Tendencia del título.** En Revisión, abre la procedencia si el título contradice la evolución de una serie enlazada. Compara los extremos del periodo en la tabla actual y la anterior, despliega las filas y lleva la corrección al borrador. Guarda el título cuando hayas revisado la propuesta.
- **Añadir o renovar una figura de la familia.** Incorpora una imagen o un gráfico editable de Atlas a una diapositiva. Sustituye una imagen o los datos de un gráfico editable con una revisión del archivo de Atlas y conserva las notas y la posición del visual. Busca por nombre en el catálogo, consulta los archivos de un proyecto o indica la dirección de Atlas y, si quieres, una revisión concreta para usar directamente el material registrado. El editor permite consultar las revisiones registradas en Atlas y elegir una para la figura. Antes de renovar un gráfico puedes ver hasta cinco filas de sus datos y recorrer por páginas las celdas que cambian respecto al gráfico guardado, filtrarlas por serie o fila y copiar la selección como tabla. Descarga todas las diferencias del filtro activo en un CSV con sus revisiones de origen convierte el resultado en diapositivas de revisión editables que abren la comparación original con sus filtros o envíalo directamente a un expediente como cita. Las comparaciones enviadas se pueden volver a abrir desde el historial de la diapositiva o el de la presentación. La sustitución usa la revisión mostrada en la vista previa. Revisión detecta qué figuras usan otra revisión de su archivo de Atlas y abre el bloque exacto con la revisión vigente preparada. Al comparar o restaurar una diapositiva, la procedencia corresponde a la revisión que se muestra.
- **Recibir secciones de la familia.** Incorpora una entrega estructurada como diapositivas editables, con sus citas exactas y las figuras registradas. Las figuras JSON con categorías y series llegan como gráficos editables y citan la revisión original. La biblioteca y la ficha de cada presentación permiten buscar las entregas por presentación, sección o dirección de origen y abrir sus diapositivas editables. Desde el editor se pueden insertar las secciones recibidas justo después de la diapositiva abierta.
- **Importar Markdown.** Pega un borrador desde la biblioteca para convertir títulos, subtítulos, listas, párrafos y notas del orador en diapositivas editables. Un documento con apartados (un acta, un informe, un artículo) sale con su portada y las diapositivas que pida cada apartado: pocos puntos en cada una, las tablas como tablas y el texto entero en las notas.
- **Reutilizar diapositivas.** Selecciona y ordena diapositivas en Revisión para copiarlas como borradores editables al final de otra presentación. Las copias conservan sus notas, fuentes citadas y recursos. Puedes mover el grupo dentro de la presentación y conservar los identificadores y enlaces de las diapositivas.
- **Buscar en diapositivas.** Busca títulos, texto visible y notas del orador guardados desde la biblioteca. Puedes previsualizar cada resultado desde la biblioteca o abrir esa diapositiva en el editor. Limita la búsqueda a una presentación. Al volver a la biblioteca se recupera la última consulta de la misma pestaña.
- **Vista previa rápida.** Desde la tarjeta de la biblioteca puedes ver la última diapositiva que visitaste o, si no hay ninguna, la primera. El enlace de la vista abre esa diapositiva en el editor. Usa los botones de diapositiva anterior y siguiente para recorrer la presentación desde la tarjeta.
- **Relaciones directas.** Abre «Familia» en la tarjeta de la biblioteca para buscar y relacionar un elemento de la memoria central o indicar su dirección, incluida la página o el pasaje. Desde la tarjeta puedes abrir el elemento o quitar la relación manual. Aquí también aparecen los vínculos a fuentes y archivos existentes.
- **Fuentes de la familia.** Añade un documento desde una dirección de familia en la tarjeta de la biblioteca. Cicero guarda la dirección junto a la fuente para abrir el original desde el encargo. Desde la biblioteca puedes buscar en la memoria central y añadir el pasaje que elijas con su enlace al fragmento original. También puedes crear una presentación con ese pasaje como primera fuente. Si tienes la dirección del elemento, pégala para crear una presentación con su documento como primera fuente. Selecciona varios pasajes para crear diapositivas editables en ese orden o empezar una presentación con sus fuentes. Cada pasaje conserva el enlace de origen. También puedes añadir la selección como diapositivas a la presentación de destino. Desde el recibo de una entrega puedes reutilizar una sección recibida en otra presentación con sus citas y figuras originales. Al volver del resultado en la misma pestaña, recuperas la búsqueda y la selección.
- **Duplicar una presentación.** Crea desde la biblioteca una variante editable con sus diapositivas, notas, fuentes, recursos y tema. Los datos enlazados de la copia parten de las instantáneas guardadas. En Revisión puedes elegir y ordenar las diapositivas para crear una versión editable para otro público. También puedes aprobar una selección o devolverla a borrador en una sola operación.
- Presentaciones con título, encargo, público, tono, idioma (español o inglés), un objetivo de 3 a 40 diapositivas y un tema. El estado se deriva del esquema y las diapositivas: borrador, esquema, revisión o listo (todas aprobadas). La interfaz también se puede cambiar entre castellano e inglés.
- Fuentes: texto pegado o archivos `.txt`, `.text`, `.md`, `.markdown`, `.pdf`, `.docx` y `.pptx` subidos. El servicio de documentos de la familia puede leer PDF escaneados cuando está disponible. Las fuentes se numeran y las diapositivas pueden citarlas.
- Esquema generado a partir del encargo y de extractos de las fuentes, o escrito a mano.
- Quince diseños (con evidencia, comparación y composición libre) construidos con bloques como texto, imagen, gráfico, diagrama, métrica, tabla y línea de tiempo. Las diapositivas tienen un campo editable de notas del orador.
- Revisión por diapositiva: aprobar, devolver a borrador, regenerar con comentarios o editar a mano. Los cambios de contenido crean revisiones y revertir restaura una revisión antigua como una nueva. La generación en lote actualiza los borradores vinculados al esquema y conserva las diapositivas aprobadas y las añadidas a mano.
- Duplicar una diapositiva, editar un título, nota o viñeta sin reconstruir el resto, añadir borradores en lotes idempotentes y cambiar una figura existente.
- Importar un `.pptx` a una presentación editable (texto, tablas, gráficos con datos, imágenes, notas) con un diseño y tema de Cicero.
- Títulos que afirman la conclusión: se señalan los títulos de etiqueta y Cicero puede proponer una conclusión a partir del contenido de la diapositiva. Los títulos se pueden aplicar o restaurar por diapositiva o para toda la presentación. La restauración conserva por defecto las ediciones manuales posteriores del título.

### Comprobaciones y confianza
- Comprobación de fuentes: se pide al modelo que use la evidencia aportada. Durante la generación se descartan los gráficos con valores sin respaldo. `deck_check` señala cifras sin correspondencia en el texto y los datos de gráficos, normalizando notaciones como `1.234` y `1,5`. Si una diapositiva cita fuentes, se comprueba contra esas fuentes. Si no las cita y la presentación tiene fuentes, se coteja con todas ellas y con los campos de la propia presentación.
- Ajuste automático del texto en los diseños incluidos, con una geometría común para la vista previa, HTML y PPTX. La comprobación de la presentación avisa si el texto sigue desbordándose con el tamaño mínimo.
- Revisión visual: renderiza las diapositivas en un navegador local y mide objetos fuera de la diapositiva, texto desbordado, solapes, contraste, imágenes que no cargan y títulos ausentes. Puede aplicar el tamaño mínimo de letra a los bloques de texto y viñetas que admitan el ajuste.
- Revisión de diseño con Vitruvius's Hoard: puntúa el aspecto generado de 0 a 100 y sitúa los hallazgos de diapositiva en la que corresponda. El laboratorio visual renderiza y compara composiciones antes de aplicar una, con un flujo de diseño que puede usar mediciones, un modelo de visión o comentarios sobre una imagen renderizada.
- Comprobación de fuentes por diapositiva y un banco de pruebas que compara flujos completos de PPTX con un rasterizador común y una rúbrica fija.

### Temas y plantillas

- **Variantes de estilo de la familia.** Recibe una paleta y tipografías para una revisión exacta y abre una copia editable con el estilo aplicado.
- Siete temas incluidos con contraste de al menos 4,5:1 en los colores de texto y acento comprobados contra el fondo y las tarjetas. Puedes crear temas a partir de un sistema de diseño o de un preajuste de Vitruvius (claro u oscuro) y borrar temas guardados. El selector de preajustes solicita tres sugerencias para el encargo por defecto.
- Tus plantillas PPTX: se conservan patrones, diseños, fondos, logotipos y fuentes, con vínculos entre diseños y diapositivas de origen para plantillas poco habituales.
- Numeración y barra de progreso (arriba o abajo), con un apéndice excluido del total.

### Visuales, movimiento y medios
- Visuales tipados: 14 tipos de gráfico, diagramas, métricas y tablas con esquemas versionados; sustituir un bloque conservando los demás; comparar tres composiciones.
- Pasos por clic, animaciones y transiciones nativas de PPTX, rutas interactivas entre diapositivas, bloques de audio y vídeo e importación sin conexión de modelos de escena 3D.
- Integración local con VectorCraft y DesignCraft para figuras vectoriales editables y hojas A4, y figuras de código editable desde Vitruvius.
- Imágenes: sube las tuyas o pide una por diapositiva a Prospero's Hoard.

### Datos y presentación en directo
- **Datos vinculados de la familia.** En el editor de diapositivas puedes vincular un gráfico o conjunto de Nightingale por su dirección, usar sus columnas en un visual y volver al original desde el vínculo.
- **Datos y versiones.** Los gráficos, las tablas y las cifras clave siguen a la tabla de la que salen. Al actualizar solo cambian los visuales afectados y se conserva lo editado a mano: títulos, colores, filas renombradas u ocultas y valores escritos, con el valor de la tabla al lado. Desde Revisión se puede crear una versión nueva con las cifras de hoy mientras la que ya se enseñó queda congelada, ver cada celda que ha cambiado y encontrar los títulos, textos y notas que aún citan la cifra anterior. Cada cifra de una diapositiva abre la versión exacta de sus filas.
- **Guion del orador.** Edita las notas de varias diapositivas en Ensayo con el tiempo estimado de lectura. Al guardar se actualiza el plan de tiempos. Envía el guion con sus tiempos al archivo documental de la familia y abre la ficha desde Ensayo.
- Importa CSV, TSV y XLSX como conjuntos inmutables, fíltralos, agrúpalos y ordénalos de forma reproducible, asócialos a gráficos y tablas y enlázalos a fuentes locales o URL, hojas de cálculo, consultas SQL o un gráfico o tabla de Nightingale que se refrescan como instantáneas; una fuente de Nightingale guarda en el origen de la instantánea su conjunto de datos, versión, consulta y huella.
- **Presentar.** La diapositiva a pantalla completa en un monitor y, en el otro, las notas en letra grande, lo que viene, el tiempo de cada diapositiva y cuánto sobra o falta al final. Puntero, lápiz, rotulador y lupa sobre la diapositiva, pantalla en negro, vídeo y figuras 3D que giran igual en las dos pantallas, e ir a cualquier diapositiva por número o por palabra sin que el público lo vea. Si Cicero se cierra a mitad de charla, la presentación sigue desde esa ventana. Una corrección de última hora entra sin perder el sitio ni el reloj. Las encuestas y las URL separadas para presentador y público siguen disponibles.
- **El móvil como mando.** Un código QR abre en el móvil, por la red local, las notas, el reloj, lo que viene y la diapositiva para señalar con el dedo.
- **Versión corta.** Cicero ordena las diapositivas por lo que perdería la charla sin ellas y prepara la versión de la mitad de tiempo: quita diapositivas, no achica la letra. Se activa en mitad de la charla, también con lo que cabe en el tiempo que queda.
- **Colaboración.** El editor permite editar diapositivas a la vez y ver quién está presente.
- Planificación de ensayos con tiempo a partir de las notas del orador y ensayos medidos desde la consola del presentador, comparados con el plan.
- Defectos de diapositiva devueltos por un ensayo de objeciones: cada diapositiva con la objeción que no aguantó, la respuesta esperada y la evidencia. Los abiertos aparecen en la comprobación de la presentación y se cierran cuando el siguiente veredicto del ensayo ya no los trae; los que el ensayo no pudo juzgar siguen abiertos.

### Exportaciones

- **Exportar una selección.** Elige y ordena las diapositivas en Revisión para exportarlas a PPTX, PDF, HTML o Markdown y descargar el archivo desde allí.
- **PDF para imprimir.** Distribuye dos o cuatro diapositivas por página A4 en un PDF con texto seleccionable.
- **Cuadernillo plegable.** Impone la presentación, o una selección reordenada, como cuadernillo grapado: dos páginas por cara en hojas A4 apaisadas, páginas en blanco hasta un múltiplo de cuatro, encuadernación a la izquierda o a la derecha y volteo por el borde corto o largo. Muestra el anverso y el reverso de cada hoja y conserva el texto seleccionable. Escribe las diapositivas en orden de lectura, por ejemplo `5, 1, 3`, o deja el campo vacío para incluirlas todas. Antes de guardar el PDF puedes recorrer los pliegos y comprobar los títulos y los huecos por ambas caras.
- **Crear una variante con un sistema de diseño.** Elige un sistema y un modo desde la ficha de biblioteca. Compara la primera diapositiva antes de crear la variante y ábrela desde su recibo.
- **Enviar una revisión.** Desde la ficha de biblioteca, envía un PDF a un expediente, una imagen a un borrador de campaña o los planos en orden a un montaje. Puedes abrir el resultado confirmado desde la lista de envíos. Desde Revisión puedes enviar solo las diapositivas seleccionadas o reanudar un envío pendiente y abrir su recibo original. Si hay envíos pendientes, la ficha de biblioteca muestra cuántos son y abre directamente ese panel. Reutiliza un envío anterior para la revisión actual o carga su destino y sus ajustes en el formulario para modificarlos antes de enviar. Desde el editor se puede enviar la diapositiva guardada, reanudar un envío pendiente desde su recibo y abrir el resultado. El recibo de la diapositiva y el historial de la presentación abren también una vista de la revisión guardada que se envió. Desde esa vista puedes volver al recibo exacto en el editor. Puedes buscar un expediente por título o crearlo desde el formulario y usar su referencia confirmada en el envío. El expediente recibe las citas y el montaje conserva el orden elegido.
- **Archivo de la familia.** Guarda el texto visible de las diapositivas directamente como documento de la familia y abre la ficha resultante. El texto incluye un enlace a la presentación. Desde Revisión puedes archivar el texto visible de las diapositivas seleccionadas en el orden elegido.
- PPTX con cuadros de texto reales, notas del orador y gráficos nativos editables (16:9 o el tamaño de la plantilla).
- PDF, una página por diapositiva, renderizado por un navegador Chromium local para los diseños incluidos o por un motor local de diapositivas de oficina para las plantillas adjuntas.
- Un único HTML autónomo con navegación con las teclas de flecha (sin notas del orador).
- **Paquete para llevar.** Un archivo que se abre en el navegador de cualquier ordenador, sin red ni instalación, con la vista de presentador, las notas y la versión corta dentro. Con mucho vídeo, o con copia en PDF y PPTX, sale en un zip. Lleva las notas.
- **Comprobar antes de salir.** Pasa todas las diapositivas del paquete con la red cortada y dice qué se notaría en la sala: vídeos que no se reproducen, imágenes que faltan, texto que no cabe, letra pequeña, tipografías ausentes, enlaces, cifras sin fuente y tiempo de más.
- Markdown, con las diapositivas separadas por `---`.

## Uso responsable

- **Cifras.** Una presentación generada es un borrador. La comprobación señala las cifras que no encuentra. Lee las notas y comprueba el significado, las unidades y las fuentes de las cifras antes de presentar.
- **Documentos fuente.** Cicero extrae el texto de los documentos en este ordenador y usa extractos numerados en las peticiones para generar el esquema y las diapositivas. La revisión visual opcional con un modelo de visión envía la diapositiva renderizada al modelo configurado.
- **Archivos locales.** Añadir una fuente por ruta admite `.txt`, `.md`, `.markdown`, `.pdf`, `.docx` y `.pptx`. Define `CICERO_FILE_ROOTS` para limitar las carpetas admitidas.
- **Citas.** Un bloque de cita debe reproducir una cita que aparezca en una fuente. La comprobación no verifica citas.
- **Borrados.** La interfaz pide confirmación para borrar una presentación, una diapositiva o una fuente. Las herramientas MCP correspondientes exigen `confirm: true`.

## Cómo ejecutarlo

Requiere Python 3.11+. Instala Node.js 22.13 o posterior para usar los motores incluidos de gráficos, diagramas y colaboración o recompilar el cliente.

Windows:

```powershell
git clone https://github.com/Luissalet/CiceroHoard.git
cd CiceroHoard
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python -m playwright install chromium   # navegador para exportar a PDF y revisar
venv\Scripts\python -m cicero_hoard                  # http://127.0.0.1:5194
```

Linux y macOS:

```sh
git clone https://github.com/Luissalet/CiceroHoard.git
cd CiceroHoard
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python -m playwright install chromium   # navegador para exportar a PDF y revisar
venv/bin/python -m cicero_hoard                  # http://127.0.0.1:5194
```

El cliente compilado y los motores visuales están en `cicero_hoard/static`. Instala las dependencias del cliente con `npm install` para ejecutar `python scripts/dev.py` (API y Vite) o recompilar con `npm run build`. Usa `python scripts/launch.py` para abrir la app en el navegador o arrancarla si hace falta. El comando del módulo admite `--port`, `--data-dir`, `--host` (`127.0.0.1` por defecto) y `--browser`.

| Variable | Por defecto | Significado |
| --- | --- | --- |
| `CICERO_PORT` | `5194` | Puerto preferido. Con `PORT_STRICT=1`, el arranque falla si otro programa ocupa el puerto. Los scripts de lanzamiento y desarrollo también aceptan `PORT` como alternativa. |
| `CICERO_DATA_DIR` | `data/` junto al paquete | Base de datos, recursos, exportaciones, plantillas, registros y configuración de conexiones locales |
| `CICERO_ALLOWED_HOSTS` | solo local | Nombres de host extra que acepta el servidor |
| `CICERO_FILE_ROOTS` | vacío | Carpetas admitidas al importar fuentes, imágenes y PPTX por ruta local. Separa las rutas con `;` en Windows o `:` en los demás sistemas. |
| `CICERO_IMAGE_STUDIO_URL` | descubierta | Dirección del estudio de imágenes |
| `CICERO_IMAGE_TIMEOUT` | `600` | Segundos de espera por cada render de imagen |
| `CICERO_PARALLEL_SLIDES` | `3` | Diapositivas escritas a la vez tras la primera (1-8) |
| `CICERO_SLIDE_EFFORT` | `low` | Esfuerzo de razonamiento solicitado para redactar y reescribir diapositivas (`off`, `low`, `medium`, `high`, `max`) |
| `CICERO_VECTORCRAFT_CLI`, `CICERO_DESIGNCRAFT_CLI` | sin definir | Rutas de los ejecutables opcionales de vectores y hojas |
| `CICERO_FAUSTUS_URL` / `HOARD_FAUSTUS_URL` | configuración de Hoard Link | Dirección de Faustus configurada para el panel compartido. El ajuste de Cicero tiene prioridad. |
| `CICERO_VITRUVIUS_URL` | `http://127.0.0.1:5191` | Dirección base para los enlaces a los resultados de la auditoría de diseño |

Hoard Link resuelve el modelo a partir de `backend.json` en la carpeta de datos configurada, de variables como `HOARD_LLM_URL` y `HOARD_LLM_MODEL` o mediante detección. El nombre del modelo elegido en Ajustes tiene prioridad.

La exportación a PDF con los diseños incluidos y la revisión en navegador usan Playwright con Chromium o un Edge o Chrome del sistema. La vista previa y la exportación a HTML o PDF de una plantilla usan un motor local de diapositivas de oficina en Windows. La app devuelve `pdf_unavailable` si falta el motor necesario. La tipografía depende de las fuentes instaladas en el equipo que abre la presentación y el ajuste estima el ancho de los caracteres. Los PDF escaneados necesitan texto legible obtenido por OCR. Consulta [medios en directo](docs/LIVE_MEDIA.md) para ver las dependencias de audio y vídeo.

## Conexión con Faustus y el Hoard Hub

- Declara relevos de producción desde un informe, gráfico de datos o tabla de datos a una presentación editable, de la presentación a notas de ensayo o PPTX/PDF y de los defectos de ensayo a la presentación corregida.

- `faustus-plugin.json` describe el plugin. `mcp_server.py` es el puente stdio común de Hoard Link. Obtiene `GET /api/agent/tools` y reenvía las llamadas mediante `POST /api/agent/call`. Puede arrancar la app bajo demanda (`CICERO_BRIDGE_AUTOSTART=0` lo desactiva). Define `CICERO_URL` para una instancia local concreta o usa la dirección de bucle local en `CICERO_PORT` (`5194` por defecto). El puente usa por defecto el token de la carpeta de datos configurada y admite `CICERO_TOKEN_FILE` o `CICERO_TOKEN`.
- Las escrituras de agentes exigen un `reason` de 3 a 300 caracteres y se registran en `agent_journal.jsonl` en la carpeta de datos configurada. Usa `GET /api/agent/journal` y `POST /api/agent/undo` para consultar una sesión y previsualizar o deshacer las escrituras admitidas. La respuesta indica los conflictos y las escrituras que no se han podido deshacer. Define `HOARD_AGENT_ID` y `HOARD_AGENT_SESSION` en el puente para identificar las escrituras. Se pueden emitir tokens con perfiles `read_only`, `drafts` y `all`.
- Las presentaciones se direccionan como `hoard://cicero/deck/<id>`. Los eventos de presentación, esquema, diapositivas, exportación y creación de temas van al bus del hub. Los temas de un sistema de diseño quedan enlazados a él. Las imágenes vienen de Prospero's Hoard cuando está en marcha; solo se contactan direcciones de bucle local.
- **Relacionado en la familia.** En «Encargo y fuentes», el panel consulta la memoria de la familia con el título guardado de la presentación o de la fuente abierta, en la esfera personal. El servidor obtiene el título en Cicero e ignora el texto, el título y el ámbito que envíe la página. Los resultados se agrupan por aplicación y se abren mediante el relé de enlaces de la familia. El panel indica cuándo la consulta tarda y permite reintentar si la memoria no está disponible o devuelve un error.
- **Enlaces de la familia.** Un `hoard://<app>/<tipo>/<id>` en una fuente o en las notas del orador se convierte en un enlace que abre el elemento correspondiente. Al editar el encargo o las notas, las direcciones también aparecen enlazadas debajo del campo. Los enlaces usan el relé `/api/family/open` de Cicero.
- **De cualquier app y a cualquier app.** El manifiesto declara lo que Cicero recibe (texto, presentaciones, imágenes, tablas, sonido, vídeo, modelos 3D, fuentes de la familia) y lo que entrega (sus presentaciones en PPTX, PDF, HTML o Markdown, hojas para repartir, cuadernillos y temas). Con eso el Hub calcula el camino entre Cicero y cualquier otra app, y enseña las diapositivas sin abrirla.
- **Abrir por URI.** Puedes copiar las direcciones de familia desde la cabecera de la presentación, una fuente, la diapositiva seleccionada o la ficha de un tema. El manifiesto abre cada `hoard://cicero/<tipo>/<id>` en su presentación, fuente, diapositiva o tema y lleva el foco al destino. Una fuente se abre en «Encargo y fuentes». Un conjunto de datos abre el panel de datos y un localizador `chars:<desde>-<hasta>` resalta el pasaje indicado.
- El botón de Faustus monta el panel de asistente compartido. Cicero aporta la identidad de su espacio de datos y el contexto de la presentación, la diapositiva, la selección y los cambios sin guardar.
- La app declara cinco skills para agentes conectados: `presentation-from-brief`, `diagram-authoring`, `image-composition`, `deep-research` y `studio-cicero-deck-and-rehearsal`. Las skills disponibles pueden ampliar el catálogo de herramientas en ejecución. El punto de entrada portable es [agent-skill/SKILL.md](agent-skill/SKILL.md).
- **Backend de conocimiento (comparación en sombra)**. El ajuste `knowledge_backend` (`PATCH /api/settings`) vale `local` por defecto: los extractos de fuentes que leen y citan como `[S<id>]` la generación del esquema y de las diapositivas los elige solo Cicero y no se ejecuta nada más. Con `shadow`, los extractos locales siguen siendo los únicos que se usan y la misma consulta se hace también en segundo plano a Mopple's Hoard (por el Hub, limitada a la presentación, cola acotada, plazo corto, sin bloquear ni hacer fallar la generación) para comparar ambos; cada comparación es una línea de `mopple-shadow.jsonl` en la carpeta de datos (solo ids, solape, recuentos, un resumen criptográfico de la consulta y tiempos, nunca texto de fuentes, títulos ni la consulta; con tope) y el resumen sale en `knowledge` de `cicero_status`, `GET /api/status` y `GET /api/health`. `mopple` prioriza las fuentes del proyecto según la búsqueda central y conserva el texto y las citas vigentes. Si no obtiene coincidencias válidas, usa la selección local.

<details>
<summary>Herramientas MCP incluidas por grupos</summary>

- Estado y presentaciones: `cicero_status`, `deck_list`, `deck_quick_preview`, `deck_create`, `deck_from_markdown`, `deck_from_sections`, `append_family_sections`, `reuse_family_section`, `family_atlas_files`, `family_atlas_catalogue`, `family_atlas_revisions`, `family_atlas_chart_preview`, `family_deliveries`, `family_delivery_get`, `deck_family_ref`, `deck_style_preview`, `deck_style_variant`, `apply_style_revision`, `family_archive_dossiers`, `family_archive_dossier_ref`, `deck_prepare_archive_dossier`, `deck_family_send`, `deck_family_sends`, `deck_pending_family_sends`, `deck_family_send_retry`, `deck_family_send_repeat`, `deck_from_family_address`, `deck_from_family_passage`, `deck_from_family_passages`, `append_family_passages`, `deck_duplicate`, `deck_publish_memory`, `deck_archive_text`, `deck_family_links`, `deck_family_candidates`, `deck_family_link_add`, `deck_family_link_remove`, `deck_get`, `deck_update`, `deck_delete`, `deck_import_pptx`.
- Fuentes y esquema: `source_add`, `source_add_family`, `source_search_family`, `source_add_family_passage`, `source_list`, `source_get`, `source_remove`, `outline_generate`, `outline_update`.
- Diapositivas: `slides_generate`, `slide_search`, `slide_get`, `slide_evidence`, `slide_cite_family_passage`, `slide_family_figures`, `slide_family_chart_compare`, `slide_family_chart_export`, `slide_family_chart_review`, `slide_family_chart_review_origin`, `slide_family_chart_archive`, `slide_family_send`, `slide_family_sends`, `insert_family_figure`, `replace_family_figure`, `slide_add`, `slides_add`, `slides_copy_to_deck`, `slides_move`, `slide_update`, `slide_edit_text`, `slide_set_image`, `slide_image`, `slide_regenerate`, `slide_approve`, `slides_approve`, `slide_revision_compare`, `slide_revert`, `slide_delete`, `slides_reorder`, `asset_import`, `figure_get`.
- Revisión y diseño: `deck_check`, `deck_evidence`, `deck_figure_revisions`, `deck_visual_review`, `deck_design`, `deck_design_audit`, `deck_visual_lab`, `deck_benchmark`, `titles_overview`, `titles_propose`, `titles_apply`, `titles_restore`, `titles_mode`.
- Temas y plantillas: `deck_theme`, `theme_from_tokens`, `deck_theme_from_preset`, `theme_delete`, `template_inspect`, `deck_template`, `deck_chrome`.
- Visuales: `visual_catalog`, `slide_visual_update`, `slide_variants`, `deck_scene`, `deck_present`.
- Movimiento, navegación y medios: `deck_animations`, `deck_transitions`, `deck_navigation`, `deck_media_control`, `media_import`, `media_get`, `scene_model_import`.
- Datos: `dataset_import`, `dataset_get`, `dataset_transform`, `dataset_visual`, `dataset_link`, `dataset_links`, `dataset_link_control`, `dataset_bind`, `dataset_connect`, `deck_data_status`, `deck_data_renew`, `deck_data_texts_update`.
- Directo y colaboración: `deck_live_start`, `deck_live_state`, `deck_live_control`, `deck_poll`, `slide_collaborate`.
- Ensayo y exportación: `deck_rehearsal`, `deck_rehearsal_notes`, `deck_archive_script`, `deck_rehearsal_runs`, `deck_export`, `deck_export_handout`, `deck_booklet_preview`, `deck_export_booklet`, `deck_handout_designcraft`.
- Versiones: `deck_version_create`, `deck_versions`, `deck_version_update`.
- El día de la charla: `deck_talk`, `deck_short_version`, `deck_preflight`, `deck_package`, `deck_phone_remote`.
- Defectos de un ensayo: `deck_defects_receive`, `deck_defects`.
- Apps Craft: `craft_discover`, `craft_call`, `vector_figure_create`.

</details>

## Estructura del proyecto

| Ruta | Contenido |
| --- | --- |
| `cicero_hoard/` | Paquete Python: API, generación, comprobaciones, exportaciones, sesiones en directo, Hoard Link incluido |
| `client/` | Interfaz React/Vite (compilada en `cicero_hoard/static`) |
| `mcp_server.py` | Puente MCP por stdio |
| `faustus-plugin.json` | Manifiesto del plugin de Faustus |
| `agent-skill/` | Skill portable para agentes |
| `docs/` | Referencias de API y funciones ([API](docs/API.md), [visuales para agentes](docs/AGENT_VISUALS.md), [datos y presentación](docs/DATA_PRESENTATION.md), [medios en directo](docs/LIVE_MEDIA.md), [navegación interactiva](docs/INTERACTIVE_NAVIGATION.md), [autoría avanzada](docs/ADVANCED_AUTHORING.md)) |
| `scripts/` | `dev.py`, `launch.py`, galería visual |
| `tests/` | Pruebas |

## Desarrollo

```bash
pip install -r requirements.txt
python -m pytest -q
```

Las pruebas usan sustitutos para el modelo y el estudio de imágenes. La prueba de PDF con navegador real se omite si no hay un navegador compatible. Licencia: véase [LICENSE](LICENSE).

La herramienta de solo lectura `cicero_link_health` acepta una llamada HTTP autenticada sin argumentos. Devuelve el ID y la versión de la app sin consultar las presentaciones ni los modelos.
