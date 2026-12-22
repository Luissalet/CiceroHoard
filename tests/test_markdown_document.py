"""A document handed over as Markdown becomes a presentation one would show: a cover, a slide for each section and its tables as tables."""
from cicero_hoard.markdown_import import create

MINUTES = """# Acta: Reunión con la editorial

Fecha: 17 de septiembre de 2026

_Generada con un modelo local. Revisa las citas._

## Resumen

- Doce cuentos cortos junto al mar
- Diez láminas a doble página
- Formato de 21 × 28
- Papel verjurado de 150 g
- Mil doscientos euros a la firma
- El resto, con el arte final
- La cubierta va aparte

**Decisiones**

- Papel Crema Norte
  - «Ese sí», dijo Marina

## Acuerdos

| Acuerdo | Quién | Para cuándo | Estado |
|---|---|---|---|
| Mandar una muestra | Clara | esta semana | |
| Pasar una prueba de color | Marina | 31/10/2026 | |

## Contexto

El impresor propuso un estucado mate, pero la acuarela pierde los azules en un papel tan liso. Clara llevó tres muestras. La tercera, un verjurado de ciento cincuenta gramos, aguantó el agua sin ondularse y dejó ver el grano del pincel. Con esa se queda el libro, y la muestra definitiva llega esta semana.
"""


def slides_of(client, deck_id):
    return client.get(f"/api/decks/{deck_id}").json()["slides"]


def test_minutes_become_slides_and_not_one_wall_of_text(client):
    made = create(client.svc, MINUTES, "Reunión con la editorial")
    slides = slides_of(client, made["deck_id"])
    assert [s["title"] for s in slides] == ["Reunión con la editorial", "Resumen", "Resumen (2)", "Decisiones", "Acuerdos", "Contexto"]
    cover, first, second, decided, agreed, context = slides
    assert cover["layout"] == "title" and cover["subtitle"].startswith("Fecha: 17") and "Revisa las citas" in cover["notes"] and not cover["blocks"]
    assert len(first["blocks"][0]["items"]) == 6 and second["blocks"][0]["items"] == ["La cubierta va aparte"]
    assert decided["blocks"][0]["items"] == ["Papel Crema Norte"] and "«Ese sí»" in decided["notes"]                     # what hangs from a point is told
    assert agreed["layout"] == "table" and agreed["blocks"][0]["headers"] == ["Acuerdo", "Quién", "Para cuándo"]           # an empty column is left out
    assert len(context["blocks"][0]["items"]) == 4 and context["notes"].startswith("El impresor propuso")                  # the whole paragraph is there to say it


def test_what_was_written_as_slides_stays_so(client):
    made = create(client.svc, "# Uno\n## Entrada\n- a\n\n---\n\n# Dos\n\nTexto.")
    assert [s["title"] for s in slides_of(client, made["deck_id"])] == ["Uno", "Dos"]
    made = create(client.svc, "# Uno\n## Entrada\n- a\n- b")
    slides = slides_of(client, made["deck_id"])
    assert len(slides) == 1 and slides[0]["subtitle"] == "Entrada"


def test_a_long_text_without_a_title_and_with_code_keeps_everything(client):
    text = "## Uso\n\n```\n# no es un titulo\nls -la\n```\n\n> Una cita larga.\n\n## Pasos\n\n1. Abrir\n2. Cerrar\n"
    slides = slides_of(client, create(client.svc, text, "Guía")["deck_id"])
    assert [s["title"] for s in slides] == ["Guía", "Uso", "Uso (2)", "Pasos"] and "# no es un titulo" in slides[1]["blocks"][0]["text"]
    assert slides[2]["blocks"][0] == {"type": "quote", "text": "Una cita larga.", "attribution": None} or slides[2]["blocks"][0]["text"] == "Una cita larga."
    assert slides[3]["blocks"][0]["items"] == ["Abrir", "Cerrar"]


def test_a_long_section_is_told_whole_in_the_notes(client):
    long = " ".join(f"Frase número {n} de una sección que no se acaba." for n in range(500))
    slides = slides_of(client, create(client.svc, f"# T\n\n## Larga\n\n{long}\n\n## Otra\n\n- a\n", "")["deck_id"])
    told = " ".join(s["notes"] for s in slides if s["title"].startswith("Larga"))
    assert all(len(s["notes"]) <= 6000 for s in slides) and all(f"Frase número {n} " in told for n in range(500))
    assert slides[-1]["title"] == "Otra"


def test_what_does_not_fit_in_a_presentation_is_said(client):
    made = create(client.svc, "# T\n\n" + "\n\n".join(f"## Parte {n}\n\n- punto" for n in range(50)), "")
    assert len(made["slide_ids"]) == made["limit"] == 40 and made["left_out"] == [f"Parte {n}" for n in range(39, 50)]
