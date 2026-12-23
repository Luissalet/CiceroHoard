// The texts of a slide by their place, as its HTML names them: "title", or the block and "items/2", "text/0", "rows/1/2", "nodes/0/label".
import { blockToApi } from "./blocks.js";

const BLANK = "\u200b";                                  // an empty line that is still a line: it can be pressed and written
export const clean = (text) => String(text ?? "").replaceAll(BLANK, "").replace(/\u00a0/g, " ");
const lines = (text) => String(text || "").split(/\n+/).map((line) => line.trim()).filter(Boolean);
const LISTS = { items: true, left: true, right: true };

export function readField(draft, block, field) {
  if (block === null) return draft[field] || "";
  const parts = field.split("/");
  const owner = draft.blocks[block];
  if (!owner) return "";
  if (parts[0] === "text" && parts.length > 1) return lines(owner.text)[Number(parts[1])] || "";
  return parts.reduce((value, key) => value?.[key], owner) ?? "";
}

const put = (owner, [key, ...rest], value) => {
  const copy = Array.isArray(owner) ? owner.slice() : { ...owner };
  copy[key] = rest.length ? put(copy[key], rest, value) : value;
  return copy;
};
const withBlock = (draft, block, next) => ({ ...draft, blocks: draft.blocks.map((b, i) => (i === block ? next : b)) });

export function writeField(draft, block, field, value) {
  if (block === null) return { ...draft, [field]: value };
  const parts = field.split("/");
  const owner = draft.blocks[block];
  if (parts[0] === "text" && parts.length > 1) {
    const all = lines(owner.text);
    all[Number(parts[1])] = value;
    return withBlock(draft, block, { ...owner, text: all.join("\n") });
  }
  return withBlock(draft, block, put(owner, parts, value));
}

/** Whether Enter opens another line here: bullets, columns and paragraphs. */
export const splits = (draft, block, field) => {
  const parts = field.split("/");
  const type = draft.blocks[block]?.type;
  return block !== null && parts.length === 2 && ((parts[0] === "text" && type === "text") || (LISTS[parts[0]] && ["bullets", "columns"].includes(type)));
};

const list = (draft, block, key) => (key === "text" ? lines(draft.blocks[block].text) : draft.blocks[block][key].slice());
const back = (draft, block, key, all) => withBlock(draft, block, { ...draft.blocks[block], [key]: key === "text" ? all.map((line) => line || BLANK).join("\n") : all });

export function splitField(draft, block, field, before, after) {
  const [key, at] = field.split("/");
  const all = list(draft, block, key);
  all.splice(Number(at), 1, before, after);
  return back(draft, block, key, all);
}

/** Join a line with the one before it; where the caret goes is the length the previous one had. */
export function joinField(draft, block, field, text) {
  const [key, at] = field.split("/");
  const n = Number(at);
  const all = list(draft, block, key);
  if (n < 1) return null;
  const caret = clean(all[n - 1]).length;
  all.splice(n - 1, 2, clean(all[n - 1]) + text);
  return { draft: back(draft, block, key, all), field: `${key}/${n - 1}`, caret };
}

const filled = (value) => (String(value ?? "").trim() ? value : BLANK);

/** The draft as the server can draw it although it is half written, and which block of the draft each drawn one is. */
export function toDraw(draft, t) {
  const blocks = [];
  const places = [];
  draft.blocks.forEach((block, i) => {
    let b = { ...block };
    if (b.type === "bullets") b.items = b.items.length ? b.items.map(filled) : [BLANK];
    else if (b.type === "columns") { b.left = b.left.length ? b.left.map(filled) : [BLANK]; b.right = b.right.length ? b.right.map(filled) : [BLANK]; }
    else if (b.type === "metrics") b.items = b.items.map((item) => ({ ...item, value: filled(item.value), label: filled(item.label) }));
    else if (b.type === "timeline") b.items = b.items.map((item) => ({ ...item, label: filled(item.label) }));
    else if (b.type === "diagram") b.nodes = b.nodes.map((node) => ({ ...node, label: filled(node.label) }));
    else if (b.type === "quote") b.text = filled(b.text);
    else if (b.type === "chart") {
      const number = (value) => { const text = String(value ?? "").trim().replace(",", "."); return text === "" || !Number.isFinite(Number(text)) ? null : Number(text); };
      b = { ...b, categories: b.categories.map(filled), series: b.series.map((s) => ({ ...s, name: filled(s.name), values: s.values.map(number) })) };
    }
    try {
      blocks.push(["bullets", "columns", "quote"].includes(b.type) ? { ...b, build: b.build || undefined, font_size: b.font_size || undefined } : blockToApi(b, t, i + 1));
      places.push(i);
    } catch { /* a block without its image yet: it is drawn when it has one */ }
  });
  return { body: { layout: draft.layout, title: draft.title, subtitle: draft.subtitle, blocks }, places };
}

/** What is saved: the draft without the marks of the lines that were left empty. */
export const tidy = (draft) => JSON.parse(JSON.stringify(draft).replaceAll(BLANK, ""));
