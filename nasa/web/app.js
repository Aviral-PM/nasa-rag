"use strict";
const el = id => document.getElementById(id);
const docs = new Map();
const question = el("q");
const form = document.querySelector("form");
const reader = el("reader");
let current, requestId = 0, pageId = 0;

function theme(name) {
  document.documentElement.dataset.theme = name;
  el("theme").textContent = name === "dark" ? "Light" : "Dark";
}
theme(localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
el("theme").onclick = () => {
  theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  localStorage.setItem("theme", document.documentElement.dataset.theme);
};

async function getPage(id, n, target, active) {
  const response = await fetch("/api/page/" + id + "/" + n);
  if (!response.ok) throw Error("Page unavailable");
  const pixels = new Uint8ClampedArray(await response.arrayBuffer());
  if (!active()) return;
  target.width = Number(response.headers.get("Width"));
  target.height = Number(response.headers.get("Height"));
  target.getContext("2d").putImageData(new ImageData(pixels, target.width, target.height), 0, 0);
  target.hidden = false;
}

function setZoom(large) {
  const sheet = document.querySelector(".sheet");
  sheet.classList.toggle("large", large);
  sheet.scrollLeft = 0;
  el("zoom").textContent = large ? "Fit page" : "Zoom in";
}
el("zoom").onclick = () => setZoom(!document.querySelector(".sheet").classList.contains("large"));

async function openPage(doc, n) {
  setZoom(false);
  const token = ++pageId;
  current = {doc, n};
  el("paper").textContent = doc.title;
  el("number").textContent = "Page " + n + " of " + doc.pages;
  el("prev").disabled = n <= 1;
  el("next").disabled = n >= doc.pages;
  el("original").href = doc.url + "#page=" + n;
  el("page").hidden = true;
  el("problem").textContent = "Opening page…";
  if (!reader.open) reader.showModal();
  reader.scrollTo(0, 0);
  try {
    await getPage(doc.id, n, el("page"), () => token === pageId);
    if (token === pageId) el("problem").textContent = "";
  } catch {
    if (token === pageId) el("problem").textContent = "Preview unavailable. Open the NASA PDF below.";
  }
}
el("prev").onclick = () => openPage(current.doc, current.n - 1);
el("next").onclick = () => openPage(current.doc, current.n + 1);
document.querySelectorAll(".close").forEach(b => b.onclick = () => b.closest("dialog").close());

function list() {
  const filter = el("filter").value.toLowerCase().trim();
  const books = el("books");
  books.replaceChildren();
  for (const doc of docs.values()) {
    if (![doc.title, doc.query, doc.id].join(" ").toLowerCase().includes(filter)) continue;
    const row = document.createElement("button");
    row.textContent = doc.title;
    const meta = document.createElement("span");
    meta.className = "mono";
    meta.textContent = doc.id + " · " + doc.pages + (doc.pages === 1 ? " page" : " pages") + " · Quality " + doc.quality.toFixed(2);
    row.append(meta);
    row.onclick = () => openPage(doc, 1);
    books.append(row);
  }
  if (!books.children.length) books.textContent = "No matching reports.";
}
el("browse").onclick = () => {
  el("filter").value = "";
  list();
  el("library").showModal();
  el("filter").focus();
};
el("filter").oninput = list;

function display(result, token) {
  const cite = result.citation;
  if (!cite) {
    el("status").textContent = "I couldn’t find enough evidence in these reports to answer.";
    el("examples").hidden = false;
    return;
  }
  const doc = docs.get(cite.report);
  el("status").textContent = "";
  el("quote").textContent = result.answer;
  el("title").textContent = doc.title;
  el("source").textContent = "NTRS " + doc.id + " · PDF page " + cite.page;
  el("pdf").href = cite.url;
  el("copy").textContent = "Copy citation";
  el("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText([doc.title, el("source").textContent, cite.url].join("\n"));
      el("copy").textContent = "Copied";
    } catch { el("copy").textContent = "Copy blocked"; }
  };
  el("view").textContent = "View page " + cite.page;
  el("view").onclick = el("preview").onclick = () => openPage(doc, cite.page);
  el("preview").hidden = true;
  el("result").hidden = false;
  getPage(doc.id, cite.page, el("thumb"), () => token === requestId)
    .then(() => { if (token === requestId) el("preview").hidden = false; })
    .catch(() => { if (token === requestId) el("preview").hidden = true; });
}

question.oninput = () => {
  ++requestId;
  el("result").hidden = true;
  el("examples").hidden = false;
  el("status").textContent = "";
  el("submit").disabled = !docs.size;
};
question.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    if (!el("submit").disabled) form.requestSubmit();
  }
};
document.querySelectorAll("#examples button").forEach(b => b.onclick = () => {
  question.value = b.textContent;
  if (docs.size) form.requestSubmit();
  question.focus();
});
form.onsubmit = async e => {
  e.preventDefault();
  const token = ++requestId;
  el("result").hidden = el("examples").hidden = true;
  el("submit").disabled = true;
  el("status").textContent = "Searching reports…";
  try {
    const response = await fetch("/api/search", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question:question.value})});
    const result = await response.json();
    if (token !== requestId) return;
    if (!response.ok) throw Error(result.error);
    display(result, token);
  } catch {
    if (token === requestId) el("status").textContent = question.value.trim() ?
      "Search failed. Check the local server and try again." : "Enter a question.";
  } finally {
    if (token === requestId) el("submit").disabled = false;
  }
};

el("browse").disabled = true;
fetch("/api/reports").then(r => r.json()).then(items => {
  for (const doc of items) docs.set(doc.id, doc);
  el("summary").textContent = "Search " + docs.size + " reports on Mars helicopters, Orion, the X-57 and lunar dust.";
  el("browse").disabled = el("submit").disabled = false;
}).catch(() => { el("summary").textContent = "Library unavailable. Check the local server and reload."; });
