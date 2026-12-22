"""Pydantic models shared by the API, the agent tools and the generator: every input goes through them."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal, Optional, Union
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LAYOUTS = ("title", "section", "bullets", "two_column", "image_text", "quote", "chart", "closing",
           "evidence", "comparison", "diagram", "metrics", "table", "image_full", "freeform")
Layout = Literal["title", "section", "bullets", "two_column", "image_text", "quote", "chart", "closing",
                 "evidence", "comparison", "diagram", "metrics", "table", "image_full", "freeform"]
Language = Literal["es", "en"]
DeckStatus = Literal["draft", "outline", "review", "ready"]
SlideStatus = Literal["draft", "approved"]
ExportFormat = Literal["pptx", "pdf", "html", "md"]

MAX_SLIDES = 40
MAX_BLOCKS = 8
MAX_ITEMS = 12
MAX_ITEM_CHARS = 400
MAX_TEXT_CHARS = 2000


def _strip_list(values: Any, limit: int, maxlen: int) -> list[str]:
    out: list[str] = []
    for value in values or []:
        text = str(value).strip()
        if text:
            out.append(text)
    if len(out) > limit:
        raise ValueError(f"at most {limit} items")
    for text in out:
        if len(text) > maxlen:
            raise ValueError(f"an item is longer than {maxlen} characters")
    return out


class NavigationAction(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    kind: Literal['slide','url','next','previous','return']
    slide_id: Optional[str] = Field(None,min_length=1,max_length=40)
    url: Optional[str] = Field(None,min_length=1,max_length=2000)
    label: Optional[str] = Field(None,max_length=200)

    @model_validator(mode='after')
    def _destination(self):
        if self.kind=='slide' and not self.slide_id:raise ValueError('A slide action needs slide_id')
        if self.kind!='slide' and self.slide_id:raise ValueError('Only slide actions use slide_id')
        if self.kind=='url':
            if not self.url or any(ord(c)<32 for c in self.url):raise ValueError('Supply a valid link URL')
            parsed=urlsplit(self.url)
            if not ((parsed.scheme in ('http','https') and parsed.hostname) or (parsed.scheme=='mailto' and parsed.path)):
                raise ValueError('Links use HTTP, HTTPS or mailto URLs')
        elif self.url:raise ValueError('Only URL actions use url')
        return self


class EmbedRef(BaseModel):
    """The thing of another app a block shows (embeds.py)."""
    model_config = ConfigDict(extra='ignore')
    uri: str = Field(..., max_length=2000, pattern=r'^hoard://')
    part: Optional[str] = Field(None, max_length=4000)
    mode: Literal['live', 'fixed'] = 'live'
    revision: Optional[str] = Field(None, max_length=200)
    seen: Optional[str] = Field(None, max_length=64)
    title: Optional[str] = Field(None, max_length=300)


class _Block(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    build: Optional[int] = Field(None, ge=0, le=40)
    effect: Optional[Literal['none','fade','wipe','draw','stages']] = None
    duration_ms: Optional[int] = Field(None, ge=100, le=2000)
    id: Optional[str] = Field(None,max_length=60,pattern=r'^[a-zA-Z0-9_-]+$')
    frame: Optional[list[float]] = Field(None,min_length=4,max_length=4)
    font_size: Optional[int] = Field(None,ge=14,le=96)
    action: Optional[NavigationAction] = None
    embed: Optional[EmbedRef] = None

    @field_validator('frame')
    @classmethod
    def _frame(cls,v):
        if v is not None and (not all(math.isfinite(n) for n in v) or min(v)<0 or v[2]<=0 or v[3]<=0 or v[0]+v[2]>1 or v[1]+v[3]>1):raise ValueError('Frames are x, y, width and height fractions inside the content area')
        return v


class BulletsBlock(_Block):
    type: Literal["bullets"] = "bullets"
    items: list[str] = Field(default_factory=list)

    @field_validator("items", mode="before")
    @classmethod
    def _items(cls, value: Any) -> list[str]:
        return _strip_list(value, MAX_ITEMS, MAX_ITEM_CHARS)


class TextBlock(_Block):
    type: Literal["text"] = "text"
    text: str = Field("", max_length=MAX_TEXT_CHARS)


class ImageBlock(_Block):
    type: Literal["image"] = "image"
    asset_id: str = Field(..., min_length=1, max_length=64)
    caption: Optional[str] = Field(None, max_length=300)
    fit: Optional[Literal['contain','cover']]=None
    position: Optional[list[float]]=Field(None,min_length=2,max_length=2)

    @field_validator('position')
    @classmethod
    def _position(cls,v):
        if v is not None and any(not math.isfinite(n) or not 0<=n<=1 for n in v):raise ValueError('Image position must be between zero and one')
        return v


class QuoteBlock(_Block):
    type: Literal["quote"] = "quote"
    text: str = Field("", max_length=600)
    attribution: Optional[str] = Field(None, max_length=200)


class MediaBlock(_Block):
    type: Literal['video', 'audio']
    asset_id: str = Field(..., min_length=1, max_length=64)
    poster_id: Optional[str] = Field(None, max_length=64)
    caption: Optional[str] = Field(None, max_length=300)
    autoplay: bool = False
    loop: bool = False
    muted: bool = False
    controls: bool = True
    start: float = Field(0, ge=0, allow_inf_nan=False)
    end: Optional[float] = Field(None, gt=0, allow_inf_nan=False)
    volume: float = Field(1, ge=0, le=1, allow_inf_nan=False)
    playback_rate: float = Field(1, ge=.25, le=4, allow_inf_nan=False)
    fit: Literal['contain', 'cover'] = 'contain'
    subtitles: Optional[str] = Field(None, max_length=100000, description='WebVTT captions, beginning with WEBVTT.')

    @model_validator(mode='after')
    def _range(self):
        if self.end is not None and self.end <= self.start:
            raise ValueError('Media end must be later than start')
        if self.subtitles and not self.subtitles.lstrip().startswith('WEBVTT'):
            raise ValueError('Subtitles must use WebVTT')
        return self


class ChartSeries(_Block):
    name: str = Field("", max_length=80)
    values: list[Optional[float]] = Field(default_factory=list, max_length=2000)
    x_values: Optional[list[float]] = Field(None, max_length=2000)
    lower: Optional[list[Optional[float]]] = Field(None, max_length=2000)
    upper: Optional[list[Optional[float]]] = Field(None, max_length=2000)
    color: Optional[str] = Field(None, pattern=r'^#[0-9a-fA-F]{6}$')
    sizes: Optional[list[float]] = Field(None, max_length=2000)

    @field_validator("values", "x_values", "lower", "upper", "sizes")
    @classmethod
    def _finite(cls, values):
        if values is not None and any(v is not None and not math.isfinite(v) for v in values):
            raise ValueError("chart values must be finite numbers")
        return values

    @model_validator(mode='after')
    def _bounds(self):
        for field in ('x_values','lower','upper','sizes'):
            value=getattr(self,field)
            if value is not None and len(value)!=len(self.values):
                raise ValueError(f'{field} must match the values length')
        if (self.lower is None)!=(self.upper is None):
            raise ValueError('Provide both lower and upper bounds')
        if self.lower is not None:
            for value,lo,hi in zip(self.values,self.lower,self.upper):
                if lo is not None and hi is not None and (lo>hi or (value is not None and not lo<=value<=hi)):
                    raise ValueError('Bounds must contain the central value')
        return self


class ChartAnnotation(_Block):
    text: str = Field(..., min_length=1, max_length=160)
    category: int = Field(0, ge=0, le=1999)
    series: int = Field(0, ge=0, le=5)


class ChartReference(_Block):
    value: float = Field(..., allow_inf_nan=False)
    label: str = Field('', max_length=80)


class ChartBlock(_Block):
    type: Literal["chart"] = "chart"
    animation: Optional[Literal['none','series','points','update']]=None
    animation_ms: Optional[int] = Field(None,ge=100,le=10000)
    states: Optional[list[dict[str,Any]]] = Field(None,max_length=20)
    @field_validator('states')
    @classmethod
    def _states(cls,values):
        if values:
            for state in values:
                if set(state)-{'categories','series','title'}:raise ValueError('Chart states use categories, series and title')
                categories=state.get('categories')
                if not categories:raise ValueError('Each chart state needs categories')
                series=[ChartSeries.model_validate(s) for s in state.get('series',[])]
                if not series or any(len(s.values)!=len(categories) for s in series):raise ValueError('State series must match categories')
        return values
    chart: Literal["bar", "bar_horizontal", "line", "area", "pie", "donut", "scatter", "bubble",
                   "dot", "dumbbell", "band", "heatmap", "waterfall", "funnel"] = "bar"
    title: Optional[str] = Field(None, max_length=200)
    categories: list[str] = Field(default_factory=list, max_length=2000)
    series: list[ChartSeries] = Field(default_factory=list, max_length=6)
    unit: Optional[str] = Field(None, max_length=40)
    x_label: Optional[str] = Field(None, max_length=80)
    y_label: Optional[str] = Field(None, max_length=80)
    highlight: Optional[list[int]] = Field(None, max_length=40)
    annotations: Optional[list[ChartAnnotation]] = Field(None, max_length=12)
    references: Optional[list[ChartReference]] = Field(None, max_length=8)
    show_legend: Optional[bool] = None
    show_values: Optional[bool] = None
    zero_baseline: Optional[bool] = None
    stacked: Optional[bool] = None

    @field_validator("categories", mode="before")
    @classmethod
    def _cats(cls, value: Any) -> list[str]:
        return [str(v).strip()[:80] for v in (value or [])]

    @model_validator(mode='after')
    def _specialized(self):
        for state in self.states or []:
            ChartBlock.model_validate({**self.model_dump(exclude={'states'}),**state,'states':None})
        if self.chart=='dumbbell' and self.series and len(self.series)!=2:
            raise ValueError('A dumbbell comparison needs exactly two series')
        if self.chart in ('scatter','bubble','band'):
            for series in self.series:
                if series.values and series.x_values is None:
                    raise ValueError(f'{self.chart} needs numeric x_values')
        if self.chart=='band' and any(s.lower is None for s in self.series):
            raise ValueError('A band chart needs lower and upper bounds')
        if self.chart=='bubble' and any(s.sizes is None for s in self.series):
            raise ValueError('Bubble charts need explicit sizes')
        if any(v<0 for s in self.series for v in s.sizes or []):raise ValueError('Bubble sizes cannot be negative')
        if self.categories and self.series:
            if any(a.category>=len(self.categories) or a.series>=len(self.series) for a in self.annotations or []):
                raise ValueError('An annotation refers to an absent category or series')
            if any(a.category<len(self.series[a.series].values) and self.series[a.series].values[a.category] is None for a in self.annotations or []):
                raise ValueError('An annotation needs an observed value, not a gap')
            if any(i<0 or i>=len(self.categories) for i in self.highlight or []):raise ValueError('A highlight refers to an absent category')
        if self.chart in ('pie','donut','funnel') and any(v is not None and v<0 for s in self.series for v in s.values):
            raise ValueError('Proportion and funnel values cannot be negative')
        if self.categories and any(len(s.values)!=len(self.categories) for s in self.series):
            # Legacy charts retain their diagnostic instead of becoming uneditable.
            if self.chart not in ('bar','line','pie'):
                raise ValueError('Each series must match the categories length')
        return self


class DiagramNode(_Block):
    id: str = Field(..., min_length=1, max_length=40, pattern=r'^[a-zA-Z0-9_-]+$')
    label: str = Field(..., min_length=1, max_length=100)
    detail: Optional[str] = Field(None, max_length=160)
    emphasis: Optional[bool] = None


class DiagramEdge(_Block):
    source: str = Field(..., max_length=40)
    target: str = Field(..., max_length=40)
    label: Optional[str] = Field(None, max_length=60)


class DiagramBlock(_Block):
    type: Literal['diagram'] = 'diagram'
    direction: Literal['right','down'] = 'right'
    nodes: list[DiagramNode] = Field(..., min_length=1, max_length=24)
    edges: list[DiagramEdge] = Field(default_factory=list, max_length=48)
    title: Optional[str] = Field(None, max_length=200)

    @model_validator(mode='after')
    def _graph(self):
        ids=[n.id for n in self.nodes]
        if len(set(ids))!=len(ids):raise ValueError('Node IDs must be unique')
        if any(e.source not in ids or e.target not in ids for e in self.edges):
            raise ValueError('Every connection must refer to existing nodes')
        return self


class MetricItem(_Block):
    value: str = Field(..., min_length=1, max_length=32)
    label: str = Field(..., min_length=1, max_length=80)
    detail: Optional[str] = Field(None, max_length=160)
    emphasis: Optional[bool] = None


class MetricsBlock(_Block):
    type: Literal['metrics'] = 'metrics'
    items: list[MetricItem] = Field(..., min_length=1, max_length=6)


class TableBlock(_Block):
    type: Literal['table'] = 'table'
    headers: list[str] = Field(..., min_length=1, max_length=10)
    rows: list[list[str]] = Field(..., min_length=1, max_length=30)
    title: Optional[str] = Field(None, max_length=200)
    highlight_rows: Optional[list[int]] = Field(None, max_length=30)

    @model_validator(mode='after')
    def _dimensions(self):
        if any(len(row)!=len(self.headers) for row in self.rows):
            raise ValueError('All table rows must match the headers')
        if any(len(cell)>240 for row in [self.headers,*self.rows] for cell in row):
            raise ValueError('Table cells may contain at most 240 characters')
        if any(i<0 or i>=len(self.rows) for i in self.highlight_rows or []):raise ValueError('A highlighted row must exist')
        return self

class Milestone(_Block):
    label:str=Field(...,min_length=1,max_length=80)
    date:str=Field('',max_length=40)
    detail:str=Field('',max_length=120)
    emphasis:bool=False

class TimelineBlock(_Block):
    type:Literal['timeline']='timeline'
    items:list[Milestone]=Field(...,min_length=2,max_length=8)
    title:Optional[str]=Field(None,max_length=200)


class ColumnsBlock(_Block):
    type: Literal["columns"] = "columns"
    left_title: Optional[str] = Field(None, max_length=120)
    left: list[str] = Field(default_factory=list)
    right_title: Optional[str] = Field(None, max_length=120)
    right: list[str] = Field(default_factory=list)

    @field_validator("left", "right", mode="before")
    @classmethod
    def _items(cls, value: Any) -> list[str]:
        return _strip_list(value, MAX_ITEMS, MAX_ITEM_CHARS)


class SceneMaterial(BaseModel):
    color:Optional[str]=Field(None,pattern=r'^#[0-9a-fA-F]{6}$')
    roughness:Optional[float]=Field(None,ge=0,le=1,allow_inf_nan=False)
    metalness:Optional[float]=Field(None,ge=0,le=1,allow_inf_nan=False)
    opacity:Optional[float]=Field(None,ge=0,le=1,allow_inf_nan=False)
    wireframe:Optional[bool]=None

class SceneLight(BaseModel):
    type:Literal['hemisphere','ambient','directional','point','spot']='directional'
    color:str=Field('#FFFFFF',pattern=r'^#[0-9a-fA-F]{6}$')
    ground_color:str=Field('#667788',pattern=r'^#[0-9a-fA-F]{6}$')
    intensity:float=Field(3,ge=0,allow_inf_nan=False)
    position:list[float]=Field(default_factory=lambda:[5,9,7],min_length=3,max_length=3)
    target:list[float]=Field(default_factory=lambda:[0,0,0],min_length=3,max_length=3)
    distance:float=Field(0,ge=0,allow_inf_nan=False)
    angle:float=Field(math.pi/3,gt=0,le=math.pi/2,allow_inf_nan=False)
    cast_shadow:bool=False
    @field_validator('position','target')
    @classmethod
    def _finite(cls,v):
        if any(not math.isfinite(x) for x in v):raise ValueError('Light coordinates must be finite')
        return v

class SceneObject(BaseModel):
    id:str=Field(...,min_length=1,max_length=60,pattern=r'^[a-zA-Z0-9_-]+$')
    shape:Literal['box','sphere','cylinder','cone','torus','model']='box'
    asset_id:Optional[str]=None
    fit:bool=True
    material:Optional[SceneMaterial]=None
    animation_clip:Optional[int]=Field(None,ge=0)
    animation_speed:float=Field(1,ge=0,allow_inf_nan=False)
    cast_shadow:bool=False
    receive_shadow:bool=False
    position:list[float]=Field(default_factory=lambda:[0,0,0],min_length=3,max_length=3)
    rotation:list[float]=Field(default_factory=lambda:[0,0,0],min_length=3,max_length=3)
    scale:list[float]=Field(default_factory=lambda:[1,1,1],min_length=3,max_length=3)
    color:str=Field('#278C8C',pattern=r'^#[0-9a-fA-F]{6}$')
    label:str=Field('',max_length=100)
    roughness:float=Field(.65,ge=0,le=1,allow_inf_nan=False)
    metalness:float=Field(.1,ge=0,le=1,allow_inf_nan=False)
    @model_validator(mode='after')
    def _model(self):
        if self.shape=='model' and not self.asset_id:raise ValueError('An imported model needs asset_id')
        return self
    @field_validator('position','rotation','scale')
    @classmethod
    def _finite(cls,v):
        if any(not math.isfinite(x) for x in v):raise ValueError('Scene coordinates must be finite')
        return v

class CameraPose(BaseModel):
    time:float=Field(0,ge=0,le=600,allow_inf_nan=False)
    position:list[float]=Field(...,min_length=3,max_length=3)
    target:list[float]=Field(default_factory=lambda:[0,0,0],min_length=3,max_length=3)
    @field_validator('position','target')
    @classmethod
    def _finite(cls,v):
        if any(not math.isfinite(x) for x in v):raise ValueError('Camera coordinates must be finite')
        return v

class Scene3DBlock(_Block):
    type:Literal['scene3d']='scene3d'
    objects:list[SceneObject]=Field(...,min_length=1,max_length=200)
    camera_path:list[CameraPose]=Field(default_factory=lambda:[CameraPose(position=[6,5,8])],min_length=1,max_length=30)
    background:str=Field('#F4F6F8',pattern=r'^#[0-9a-fA-F]{6}$')
    orbit:bool=True
    auto_frame:bool=False
    loop:bool=True
    grid:bool=False
    lights:Optional[list[SceneLight]]=None
    exposure:float=Field(1,gt=0,allow_inf_nan=False)
    shadows:bool=False
    caption:str=Field('',max_length=300)
    poster_id:Optional[str]=Field(None,max_length=64)
    @model_validator(mode='after')
    def _ids_times(self):
        if len({o.id for o in self.objects})!=len(self.objects):raise ValueError('Scene object IDs must be unique')
        times=[p.time for p in self.camera_path]
        if times!=sorted(set(times)):raise ValueError('Camera keyframe times must increase')
        return self

class PollBlock(_Block):
    type:Literal['poll']='poll'
    poll_id:str=Field(...,min_length=1,max_length=40)
    question:str=Field('',max_length=300)
    options:list[str]=Field(default_factory=list,max_length=12)
    results:list[int]=Field(default_factory=list,max_length=12)
    poll_url:str=Field('',max_length=2000)

Block = Annotated[
    Union[BulletsBlock, TextBlock, ImageBlock, QuoteBlock, ChartBlock, ColumnsBlock,
            DiagramBlock, MetricsBlock, TableBlock, TimelineBlock, MediaBlock,Scene3DBlock,PollBlock],
    Field(discriminator="type"),
]


def dump_blocks(blocks: list[Any]) -> list[dict[str, Any]]:
    """Blocks as plain dicts, without unset optional keys, in a stable shape."""
    return [b.model_dump(exclude_none=True) if hasattr(b, "model_dump") else dict(b) for b in blocks]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DeckCreate(_Body):
    title: str = Field(..., min_length=1, max_length=200)
    brief: str = Field("", max_length=8000)
    audience: str = Field("", max_length=300)
    tone: str = Field("", max_length=200)
    language: Optional[Language] = None
    slide_count: int = Field(10, ge=3, le=MAX_SLIDES)
    theme: Optional[str] = Field(None, max_length=40)


class MarkdownDeckBody(BaseModel):
    markdown: str
    title: str = ""
    language: Language | None = None


class FamilyLinkBody(BaseModel):
    uri: str
    label: str = ""


class FamilyPassage(BaseModel):
    uri: str
    title: str = ""
    text: str


class FamilyDeckAddress(BaseModel):
    uri: str
    language: Language | None = None


class FamilyDeckPassages(BaseModel):
    passages: list[FamilyPassage]
    title: str = ""
    language: Language | None = None
    as_slides: bool = False


class FamilyPassageBatch(BaseModel):
    passages: list[FamilyPassage]
    batch_key: str | None = None


class SlideFamilyPassage(FamilyPassage):
    expected_revision: int | None = None


class FamilyDeck(FamilyPassage):
    language: Language | None = None


class SlideApprovalBatch(BaseModel):
    approved: bool = True
    slide_ids: list[str] | None = None


class DeckDuplicate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    slide_ids: list[str] | None = None


class SlideMoveBody(BaseModel):
    slide_ids: list[str]
    before_id: str | None = Field(None, description="Insert before this unselected slide; omit to move to the end.")


class SlideCopyBody(BaseModel):
    target_id: str
    slide_ids: list[str]


class DeckPatch(_Body):
    pinned: Optional[bool] = None
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    brief: Optional[str] = Field(None, max_length=8000)
    audience: Optional[str] = Field(None, max_length=300)
    tone: Optional[str] = Field(None, max_length=200)
    language: Optional[Language] = None
    slide_count: Optional[int] = Field(None, ge=3, le=MAX_SLIDES)
    theme: Optional[str] = Field(None, max_length=40)


class SourceText(_Body):
    title: str = Field("", max_length=300)
    text: str = Field(..., min_length=1, max_length=400_000)
    kind: Literal["text", "markdown"] = "text"


class OutlineItemIn(_Body):
    id: Optional[str] = Field(None, max_length=40)
    title: str = Field(..., min_length=1, max_length=200)
    purpose: str = Field("", max_length=500)
    points: list[str] = Field(default_factory=list)
    layout_hint: Optional[Layout] = None

    @field_validator("points", mode="before")
    @classmethod
    def _points(cls, value: Any) -> list[str]:
        return _strip_list(value, 8, MAX_ITEM_CHARS)

    @field_validator("layout_hint", mode="before")
    @classmethod
    def _hint(cls, value: Any) -> Any:
        return value or None


class OutlineBody(_Body):
    items: list[OutlineItemIn] = Field(..., max_length=MAX_SLIDES)


class SlidesGenerateBody(_Body):
    only_missing: bool = False


class SlideAddBody(_Body):
    after_id: Optional[str] = Field(None, max_length=40)
    layout: Layout = "bullets"
    title: str = Field("", max_length=200)
    subtitle: Optional[str] = Field(None, max_length=300)
    blocks: Optional[list[Block]] = Field(None, max_length=MAX_BLOCKS)
    notes: str = Field("", max_length=6000)
    image_prompt: Optional[str] = Field(None, max_length=1000)
    sources: Optional[list[int]] = Field(None, max_length=50)


class SlidePatch(_Body):
    expected_revision: Optional[int] = Field(None, ge=1)
    title: Optional[str] = Field(None, max_length=200)
    subtitle: Optional[str] = Field(None, max_length=300)
    layout: Optional[Layout] = None
    blocks: Optional[list[Block]] = Field(None, max_length=MAX_BLOCKS)
    notes: Optional[str] = Field(None, max_length=6000)
    image_prompt: Optional[str] = Field(None, max_length=1000)
    sources: Optional[list[int]] = Field(None, max_length=50)


class RegenerateBody(_Body):
    feedback: str = Field("", max_length=2000)


class RevertBody(_Body):
    revision: int = Field(..., ge=1)


class ReorderBody(_Body):
    order: list[str] = Field(..., min_length=1, max_length=MAX_SLIDES * 3)


class PdfHandoutBody(BaseModel):
    slides_per_page: Literal[2, 4] = 2


class PdfBookletBody(BaseModel):
    binding: Literal["left", "right"] = Field("left", description="left: opens like a book read left to right; right: mirrored.")
    flip: Literal["short", "long"] = Field("short", description="How the printer turns the paper for the back side: short edge (usual for booklets) or long edge.")
    slide_ids: list[str] | None = Field(None, max_length=MAX_SLIDES, description="Only these slides, in this order (a reordered selection). Default: the whole deck.")

    @field_validator("slide_ids")
    @classmethod
    def validate_booklet_selection(cls, ids):
        if ids is not None and (not ids or len(ids) != len(set(ids))):
            raise ValueError("Select each slide once in reading order.")
        return ids


class ArchiveTextBody(BaseModel):
    slide_ids: list[str] | None = None


class ExportBody(_Body):
    format: ExportFormat
    slide_ids: list[str] | None = None


class ThemeFromTokensBody(_Body):
    tokens_id: str = Field(..., min_length=1, max_length=80)
    mode: Literal["light", "dark"] = "light"


class ThemeFromPresetBody(_Body):
    preset: str = Field(..., min_length=1, max_length=80)
    mode: Literal["light", "dark"] = "light"


class PresetPickBody(_Body):
    deck_id: Optional[str] = Field(None, max_length=40)
    brief: Optional[str] = Field(None, max_length=2000)
    n: int = Field(3, ge=1, le=6)
    use_model: bool = True


class DesignAuditBody(_Body):
    prepare: bool = False
    lang: Optional[str] = Field(None, max_length=8)


class SlideImageBody(_Body):
    prompt: Optional[str] = Field(None, max_length=1000)


class SlideSetImageBody(_Body):
    asset_id: str = Field(..., min_length=1, max_length=64)
    caption: Optional[str] = Field(None, max_length=300,
                                   description="Omit to preserve an existing caption; null clears it.")
    image_index: int = Field(0, ge=0, le=MAX_BLOCKS,
                             description="Zero-based image number, excluding other block types. Use the image count to append.")
    expected_revision: Optional[int] = Field(None, ge=1,
                                            description="Optional revision from slide_get; stale edits return conflict.")


class SettingsBody(_Body):
    model: Optional[str] = Field(None, max_length=200)
    default_language: Optional[Language] = None
    knowledge_backend: Optional[Literal["local", "shadow", "mopple"]] = None


class GeneratedSlide(BaseModel):
    """What the model (or the fallback) proposes for one slide, before it is stored."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    layout: Layout = "bullets"
    title: str = Field("", max_length=200)
    subtitle: Optional[str] = Field(None, max_length=300)
    blocks: list[Block] = Field(default_factory=list, max_length=MAX_BLOCKS)
    notes: str = Field("", max_length=6000)
    sources: list[int] = Field(default_factory=list, max_length=50)
    image_prompt: Optional[str] = Field(None, max_length=1000)

    @field_validator("sources", mode="before")
    @classmethod
    def _sources(cls, value: Any) -> list[int]:
        out: list[int] = []
        for item in value or []:
            text = str(item).strip().lstrip("Ss[").rstrip("]")
            if text.isdigit():
                out.append(int(text))
        return out

    @model_validator(mode="before")
    @classmethod
    def _null_lists(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = dict(data)
            for key in ("blocks", "sources"):
                if data.get(key) is None:
                    data.pop(key, None)
            if data.get("notes") is None:
                data.pop("notes", None)
        return data


class GeneratedOutlineItem(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=200)
    purpose: str = Field("", max_length=500)
    points: list[str] = Field(default_factory=list)
    layout_hint: Optional[Layout] = None

    @field_validator("points", mode="before")
    @classmethod
    def _points(cls, value: Any) -> list[str]:
        return [str(p).strip()[:MAX_ITEM_CHARS] for p in (value or []) if str(p).strip()][:8]

    @field_validator("layout_hint", mode="before")
    @classmethod
    def _hint(cls, value: Any) -> Any:
        return value if value in LAYOUTS else None

    @field_validator("purpose", mode="before")
    @classmethod
    def _purpose(cls, value: Any) -> Any:
        return "" if value is None else str(value)[:500]


class GeneratedOutline(BaseModel):
    model_config = ConfigDict(extra="ignore")

    items: list[GeneratedOutlineItem] = Field(..., min_length=1, max_length=MAX_SLIDES)
