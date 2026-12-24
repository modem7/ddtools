"use strict";

const THEME_KEY = "ddsheets:theme";

// The page's side of ddtools.webapp. A sheet is read again for each workbook, so no
// Python object has to live between calls.
const BRIDGE = `
import json
import tempfile
from datetime import date
from io import BytesIO
from pathlib import Path

from ddtools import webapp
from ddtools.sheetpdf import NotASheet, read_sheet


def add(data, name):
    try:
        return json.dumps({"sheet": webapp.summary(data.to_bytes(), name)})
    except NotASheet as error:
        return json.dumps({"error": str(error)})


def build(files, index, options):
    sheets = [read_sheet(BytesIO(f.data.to_bytes()), f.name) for f in files]
    with tempfile.TemporaryDirectory() as folder:
        out = webapp.workbook_pdf(sheets, index, json.loads(options), date.today(), Path(folder))
        return out.name, out.read_bytes()
`;

const $ = (selector) => document.querySelector(selector);
const sheets = []; // {name: file name, data: Uint8Array, sheet: what summary() gave}
let python = null;
let busy = false;

function say(text) {
  $("#status").textContent = text;
}

// Text from a sheet or a file name only ever goes in with textContent.
function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function showError(message) {
  let list = $("#errors ul");
  if (!list) list = $("#errors").appendChild(element("ul"));
  list.append(element("li", message));
}

// ---------- loading ----------

function addScript(src) {
  return new Promise((resolve, reject) => {
    const script = element("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = () => reject(new Error(`could not load ${src}`));
    document.head.append(script);
  });
}

async function fetchFile(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response;
}

async function load() {
  await addScript("pyodide/pyodide.js");
  const base = new URL("pyodide/", location.href).href;
  const pyodide = await loadPyodide({ indexURL: base });
  const wheels = await (await fetchFile("pyodide/wheels.json")).json();
  // By URL, so no dependency check: Pyodide's pillow is older than reportlab asks for.
  await pyodide.loadPackage(wheels.map((name) => base + name));
  pyodide.unpackArchive(await (await fetchFile("ddtools.zip")).arrayBuffer(), "zip");
  // loadPackage only logs a failure; these imports raise it.
  pyodide.runPython(BRIDGE);
  python = { add: pyodide.globals.get("add"), build: pyodide.globals.get("build") };
}

// ---------- the list ----------

function describe({ species, classes, level }) {
  return [species, classes, `level ${level}`].filter(Boolean).join(", ");
}

function render() {
  const rows = [];
  const downloads = [];
  for (const item of sheets) {
    const row = element("li");
    const text = element("div");
    text.append(element("strong", item.sheet.name), element("span", describe(item.sheet)));
    const remove = element("button", "Remove");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove ${item.sheet.name}`);
    remove.addEventListener("click", () => removeSheet(item));
    row.append(text, remove);
    rows.push(row);

    const button = element("button", `Download workbook for ${item.sheet.name}`);
    button.type = "button";
    button.className = "primary";
    button.disabled = busy;
    button.addEventListener("click", () => download(item));
    downloads.push(button);
  }
  $("#sheets").replaceChildren(...rows);
  $("#downloads").replaceChildren(...downloads);
  $("#no-downloads").hidden = sheets.length > 0;
}

function removeSheet(item) {
  const index = sheets.indexOf(item);
  sheets.splice(index, 1);
  render();
  say(`${item.sheet.name} removed.`);
  const buttons = document.querySelectorAll("#sheets button");
  (buttons[Math.min(index, buttons.length - 1)] || $("#files")).focus();
}

async function addFiles(files) {
  $("#errors").replaceChildren();
  let added = 0;
  for (const file of files) {
    say(`Reading ${file.name}…`);
    try {
      const data = new Uint8Array(await file.arrayBuffer());
      const result = JSON.parse(python.add(data, file.name));
      if (result.error) {
        showError(result.error);
      } else {
        sheets.push({ name: file.name, data, sheet: result.sheet });
        added += 1;
        render();
      }
    } catch (error) {
      console.warn(error);
      showError(`${file.name}: this file could not be read.`);
    }
  }
  say(added === 1 ? "1 sheet added." : `${added} sheets added.`);
}

// ---------- the workbook ----------

function save(name, bytes) {
  const url = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  const link = element("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

async function download(item) {
  if (busy) return;
  busy = true;
  const buttons = () => document.querySelectorAll("#downloads button");
  for (const button of buttons()) button.disabled = true;
  $("#errors").replaceChildren();
  say(`Building the workbook for ${item.sheet.name}…`);
  // Building holds up the page, so let the message show first.
  await new Promise((resolve) => setTimeout(resolve, 50));
  try {
    const index = sheets.indexOf(item);
    if (index < 0) return;
    const options = {};
    for (const id of ["campaign_line", "not_allowed", "battlefield"]) options[id] = $(`#${id}`).value;
    const result = python.build(sheets, index, JSON.stringify(options));
    const [name, bytes] = result.toJs();
    result.destroy();
    save(name, bytes);
    say(`${name} downloaded.`);
  } catch (error) {
    console.error(error);
    say("");
    showError(`The workbook for ${item.sheet.name} could not be built.`);
  } finally {
    busy = false;
    for (const button of buttons()) button.disabled = false;
  }
}

// ---------- adding files ----------

const ready = load().then(() => {
  say("Ready.");
  document.body.dataset.ready = "true";
});
ready.catch((error) => {
  console.error(error);
  say("The page could not load. Check your connection and reload.");
});

// Files chosen before the page is ready wait for it, and batches are read in turn.
let queue = ready;
function queueFiles(files) {
  if (files.length) queue = queue.then(() => addFiles(files));
}

$("#files").addEventListener("change", (event) => {
  queueFiles([...event.target.files]);
  event.target.value = ""; // so the same file can be chosen again
});

// Anywhere on the page, so that a near miss does not open the PDF in place of the page.
const holdsFiles = (event) => event.dataTransfer && event.dataTransfer.types.includes("Files");
document.addEventListener("dragover", (event) => {
  if (!holdsFiles(event)) return;
  event.preventDefault();
  $("#drop").classList.add("over");
});
document.addEventListener("dragleave", (event) => {
  if (!event.relatedTarget) $("#drop").classList.remove("over");
});
document.addEventListener("drop", (event) => {
  if (!holdsFiles(event)) return;
  event.preventDefault();
  $("#drop").classList.remove("over");
  queueFiles([...event.dataTransfer.files]);
});

// ---------- theme ----------

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("#theme").textContent = theme === "light" ? "Dark theme" : "Light theme";
}

$("#theme").addEventListener("click", () => {
  const theme = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  setTheme(theme);
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    /* storage is blocked */
  }
});

let stored = null;
try {
  stored = localStorage.getItem(THEME_KEY);
} catch {
  /* storage is blocked */
}
setTheme(stored === "light" ? "light" : "dark");
