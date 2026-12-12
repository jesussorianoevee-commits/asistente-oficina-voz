const byId = (id) => document.getElementById(id);
const sessionForm = byId("session");
const commandForm = byId("command");
const microphone = byId("microphone");
const transcript = byId("transcript");
const retry = byId("retry");
const uploadButton = byId("upload-button");
const fileInput = byId("file-input");
const synthesis = window.speechSynthesis;
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const recognition = Recognition ? new Recognition() : null;
const files = new Map();

let session;
let pending;
let busy = false;
let handsFree = false;
let listening = false;
let speaking = false;
let voiceDetected = false;
let book;
let shownSheet;
let changed = new Set();
let autoMic = false;

const columnName = (n) => (n > 26 ? String.fromCharCode(64 + Math.floor((n - 1) / 26)) : "") +
  String.fromCharCode(65 + ((n - 1) % 26));
const columnNumber = (letters) => [...letters].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0);

function sheetStyles(name) {
  const styles = {};
  for (const { sheet, range, format } of book.formats || []) {
    if (sheet !== name) continue;
    const [start, end = start] = range.split(":").map((ref) => /^([A-Z]+)(\d+)$/.exec(ref));
    for (let c = columnNumber(start[1]); c <= columnNumber(end[1]); c++) {
      for (let r = Number(start[2]); r <= Number(end[2]); r++) {
        const ref = columnName(c) + r;
        styles[ref] = { ...styles[ref], [format === "bold" ? "bold" : "number"]: format };
      }
    }
  }
  return styles;
}

function drawBook() {
  byId("book").hidden = !book;
  const ref = byId("cell-ref");
  if (ref) ref.textContent = book ? book.active.cell : "A1";
  if (!book) return;
  byId("sheet-tabs").replaceChildren(...Object.keys(book.sheets).map((name) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.textContent = name;
    tab.setAttribute("aria-pressed", String(name === shownSheet));
    tab.addEventListener("click", () => { shownSheet = name; drawBook(); });
    return tab;
  }));
  const cells = book.sheets[shownSheet] || {};
  const formulas = book.formulas[shownSheet] || {};
  const styles = sheetStyles(shownSheet);
  let cols = 4, rows = 5;
  for (const ref of [...Object.keys(cells), book.active.sheet === shownSheet ? book.active.cell : "A1"]) {
    const [, letters, row] = /^([A-Z]+)(\d+)$/.exec(ref);
    cols = Math.max(cols, columnNumber(letters));
    rows = Math.max(rows, Number(row));
  }
  const head = document.createElement("tr");
  head.append(document.createElement("td"));
  for (let c = 1; c <= cols; c++) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = columnName(c);
    head.append(th);
  }
  const body = [head];
  for (let r = 1; r <= rows; r++) {
    const tr = document.createElement("tr");
    // Igual que en el Excel exportado: solo la fila de totales va en negritas.
    const totalRow = r > 1 && Object.entries(cells).some(([ref, v]) => ref.replace(/^[A-Z]+/, "") == r && /^total/i.test(String(v).trim()));
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = r;
    tr.append(th);
    for (let c = 1; c <= cols; c++) {
      const ref = columnName(c) + r;
      const td = document.createElement("td");
      const value = cells[ref];
      td.textContent = showValue(value, styles[ref]?.number);
      if (typeof value === "number") td.className = "num";
      if (styles[ref]?.bold || (totalRow && value != null)) td.classList.add("bold");
      if (formulas[ref]) td.title = formulas[ref];
      if (changed.has(`${shownSheet}!${ref}`)) td.classList.add("changed");
      if (book.active.sheet === shownSheet && book.active.cell === ref) td.classList.add("active");
      tr.append(td);
    }
    body.push(tr);
  }
  byId("grid").replaceChildren(...body);
  byId("charts").replaceChildren(...(book.charts || []).filter((c) => c.sheet === shownSheet)
    .map((spec) => drawChart(spec, cells)));
}

const CHART_NAMES = { bar: "de barras", line: "de líneas", pie: "circular" };
const COLORS = ["#145044", "#c2611a", "#4a78b5", "#8a5a9e", "#b0912a"];

