const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";

// Text always goes through textContent/append, so uploaded file contents are never parsed as HTML.
function build(node, attrs, kids) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const el = (tag, attrs, ...kids) => build(document.createElement(tag), attrs, kids);
const sv = (tag, attrs, ...kids) => build(document.createElementNS(SVG, tag), attrs, kids);

function parseCSV(text) {
  const rows = [[""]];
  let quoted = false;
  text = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < text.length; i++) {
    const c = text[i], row = rows[rows.length - 1];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { row[row.length - 1] += '"'; i++; }
      else if (c === '"') quoted = false;
      else row[row.length - 1] += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") row.push("");
    else if (c === "\n") rows.push([""]);
    else row[row.length - 1] += c;
  }
  const [head, ...body] = rows.filter((r) => r.length > 1 || r[0] !== "");
  if (!head) return [];
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h.trim(), (r[i] ?? "").trim()])));
}

// Prefix values a spreadsheet would run as a formula.
const csvCell = (v) => {
  let s = String(v ?? "");
  if (typeof v === "string" && /^[=+\-@\t]/.test(s)) s = "'" + s;
  return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
};
const toCSV = (rows) => rows.length
  ? [Object.keys(rows[0]).map(csvCell).join(","), ...rows.map((r) => Object.values(r).map(csvCell).join(","))].join("\n")
  : "";

function download(name, text) {
  const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv" })), download: name });
  a.click();
  URL.revokeObjectURL(a.href);
}

function tooltip(node, text) {
  const show = (e) => {
    const t = $("#tip");
    t.textContent = text;
    t.style.display = "block";
    const r = node.getBoundingClientRect();
    t.style.left = Math.min((e.clientX ?? r.left) + 12, innerWidth - t.offsetWidth - 8) + "px";
    t.style.top = Math.max((e.clientY ?? r.top) - 40, 8) + "px";
  };
  const hide = () => { $("#tip").style.display = "none"; };
  node.addEventListener("pointermove", show);
  node.addEventListener("pointerleave", hide);
  node.addEventListener("focus", show);
  node.addEventListener("blur", hide);
  node.setAttribute("tabindex", "0");
  node.setAttribute("aria-label", text);
  return node;
}

async function loadData() {
  try {
    const r = await fetch("data.json");
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch (e) {
    $("main").prepend(el("p", { class: "error" },
      "The model file did not load. Reload the page. If you opened this from disk, serve the folder: python -m http.server -d docs"));
    throw e;
  }
}

const table = (head, rows) => el("div", { class: "scroll" }, el("table", {},
  el("thead", {}, el("tr", {}, head.map((h) => el("th", {}, h)))),
  el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));