function drawChart(spec, cells) {
  // Vista previa sencilla en SVG; el archivo de Excel lleva la gráfica real de openpyxl.
  const [start, end] = spec.data.split(":").map((ref) => /^([A-Z]+)(\d+)$/.exec(ref));
  const cols = [], rows = [];
  for (let c = columnNumber(start[1]); c <= columnNumber(end[1]); c++) cols.push(columnName(c));
  for (let r = Number(start[2]); r <= Number(end[2]); r++) rows.push(r);
  // Sin renglón de encabezados (el primero ya trae números): todos los renglones son datos.
  const header = !cols.slice(1).some((c) => typeof cells[c + rows[0]] === "number");
  const dataRows = header ? rows.slice(1) : rows;
  const labels = dataRows.map((r) => String(cells[cols[0] + r] ?? ""));
  const series = cols.slice(1).map((c) => ({
    name: header ? String(cells[c + rows[0]] ?? c) : c,
    values: dataRows.map((r) => (typeof cells[c + r] === "number" ? cells[c + r] : 0)),
  }));
  const W = 420, H = 220, pad = 30, ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H + 30}`);
  const el = (tag, attrs, text) => {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    svg.append(node);
  };
  const max = Math.max(1, ...series.flatMap((s) => s.values));
  if (spec.type === "pie") {
    const total = series[0].values.reduce((a, b) => a + Math.max(0, b), 0) || 1;
    let angle = -Math.PI / 2;
    series[0].values.forEach((v, i) => {
      const next = angle + (Math.max(0, v) / total) * 2 * Math.PI;
      const p = (a) => `${W / 2 + 90 * Math.cos(a)} ${H / 2 + 90 * Math.sin(a)}`;
      el("path", { d: `M${W / 2} ${H / 2} L${p(angle)} A90 90 0 ${next - angle > Math.PI ? 1 : 0} 1 ${p(next)} Z`, fill: COLORS[i % COLORS.length] });
      el("text", { x: W - 10, y: 20 + i * 18, "text-anchor": "end", fill: COLORS[i % COLORS.length] }, `${labels[i]}: ${v}`);
      angle = next;
    });
  } else {
    const step = (W - 2 * pad) / Math.max(1, labels.length);
    const y = (v) => H - pad - (v / max) * (H - 2 * pad);
    el("line", { x1: pad, y1: H - pad, x2: W - pad, y2: H - pad, stroke: "#60796d" });
    series.forEach((s, k) => {
      if (spec.type === "bar") {
        const w = (step * 0.7) / series.length;
        s.values.forEach((v, i) => el("rect", { x: pad + i * step + step * 0.15 + k * w, y: y(v), width: w, height: H - pad - y(v), fill: COLORS[k % COLORS.length] }));
      } else {
        el("polyline", { points: s.values.map((v, i) => `${pad + i * step + step / 2},${y(v)}`).join(" "), fill: "none", stroke: COLORS[k % COLORS.length], "stroke-width": 3 });
      }
    });
    labels.forEach((label, i) => el("text", { x: pad + i * step + step / 2, y: H - pad + 16, "text-anchor": "middle" }, label));
  }
  el("text", { x: W / 2, y: H + 22, "text-anchor": "middle", "font-weight": 650 },
    spec.title || `Gráfica ${CHART_NAMES[spec.type]}`);
  const figure = document.createElement("figure");
  figure.setAttribute("aria-label", `Gráfica ${CHART_NAMES[spec.type]} de ${spec.data}, en ${spec.anchor}`);
  figure.append(svg);
  return figure;
}

const NUMBER = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 2 });
function showValue(value, format) {
  if (typeof value !== "number") return value ?? "";
  if (format === "currency") return value.toLocaleString("es-MX", { style: "currency", currency: "MXN" });
  if (format === "percent") return value.toLocaleString("es-MX", { style: "percent", maximumFractionDigits: 1 });
  if (format === "number") return value.toLocaleString("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return NUMBER.format(value);
}

async function refreshBook(changes = []) {
  try {
    const reply = await fetch("/api/workbook", { credentials: "same-origin" });
    if (!reply.ok) return;
    book = await reply.json();
    // Tras subir o abrir un archivo la revisión cambia fuera de /api/commands: sin esto el siguiente comando da conflicto.
    if (session && Number.isSafeInteger(book.revision)) {
      session.revision = book.revision;
      showRevision();
    }
    changed = new Set(changes.map(({ sheet, cell }) => `${sheet}!${cell}`));
    // Muestra la hoja donde pasó algo: primero un cambio fuera del resumen, si no la celda activa.
    const focus = changes.find(({ sheet }) => sheet !== "Resumen") || changes[0] || book.active;
    if (focus?.sheet in book.sheets) shownSheet = focus.sheet;
    if (!(shownSheet in book.sheets)) shownSheet = Object.keys(book.sheets)[0];
    drawBook();
  } catch {
    // La vista es solo apoyo visual; la voz ya dio el resultado.
  }
}

function updateControls() {
  byId("controls").disabled = !session;
  uploadButton.disabled = !session || busy;
  byId("send").disabled = busy || Boolean(pending);
  byId("mode").disabled = busy;
  retry.hidden = !pending || busy;
  for (const control of sessionForm.elements) control.disabled = busy;
  microphone.setAttribute("aria-pressed", String(handsFree));
}

function showRevision() {
  const revision = byId("revision");
  revision.hidden = !session;
  revision.textContent = session ? `Revisión del libro: ${session.revision}` : "";
}

function listen() {
  if (!recognition || !handsFree || listening || speaking || busy || pending) return;
  try {
    voiceDetected = false;
    recognition.start();
    listening = true;
  } catch {
    stopVoice("El micrófono no se pudo iniciar. Puedes escribir tu solicitud.");
  }
}

function stopVoice(message) {
  handsFree = false;
  if (listening) recognition.abort();
  byId("voice-status").textContent = message;
  updateControls();
}

// Windows y Android no siempre respetan lang sin una voz elegida: se toma la de México o cualquier español.
// Las voces neuronales gratis del sistema suenan mucho más naturales: Edge trae «Microsoft Dalia/Jorge Online
// (Natural)», Chrome las «Google español», Android las de Google. Se ordenan de mejor a peor.
function spanishVoices() {
  const score = (v) => (/natural|neural|online/i.test(v.name) ? 4 : 0) + (/google/i.test(v.name) ? 2 : 0) +
    (/^es[-_]MX$/i.test(v.lang) ? 1 : 0) + (v.localService ? 0 : 0.5);
  return (synthesis?.getVoices() || []).filter((v) => /^es([-_]|$)/i.test(v.lang)).sort((a, b) => score(b) - score(a));
}

let voiceName = localStorage.getItem("oficina_voz") || "";
function spanishVoice() {
  const voices = spanishVoices();
  return voices.find((v) => v.name === voiceName) || voices[0] || null;
}

function nextVoice() {
  const voices = spanishVoices();
  if (voices.length < 2) return "Este navegador solo tiene una voz en español. En Edge hay voces más naturales.";
  const current = voices.indexOf(spanishVoice());
  const next = voices[(current + 1) % voices.length];
  voiceName = next.name;
  localStorage.setItem("oficina_voz", voiceName);
  return `Ahora hablo con la voz ${next.name.replace(/\(.*?\)|Microsoft|Google|Online|Natural|-.*$/gi, "").trim() || next.name}. ` +
    `Voz ${(current + 1) % voices.length + 1} de ${voices.length}.`;
}

const isAndroid = /Android/i.test(navigator.userAgent);
const MIC_BLOCKED = isAndroid
  ? "El micrófono está bloqueado. Toca el candado junto a la dirección, Permisos, Micrófono, Permitir. " +
    "Si sigue sin funcionar: Ajustes del teléfono, Apps, Chrome, Permisos, Micrófono."
  : "El micrófono está bloqueado. Haz clic en el candado junto a la dirección, Micrófono, Permitir, y recarga. " +
    "En Windows revisa también Configuración, Privacidad y seguridad, Micrófono, y deja activado el acceso para el navegador.";

let lastMessage = "";
let rate = 1;
function announce(message) {
  if (message) lastMessage = message;
  byId("status").textContent = message;
  if (!synthesis || !byId("narration").checked || !message) {
    listen();
    return;
  }
  speaking = true;
  if (listening) recognition.abort();
  const utterance = new SpeechSynthesisUtterance(message);
  utterance.lang = "es-MX";
  const voice = spanishVoice();
  if (voice) utterance.voice = voice;
  utterance.rate = rate;
  utterance.onend = utterance.onerror = () => {
    speaking = false;
    listen();
  };
  synthesis.speak(utterance);
}

function addArtifact(artifact) {
  if (!artifact?.download_url || !artifact.filename || !artifact.file_id) return;
  const url = new URL(artifact.download_url, location.origin);
  if (url.origin !== location.origin || !["http:", "https:"].includes(url.protocol)) return;
  const link = document.createElement("a");
  link.href = url.href;
  link.download = artifact.filename;
  link.textContent = `${artifact.filename} · revisión ${artifact.revision}`;
  const item = document.createElement("li");
  item.append(link);
  if (files.has(artifact.file_id)) files.get(artifact.file_id).link.parentElement.remove();
  files.set(artifact.file_id, { ...artifact, link });
  byId("artifacts").append(item);
}

function showResult(response) {
  session.revision = response.revision;
  showRevision();
  const { active, changes, results, artifacts, speech, status, question, error } = response;
  byId("active").textContent = active ? `Celda activa: ${active.sheet}, ${active.cell}` : "";
  const rows = [
    ...changes.map(({ sheet, cell, before, after, chart, sheet_change, format }) => format
      ? `${sheet}, ${format.range}: formato ${{ currency: "moneda", percent: "porcentaje", number: "número", bold: "negritas" }[format.format]}`
      : sheet_change
      ? `Hoja ${sheet} ${sheet_change === "added" ? "creada" : "quitada"}`
      : chart ? `${sheet}, ${cell}: gráfica ${CHART_NAMES[chart.type]} de ${chart.data}`
      : `${sheet}, ${cell}: ${before ?? "vacío"} → ${after ?? "vacío"}`),
    ...results.map(({ label, sheet, cell, value }) =>
      `${label}: ${value} (${sheet}, ${cell})`),
  ];
  byId("details").replaceChildren(...rows.map((row) => {
    const item = document.createElement("li");
    item.textContent = row;
    return item;
  }));
  artifacts.forEach(addArtifact);
  void refreshBook(changes);
  const message = status === "needs_clarification" ? question :
    status === "error" ? (speech || error?.message) : speech;
  const fallback = rows.join(". ") || "Solicitud procesada.";
  const available = artifacts.length
    ? ` Archivos disponibles: ${artifacts.map(({ filename }) => filename).join(", ")}.`
    : "";
  return (message || fallback) + available;
}

async function send() {
  busy = true;
  if (listening) recognition.abort();
  updateControls();
  byId("status").textContent = "Procesando solicitud.";
  let message;
  try {
    const reply = await fetch("/api/commands", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json; charset=utf-8" },
      body: JSON.stringify(pending),
    });
    const result = await reply.json();
    if (result?.schema_version !== 1 || result.request_id !== pending.request_id ||
        !Number.isSafeInteger(result.revision) || result.revision < 0 ||
        !["ok", "needs_clarification", "error"].includes(result.status) ||
        (!reply.ok && result.status !== "error") ||
        ![result.changes, result.results, result.artifacts].every(Array.isArray)) {
      throw new Error("Respuesta fuera del contrato");
    }
    message = showResult(result);
    pending = null;
    transcript.value = "";
  } catch {
    message = "No pude confirmar el resultado. Usa Reintentar solicitud para consultar la misma petición.";
  } finally {
    busy = false;
    updateControls();
    announce(message);
  }
}

// Lectura por voz para quien no ve la pantalla: se resuelve aquí, al instante y sin gastar el modelo.
const WORDS = { uno: 1, una: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10,
  once: 11, doce: 12, trece: 13, catorce: 14, quince: 15, dieciseis: 16, diecisiete: 17, dieciocho: 18, diecinueve: 19, veinte: 20 };
const HELP = "Puedes pedir trabajos como «Haz una tabla de ventas con Vendedor y Monto», «Suma la columna B» o «Exporta a Excel». " +
  "Para escuchar el libro di: «Dónde estoy», «Qué hojas hay», «Léeme la celda B3», «Léeme la fila 2», «Léeme la columna C», " +
  "«Léeme la tabla» o «Léeme la gráfica». También «Repite», «Más lento», «Más rápido», «Cambia la voz» y «Pausa el micrófono». " +
  "Para trabajar sobre un Excel que ya tienes di «Sube un archivo».";

function spoken(sheet, ref) {
  const value = book.sheets[sheet]?.[ref];
  if (value === undefined || value === null || value === "") return "vacía";
  if (typeof value !== "number") return String(value);
  const format = sheetStyles(sheet)[ref]?.number;
  if (format === "currency") return `${NUMBER.format(value)} pesos`;
  return showValue(value, format);
}

function extent(sheet) {
  let cols = 0, rows = 0;
  for (const ref of Object.keys(book.sheets[sheet] || {})) {
    const [, letters, row] = /^([A-Z]+)(\d+)$/.exec(ref);
    cols = Math.max(cols, columnNumber(letters));
    rows = Math.max(rows, Number(row));
  }
  return { cols, rows };
}

function readRow(sheet, r) {
  const { cols } = extent(sheet);
  const cells = book.sheets[sheet] || {};
  const parts = [];
  for (let c = 1; c <= cols; c++) {
    const ref = columnName(c) + r;
    if (cells[ref] === undefined || cells[ref] === null || cells[ref] === "") continue;
    // En un Word subido cada fila es un párrafo: la fila 1 no es título.
    const title = r > 1 && sheet !== "Documento" ? cells[columnName(c) + 1] : undefined;
    parts.push(title !== undefined && typeof title === "string" ? `${title}: ${spoken(sheet, ref)}` : spoken(sheet, ref));
  }
  return parts.length ? `Fila ${r}: ${parts.join(", ").replace(/[.]$/, "")}.` : `La fila ${r} está vacía.`;
}

function readAloud(text) {
  const plain = text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[¿?¡!.,]/g, " ")
    .replace(/\s+/g, " ").trim();
  const number = (word) => (/^\d+$/.test(word) ? Number(word) : WORDS[word]);
  if (/^(repite|repitelo|repitemelo|otra vez|que dijiste)$/.test(plain)) return lastMessage || "Todavía no he dicho nada.";
  if (/^(ayuda|que puedo decir|que puedo hacer)$/.test(plain)) return HELP;
  if (/^(cambia|cambiar|otra) (la )?voz$|^cambia de voz$/.test(plain)) return nextVoice();
  if (/^(mas lento|habla mas lento)$/.test(plain)) { rate = Math.max(0.6, rate - 0.2); return "Hablo más lento."; }
  if (/^(mas rapido|habla mas rapido)$/.test(plain)) { rate = Math.min(1.8, rate + 0.2); return "Hablo más rápido."; }
  if (!/^(donde estoy|que hojas hay|cuantas hojas hay|lee|leeme|leme|dime|que hay)\b/.test(plain)) return null;
  if (!book) return "Primero inicia una sesión.";
  // "... de la hoja Resumen" / "... en Resumen": si no, la hoja que se está mostrando.
  const names = Object.keys(book.sheets);
  const flat = (t) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f\s]/g, "");
  const sheet = names.find((name) => flat(plain).includes(flat(name))) || shownSheet || book.active.sheet;
  if (/^(que hojas hay|cuantas hojas hay)$/.test(plain)) {
    return `El libro tiene ${names.length} ${names.length === 1 ? "hoja" : "hojas"}: ${names.join(", ")}.`;
  }
  if (plain === "donde estoy") {
    const { sheet: at, cell } = book.active;
    return `Estás en la hoja ${at}, celda ${cell}, que tiene ${spoken(at, cell)}.`;
  }
  let match = /\bcelda ([a-z]{1,2}) ?(\d+|[a-z]+)\b/.exec(plain);
  if (match && number(match[2])) {
    const ref = match[1].toUpperCase() + number(match[2]);
    const formula = book.formulas[sheet]?.[ref];
    return `${sheet}, ${ref}: ${spoken(sheet, ref)}.` + (formula ? ` Es la fórmula ${formula}.` : "");
  }
  match = /\b(fila|renglon) (\d+|[a-z]+)\b/.exec(plain);
  if (match && number(match[2])) return readRow(sheet, number(match[2]));
  match = /\bcolumna (?:de |del )?(?:la |el |los |las )?(.+)$/.exec(plain);
  if (match) {
    // Por título ("columna de ventas") o por letra ("columna C").
    const { cols } = extent(sheet);
    let letters = null;
    for (let c = 1; c <= cols && !letters; c++) {
      const title = book.sheets[sheet]?.[columnName(c) + 1];
      if (typeof title === "string" && flat(match[1]).startsWith(flat(title))) letters = columnName(c);
    }
    letters ||= /^([a-z]{1,2})\b/.test(match[1]) ? /^([a-z]{1,2})\b/.exec(match[1])[1].toUpperCase() : null;
    if (!letters) return null;
    const { rows } = extent(sheet);
    const values = [];
    for (let r = 1; r <= rows; r++) {
      const v = book.sheets[sheet]?.[letters + r];
      if (v !== undefined && v !== null && v !== "") values.push(spoken(sheet, letters + r));
    }
    return values.length ? `Columna ${letters} de ${sheet}: ${values.join(", ")}.` : `La columna ${letters} está vacía.`;
  }
  if (/\b(grafica|graficas)\b/.test(plain)) {
    const charts = book.charts.filter((chart) => chart.sheet === sheet);
    if (!charts.length) return `La hoja ${sheet} no tiene gráficas.`;
    return charts.map((chart) => {
      const [start, end] = chart.data.split(":").map((ref) => /^([A-Z]+)(\d+)$/.exec(ref));
      const parts = [];
      for (let r = Number(start[2]); r <= Number(end[2]); r++) {
        const label = book.sheets[sheet]?.[start[1] + r];
        const value = book.sheets[sheet]?.[end[1] + r];
        if (typeof value === "number") parts.push(`${label ?? `fila ${r}`}: ${spoken(sheet, end[1] + r)}`);
      }
      return `Gráfica ${CHART_NAMES[chart.type]}${chart.title ? `, ${chart.title}` : ""}. ${parts.join(", ")}.`;
    }).join(" ");
  }
  if (/^(lee|leeme|leme)\b/.test(plain) && /\b(tabla|hoja|todo)\b/.test(plain)) {
    const { rows } = extent(sheet);
    if (!rows) return `La hoja ${sheet} está vacía.`;
    const limit = Math.min(rows, 15);
    const lines = [];
    for (let r = 1; r <= limit; r++) lines.push(readRow(sheet, r));
    return `Hoja ${sheet}, ${rows} ${rows === 1 ? "fila" : "filas"}. ` + lines.join(" ") +
      (rows > limit ? ` Hay ${rows - limit} filas más; pide una fila para escucharla.` : "");
  }
  return null;
}

// Distancia de edición entre dos palabras, para aceptar lo que el
// reconocimiento de voz oye mal (p. ej. "archibo" por "archivo").
function distancia(a, b) {
  const prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let diag = prev[0];
    prev[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = prev[j];
      prev[j] = Math.min(prev[j] + 1, prev[j - 1] + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1));
      diag = tmp;
    }
  }
  return prev[b.length];
}

function submit(value) {
  if (!session || busy || pending || !value.trim()) return;
  const mode = byId("mode").value;
  const reading = mode === "command" ? readAloud(value) : null;
  if (reading) {
    transcript.value = "";
    announce(reading);
    return;
  }
  // Subir un archivo se resuelve aquí: el diálogo del sistema lo abre el
  // navegador, sin gastar el modelo. La voz no puede abrir el diálogo por
  // sí sola (el navegador exige un gesto del usuario), así que se enfoca
  // el botón y se intenta abrirlo: si el comando vino por teclado se abre
  // directo; si vino por voz, la persona pulsa Enter en el botón.
  const plain = value.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[¿?¡!.,]/g, " ")
    .replace(/\s+/g, " ").trim();
  // "Sube un archivo" con errores de voz: el sustantivo se acepta si se
  // parece a "archivo" o "documento" (p. ej. "archibo", "documeto").
  const subir = /^(sube|subir|carga|cargar) (?:un |el )?([a-z]+)$/.exec(plain);
  if (mode === "command" && subir && (distancia(subir[2], "archivo") <= 2 || distancia(subir[2], "documento") <= 2)) {
    transcript.value = "";
    uploadButton.focus();
    fileInput.click();
    announce("Elige el archivo de Excel o de Word. Si el diálogo no se abrió, pulsa Enter en Subir archivo.");
    return;
  }
  if (mode === "command" && /^(mis archivos|archivos guardados)$/.test(plain)) {
    transcript.value = "";
    void myFiles();
    return;
  }
  const opened = mode === "command" && /^abre (?:mi )?archivo (\d+)$/.exec(plain);
  if (opened) {
    transcript.value = "";
    void openMyFile(Number(opened[1]));
    return;
  }
  const download = /^descarga(?:r)? (?:el )?(?:último )?(excel|word)[.!]?$/i.exec(value.trim());
  if (mode === "command" && download) {
    const format = download[1].toLowerCase() === "excel" ? "xlsx" : "docx";
    const latest = [...files.values()].reverse().find((file) => file.format === format);
    if (latest) latest.link.click();
    transcript.value = "";
    announce(latest
      ? `Descarga solicitada para ${latest.filename}, revisión ${latest.revision}.`
      : "Primero solicita la exportación del archivo.");
    return;
  }
  pending = {
    schema_version: 1,
    request_id: crypto.randomUUID(),
    session_id: session.id,
    expected_revision: session.revision,
    mode,
    transcript: value,
  };
  void send();
}

let myList = [];
async function myFiles() {
  let message;
  try {
    const reply = await fetch("/api/account/files", { credentials: "same-origin" });
    myList = reply.ok ? (await reply.json()).files : [];
    message = myList.length
      ? `Tienes ${myList.length} ${myList.length === 1 ? "archivo guardado" : "archivos guardados"}: ` +
        myList.map((f, i) => `${i + 1}, ${f.filename}`).join("; ") + ". Di «abre archivo» y el número."
      : "Todavía no tienes archivos guardados. Exporta uno y quedará aquí.";
  } catch {
    message = "No pude consultar tus archivos.";
  }
  announce(message);
}

async function openMyFile(number) {
  const file = myList[number - 1];
  if (!file) {
    announce("Primero di «mis archivos» y elige un número de la lista.");
    return;
  }
  if (!/\.(xlsx|docx)$/i.test(file.filename)) {
    announce("Ese archivo no lo puedo abrir aquí. Puedes descargarlo.");
    return;
  }
  busy = true;
  updateControls();
  let message;
  try {
    const reply = await fetch(`/api/account/files/${file.id}/open`, { method: "POST", credentials: "same-origin" });
    const body = await reply.json().catch(() => null);
    if (reply.ok) {
      message = body.speech;
      await refreshBook();
    } else {
      message = body?.error?.message || "No pude abrir ese archivo.";
    }
  } catch {
    message = "No pude abrir ese archivo.";
  } finally {
    busy = false;
    updateControls();
    announce(message);
  }
}

sessionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const demo = event.submitter?.value !== "blank";
  if (busy) return;
  busy = true;
  if (recognition) stopVoice("Micrófono pausado.");
  session = null;
  pending = null;
  files.clear();
  transcript.value = "";
  byId("mode").value = "command";
  for (const id of ["active", "details", "artifacts"]) byId(id).replaceChildren();
  book = null;
  drawBook();
  showRevision();
  updateControls();
  byId("status").textContent = "Abriendo la sesión con datos de ejemplo.";
  let message;
  try {
    const reply = await fetch("/api/sessions", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json; charset=utf-8" },
      body: JSON.stringify({ demo }),
    });
    if (!reply.ok) throw new Error("No se pudo iniciar la sesión");
    const { schema_version, session_id, revision } = await reply.json();
    if (schema_version !== 1 || typeof session_id !== "string" || !session_id.trim() ||
        !Number.isSafeInteger(revision) || revision < 0) {
      throw new Error("Respuesta de sesión inválida");
    }
    session = { id: session_id, revision };
    message = demo
      ? `Demo de ventas abierta, con las hojas Ventas y Presupuesto. Revisión ${revision}.`
      : "Hoja en blanco lista. Estás en Hoja1, celda A1. Dicta tu tabla.";
    void refreshBook();
  } catch {
    message = "No se pudo iniciar la sesión. Inténtalo de nuevo.";
  } finally {
    busy = false;
    showRevision();
    if (autoMic && session) handsFree = Boolean(recognition);
    autoMic = false;
    updateControls();
    announce(message);
    const target = session ? (recognition ? microphone : transcript) : byId("start-session");
    target.focus();
  }
});

commandForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submit(transcript.value);
});
retry.addEventListener("click", () => {
  if (pending && !busy) void send();
});

uploadButton.addEventListener("click", () => {
  if (!session || busy) return;
  fileInput.click();
});

fileInput.addEventListener("change", async () => {
  const file = fileInput.files?.[0];
  fileInput.value = "";
  if (!file) return;
  if (!session) {
    announce("Primero inicia una sesión para subir un archivo.");
    return;
  }
  if (!/\.(xlsx|docx)$/i.test(file.name)) {
    announce("Solo puedo abrir archivos de Excel o de Word, con extensión xlsx o docx.");
    return;
  }
  busy = true;
  updateControls();
  byId("status").textContent = `Subiendo ${file.name}.`;
  let message;
  try {
    const form = new FormData();
    form.append("file", file);
    const reply = await fetch("/api/upload", {
      method: "POST",
      credentials: "same-origin",
      body: form,
    });
    if (reply.status === 404) {
      message = "La subida todavía no está lista en el servidor.";
    } else if (!reply.ok) {
      const error = await reply.json().catch(() => null);
      message = error?.error?.message || "No se pudo subir el archivo. Inténtalo de nuevo.";
    } else {
      const summary = await reply.json();
      const sheets = Array.isArray(summary.sheets) ? summary.sheets : [];
      const rows = Number.isSafeInteger(summary.rows) ? summary.rows : null;
      message = summary.speech || `Subí ${summary.filename || file.name}` +
        (sheets.length ? `: ${sheets.length} ${sheets.length === 1 ? "hoja" : "hojas"} (${sheets.join(", ")})` : "") +
        (rows !== null ? `, ${rows} filas` : "") +
        ". Ya puedes pedir que te lo lea o editarlo por voz.";
      await refreshBook();
    }
  } catch {
    message = "No se pudo subir el archivo. Inténtalo de nuevo.";
  } finally {
    busy = false;
    updateControls();
    announce(message);
  }
});

if (recognition) {
  recognition.lang = "es-MX";
  recognition.onstart = () => {
    byId("voice-status").textContent = "Escuchando.";
  };
  recognition.onresult = (event) => {
    if (welcomeOpen) {
      voiceDetected = true;
      answerWelcome(event.results[event.resultIndex][0].transcript);
      return;
    }
    if (!handsFree || busy || pending) return;
    voiceDetected = true;
    transcript.value = event.results[event.resultIndex][0].transcript;
    if (byId("mode").value === "command" && /^pausa(?:r)? (?:el )?micrófono[.!]?$/i.test(transcript.value.trim())) {
      transcript.value = "";
      stopVoice("Micrófono pausado.");
      announce("Micrófono pausado.");
      return;
    }
    submit(transcript.value);
  };
  recognition.onerror = ({ error }) => {
    if (error === "aborted" || error === "no-speech") return;
    if (error === "not-allowed" || error === "service-not-allowed") {
      stopVoice(MIC_BLOCKED);
      announce(MIC_BLOCKED);  // la voz sí funciona aunque el micrófono no
      return;
    }
    stopVoice(error === "network"
      ? "El reconocimiento de voz necesita internet. Revisa la conexión o escribe tu solicitud."
      : "No se pudo usar el micrófono. Revisa permisos y conexión o escribe tu solicitud.");
  };
  recognition.onend = () => {
    listening = false;
    if (!handsFree) return;
    if (busy || speaking || pending) {
      byId("voice-status").textContent = "Micrófono en pausa mientras se procesa la solicitud.";
    } else if (!voiceDetected) {
      stopVoice("No detecté voz. Activa el micrófono para intentarlo de nuevo.");
    } else {
      listen();
    }
  };
  microphone.addEventListener("click", () => {
    if (handsFree) {
      stopVoice("Micrófono pausado.");
      return;
    }
    handsFree = true;
    updateControls();
    listen();
  });
} else {
  microphone.disabled = true;
  byId("voice-status").textContent = "El reconocimiento de voz no está disponible en este navegador. Usa Chrome o Edge en Windows, o Chrome en Android. Puedes escribir tu solicitud.";
}

if (!synthesis) byId("narration").disabled = true;

// --- Cuenta gratuita sin registro y saludo inicial -------------------------
const welcome = byId("welcome");
const WELCOME = "Bienvenido a Oficina por voz. Es gratis y no necesitas registrarte. " +
  "¿Tienes alguna discapacidad visual? Responde sí o no en voz alta, o elige un botón.";
let welcomeOpen = false;
let accountMode = null;
const plainText = (text) => text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[¿?¡!.,]/g, " ")
  .replace(/\s+/g, " ").trim();

function openWelcome() {
  welcomeOpen = true;
  welcome.hidden = false;
  byId("welcome-visual").focus();
  handsFree = Boolean(recognition);
  if (synthesis) byId("narration").checked = true;
  announce(WELCOME);
}

function answerWelcome(text) {
  const said = plainText(text);
  if (/no veo|ciego|ciega|debil visual|baja vision|discapacidad visual|^si\b|^claro|tengo/.test(said) && !/^no tengo/.test(said)) {
    chooseMode("visual");
  } else if (/^no\b|solo|comando|^voz/.test(said)) {
    chooseMode("voz");
  } else {
    announce("No te entendí. Di sí si tienes discapacidad visual, o no si solo quieres usar comandos de voz.");
  }
}

async function chooseMode(mode) {
  if (!welcomeOpen) return;
  welcomeOpen = false;
  welcome.hidden = true;
  if (recognition) stopVoice("Micrófono pausado.");
  if (synthesis) synthesis.cancel();
  accountMode = mode;
  fetch("/api/account", {
    method: "PUT", credentials: "same-origin",
    headers: { "Content-Type": "application/json; charset=utf-8" }, body: JSON.stringify({ mode }),
  }).catch(() => {});
  applyMode(mode);
  if (!session) {
    autoMic = true;
    sessionForm.requestSubmit(byId("start-blank"));
  }
}

function applyMode(mode) {
  // visual: todo se lee en voz alta; voz: la persona ve la pantalla, solo se lee lo que ella pide.
  byId("narration").checked = mode === "visual" && Boolean(synthesis);
}

async function enterAccount() {
  try {
    const reply = await fetch("/api/account", { method: "POST", credentials: "same-origin" });
    if (!reply.ok) throw new Error();
    const { mode } = await reply.json();
    accountMode = mode;
    if (mode) {
      applyMode(mode);
      byId("status").textContent = "Bienvenido de nuevo. Elige la demo o una hoja en blanco, o di «mis archivos» después de iniciar.";
    } else {
      openWelcome();
    }
  } catch {
    byId("status").textContent = "No se pudo abrir tu cuenta. Puedes usar la aplicación sin ella.";
  }
}

byId("welcome-visual").addEventListener("click", () => chooseMode("visual"));
byId("welcome-voz").addEventListener("click", () => chooseMode("voz"));
byId("change-mode").addEventListener("click", openWelcome);
// Los navegadores no dejan hablar sin un gesto: el primer toque o tecla repite el saludo.
if (synthesis) {
  const retrySpeech = () => {
    if (welcomeOpen && !synthesis.speaking && !listening) announce(WELCOME);
  };
  addEventListener("pointerdown", retrySpeech, { once: true });
  addEventListener("keydown", retrySpeech, { once: true });
}
void enterAccount();

// Escape calla la lectura en curso (el micrófono vuelve a escuchar).
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && synthesis?.speaking) synthesis.cancel();
});

// --- App instalable (Windows y Android) --------------------------------------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
let installPrompt = null;
const installButton = byId("install-app");
addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  installPrompt = event;
  installButton.hidden = false;
});
installButton.addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  const { outcome } = await installPrompt.userChoice;
  installPrompt = null;
  installButton.hidden = true;
  announce(outcome === "accepted" ? "Listo. La app quedó instalada; la encuentras en el menú de inicio o en tus apps." : "No se instaló. Puedes seguir usándola aquí.");
});
addEventListener("appinstalled", () => { installButton.hidden = true; });
