import { plainText, reader } from "./lectura.js";
import { filePicker } from "./archivos.js";
import { chosenVoice, createSpeaker, money, natural, rates, sample, spanishVoices, standardRate, voiceLabel } from "./voz.js";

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
let selecting = false, clarifying = false, dictatingAfterMove = false, autoDownload;
let tableParts = null;
const styleCache = new Map();

const columnName = (n) => (n > 26 ? String.fromCharCode(64 + Math.floor((n - 1) / 26)) : "") +
  String.fromCharCode(65 + ((n - 1) % 26));
const columnNumber = (letters) => [...letters].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0);

function sheetStyles(name) {
  if (styleCache.has(name)) return styleCache.get(name);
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
  styleCache.set(name, styles);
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
    tab.addEventListener("click", () => { reading.reset(); shownSheet = name; drawBook(); });
    return tab;
  }));
  const cells = book.sheets[shownSheet] || {};
  const formulas = book.formulas[shownSheet] || {};
  const styles = sheetStyles(shownSheet);
  const paragraph = book.kind === "word" && shownSheet === "Documento";
  byId("grid").classList.toggle("paragraphs", paragraph);
  byId("grid").setAttribute("aria-label", paragraph ? "Párrafos del documento" : shownSheet);
  let cols = paragraph ? 1 : 4, rows = paragraph ? 1 : 5;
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
    th.textContent = paragraph ? "Texto del párrafo" : columnName(c);
    head.append(th);
  }
  const body = [head];
  const totals = new Set(Object.entries(cells).filter(([, value]) => /^total/i.test(String(value).trim()))
    .map(([ref]) => Number(ref.replace(/^[A-Z]+/, ""))));
  for (let r = 1; r <= rows; r++) {
    const tr = document.createElement("tr");
    // Igual que en el Excel exportado: solo la fila de totales va en negritas.
    const totalRow = r > 1 && totals.has(r);
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = r;
    tr.append(th);
    for (let c = 1; c <= cols; c++) {
      const ref = columnName(c) + r;
      const td = document.createElement("td");
      td.dataset.ref = ref;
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
    .map(drawChart));
}

const CHART_NAMES = { bar: "de barras", line: "de líneas", pie: "circular" };
const COLORS = ["#145044", "#c2611a", "#4a78b5", "#8a5a9e", "#b0912a"];

function chartData(spec) {
  const cells = book.sheets[spec.sheet];
  const [start, end] = spec.data.split(":").map(ref => /^([A-Z]+)(\d+)$/.exec(ref));
  const cols = [], rows = [];
  for (let c = columnNumber(start[1]); c <= columnNumber(end[1]); c++) cols.push(columnName(c));
  for (let r = Number(start[2]); r <= Number(end[2]); r++) rows.push(r);
  const header = !cols.slice(1).some(c => typeof cells[c + rows[0]] === "number");
  const dataRows = header ? rows.slice(1) : rows;
  const labels = dataRows.map(r => String(cells[cols[0] + r] ?? `Fila ${r}`));
  const series = cols.slice(1).map(c => ({
    name: header ? String(cells[c + rows[0]] ?? c) : c,
    refs: dataRows.map(r => c + r),
    values: dataRows.map(r => typeof cells[c + r] === "number" ? cells[c + r] : null),
  }));
  return { labels, series };
}

function drawChart(spec) {
  const { labels, series } = chartData(spec);
  const W = 480, H = 252, pad = 56;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("aria-hidden", "true");
  function el(tag, attrs, text, title) {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    if (title) {
      const tip = document.createElementNS(ns, "title");
      tip.textContent = title;
      node.append(tip);
    }
    svg.append(node);
  }
  const figure = document.createElement("figure");
  const caption = document.createElement("figcaption");
  caption.textContent = spec.title || `Gráfica ${CHART_NAMES[spec.type]}`;
  const legend = document.createElement("ul");
  figure.append(caption, svg, legend);
  figure.setAttribute("aria-label", `Gráfica ${CHART_NAMES[spec.type]} de ${spec.data}. ${caption.textContent}`);
  function key(text, i) {
    const li = document.createElement("li");
    li.style.setProperty("--series", COLORS[i % COLORS.length]);
    li.textContent = text;
    legend.append(li);
  }
  if (spec.type === "pie") {
    const total = series[0].values.reduce((a, b) => a + Math.max(0, b), 0);
    let angle = -Math.PI / 2;
    const x = W / 2, y = H / 2, r = 113;
    series[0].values.forEach((v, i) => {
      const fraction = total ? Math.max(0, v) / total : 0;
      const next = angle + fraction * 2 * Math.PI;
      const point = a => `${x + r * Math.cos(a)} ${y + r * Math.sin(a)}`;
      const label = `${labels[i]} · ${showValue(v)} (${NUMBER.format(100*fraction)} %)`;
      const fill = COLORS[i % COLORS.length];
      if (fraction === 1) el("circle", { cx: x, cy: y, r, fill }, undefined, label);
      else if (fraction) el("path", { d: `M${x} ${y} L${point(angle)} A${r} ${r} 0 ${fraction > .5 ? 1 : 0} 1 ${point(next)} Z`, fill, stroke: "#fff" }, undefined, label);
      key(label, i);
      angle = next;
    });
  } else {
    const values = series.flatMap(s => s.values).filter(v => v !== null);
    const min = Math.min(0, ...values), max = Math.max(0, ...values) || (min === 0 ? 1 : 0);
    const step = (W - pad - 12) / Math.max(1, labels.length);
    const y = v => H - 38 - (v - min) / (max - min) * (H - 64);
    const x = i => pad + (i + .5) * step;
    const compact = new Intl.NumberFormat("es-MX", {notation:"compact", maximumFractionDigits:1});
    for (let n = 0; n <= 4; n++) {
      const v = min + (max-min) * n / 4;
      el("line", { x1:pad, x2:W-8, y1:y(v), y2:y(v), stroke:"#d9e5e0" });
      el("text", { x:pad-7, y:y(v)+4, "text-anchor":"end" }, compact.format(v));
    }
    el("line", { x1:pad, x2:W-8, y1:y(0), y2:y(0), stroke:"#61796d" });
    series.forEach((s, k) => {
      const color = COLORS[k % COLORS.length];
      key(s.name, k);
      const w = .72 * step / series.length;
      s.values.forEach((v, i) => {
        if (v === null) return;
        const title = `${labels[i]}, ${s.name}, ${showValue(v)}`;
        const cx = x(i) + (spec.type === "bar" ? (k - (series.length-1)/2)*w : 0);
        if (spec.type === "bar") {
          el("rect", { x:cx-w*.46, y:Math.min(y(v),y(0)), width:w*.92, height:Math.abs(y(0)-y(v)), rx:2, fill:color }, undefined, title);
        } else {
          if (i > 0 && s.values[i-1] !== null) el("line", { x1:x(i-1), y1:y(s.values[i-1]), x2:cx, y2:y(v), stroke:color, "stroke-width":3 });
          el("circle", { cx, cy:y(v), r:4, fill:color }, undefined, title);
        }
        if (series.length === 1 && step > 58) el("text", { x:cx, y:y(v)+(v<0?16:-9), "text-anchor":"middle" }, compact.format(v));
      });
    });
    labels.forEach((label, i) => {
      if (i % Math.ceil(labels.length/6) === 0) el("text", { x:x(i), y:H-5, "text-anchor":"middle" },
        label.length > 9 ? label.slice(0,8)+"…" : label, label);
    });
  }
  const read = document.createElement("button");
  read.type = "button";
  read.textContent = "Escuchar gráfica";
  read.addEventListener("click", () => announce(chartSpeech(spec)));
  caption.append(read);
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
    styleCache.clear();
    // Tras subir o abrir un archivo la revisión cambia fuera de /api/commands: sin esto el siguiente comando da conflicto.
    if (session && Number.isSafeInteger(book.revision)) {
      session.revision = book.revision;
      showRevision();
    }
    // Una tabla nueva se distingue por sus encabezados. Resaltar todo oculta el foco.
    const highlight = changes.length > 4 && changes.some(c => c.cell === "A1" && c.before == null)
      ? [] : changes;
    changed = new Set(highlight.map(({ sheet, cell }) => `${sheet}!${cell}`));
    // Muestra la hoja donde pasó algo: primero un cambio fuera del resumen, si no la celda activa.
    const created = changes.some(c => c.sheet_change === "added" && c.sheet === book.active.sheet);
    const focus = created ? book.active : changes.find(({ sheet }) => sheet !== "Resumen") || changes[0] || book.active;
    if (focus?.sheet in book.sheets) shownSheet = focus.sheet;
    if (!(shownSheet in book.sheets)) shownSheet = Object.keys(book.sheets)[0];
    drawBook();
    return true;
  } catch {
    return false;
  }
}

function updateControls() {
  byId("controls").disabled = !session;
  const blocked = busy || Boolean(pending) || picker.confirming();
  const capturing = tableParts !== null;
  uploadButton.disabled = byId("folder-button").disabled = !session || busy || Boolean(pending) || capturing;
  byId("dictate-table").disabled = blocked || book?.kind === "word" || byId("mode").value === "dictation";
  byId("dictate-table").setAttribute("aria-pressed", String(capturing));
  byId("create-chart").disabled = blocked || capturing || book?.kind === "word" || byId("mode").value === "dictation";
  byId("pivot-table").disabled = byId("create-chart").disabled || clarifying;
  byId("templates").disabled = byId("create-chart").disabled;
  byId("table-capture").hidden = !capturing;
  byId("table-preview").textContent = tableParts?.join(" ") || "Di los encabezados y las filas. Termina con «fin de tabla».";
  byId("change-mode").disabled = busy;
  byId("voice-settings").disabled = !synthesis || blocked || capturing || selecting;
  byId("confirm-file").hidden = byId("cancel-file").hidden = !picker.confirming();
  byId("send").disabled = busy || Boolean(pending);
  byId("mode").disabled = busy || picker.confirming() || capturing;
  retry.hidden = !pending || busy;
  for (const control of sessionForm.elements) control.disabled = busy || capturing;
  microphone.setAttribute("aria-pressed", String(handsFree));
}

function showRevision() {
  const revision = byId("revision");
  revision.hidden = !session;
  revision.textContent = session ? `Revisión del libro: ${session.revision}` : "";
}

function listen() {
  if (!recognition || !handsFree || listening || (speaking && !bargeIn) || busy || pending || selecting || voiceDialog.open) return;
  try {
    voiceDetected = false;
    recognition.start();
    listening = true;
  } catch {
    const message = "No se pudo iniciar el micrófono. Pulsa Alt y M para reintentar o escribe tu solicitud.";
    stopVoice(message);
    announce(message);
  }
}

function stopVoice(message) {
  handsFree = false;
  if (listening) recognition.abort();
  byId("voice-status").textContent = message;
  updateControls();
}

const voiceDialog = byId("voice-dialog");
const voiceChoice = byId("voice-choice");
const speedChoice = byId("voice-speed");
const voiceTip = byId("voice-tip");
let voiceName = "", rate = standardRate;
try {
  voiceName = localStorage.getItem("oficina_voz") || "";
  const saved = Number(localStorage.getItem("oficina_ritmo"));
  if (rates.includes(saved)) rate = saved;
} catch { /* El modo privado puede bloquear el almacenamiento. */ }

function setVoice(name, speed) {
  voiceName = name;
  rate = speed;
  try {
    localStorage.setItem("oficina_voz", name);
    localStorage.setItem("oficina_ritmo", String(speed));
  } catch { /* Durante esta visita sigue funcionando. */ }
}

function voiceCommand(plain) {
  if (!synthesis) return null;
  const voices = spanishVoices(synthesis);
  const current = chosenVoice(voices, voiceName);
  if (/^(prueba|probar|escuchar?|muestra de) (?:la |tu )?voz$/.test(plain)) return sample;
  if (/^(?:habla |lee |un poco )?mas (?:lento|despacio|rapido)$/.test(plain)) {
    const slower = !plain.endsWith("rapido");
    const speed = rates[rates.indexOf(rate) + (slower ? -1 : 1)];
    if (!speed) return "Ya estoy en el límite de velocidad.";
    setVoice(voiceName, speed);
    return slower ? "Claro, vamos un poco más despacio." : "De acuerdo, voy un poco más rápido.";
  }
  if (/^(?:velocidad|ritmo) normal$/.test(plain)) {
    setVoice(voiceName, standardRate);
    return "Volvemos al ritmo habitual.";
  }
  if (/^(?:(?:usa|pon|quiero|cambia a) (?:la |una )?)?voz (?:mas )?(?:natural|mexicana|de mexico|local|automatica)$/.test(plain)) {
    const mexican = /mexicana|mexico/.test(plain), local = plain.endsWith("local");
    const match = voices.find(v => mexican ? /^es[-_]mx$/i.test(v.lang) : !local || v.localService);
    if (!match) return "No encontré esa voz en este navegador. Puedes probar otra en Ajustar voz.";
    if (plain.endsWith("natural") && !natural(match)) {
      return "Este navegador no identifica ninguna voz como natural. Di «otra voz» para escuchar otra opción.";
    }
    setVoice(mexican || local ? match.name : "", rate);
    return "Voy a usar " + voiceLabel(match) + ". " + sample;
  }
  if (/^(?:cambia(?:r)? (?:la |de )?voz|otra voz|siguiente voz|cambia de voz)$/.test(plain)) {
    if (voices.length < 2) return "No tengo otra voz en español disponible en este navegador.";
    const next = voices[(voices.indexOf(current) + 1) % voices.length];
    setVoice(next.name, rate);
    return "Esta es " + voiceLabel(next) + ". " + sample;
  }
  return null;
}

function fillVoices(preferred) {
  const voices = spanishVoices(synthesis);
  const auto = voices.length ? "Automática · " + voiceLabel(voices[0]) : "Voz del navegador en español";
  voiceChoice.replaceChildren(new Option(auto, ""), ...voices.map(v => new Option(voiceLabel(v), v.name)));
  voiceChoice.value = voices.some(v => v.name === preferred) ? preferred : "";
  voiceTip.textContent = voices.some(natural) ? "Tu elección se guarda en este navegador." :
    voices.length ? "Solo hay voces estándar disponibles. Puedes probar la aplicación en Edge para buscar más opciones." :
      "El navegador todavía no ofrece voces en español. Puedes probar la voz predeterminada.";
}

for (const speed of rates) {
  const label = speed === standardRate ? "Conversación" : speed < standardRate ? "Pausada" : "Ágil";
  speedChoice.add(new Option(label + " · " + Math.round(speed * 100) + " %", String(speed)));
}
byId("voice-settings").disabled = !synthesis;
byId("voice-settings").addEventListener("click", () => {
  silence();
  fillVoices(voiceName);
  speedChoice.value = String(rate);
  voiceDialog.showModal();
  if (listening) recognition.abort();
});
synthesis?.addEventListener?.("voiceschanged", () => {
  if (voiceDialog.open) fillVoices(voiceChoice.value);
});
byId("voice-sample").addEventListener("click", () => {
  if (speaking) return silence();
  speaking = true;
  byId("voice-sample").textContent = "Detener muestra";
  speaker.play(sample, voiceChoice.value, Number(speedChoice.value));
});
for (const choice of [voiceChoice, speedChoice]) choice.addEventListener("change", silence);
byId("voice-save").addEventListener("click", () => {
  setVoice(voiceChoice.value, Number(speedChoice.value));
  voiceDialog.close();
});
byId("voice-cancel").addEventListener("click", () => voiceDialog.close());
voiceDialog.addEventListener("close", interrupt);

const isAndroid = /Android/i.test(navigator.userAgent);
const MIC_BLOCKED = isAndroid
  ? "El micrófono está bloqueado. Toca el candado junto a la dirección, Permisos, Micrófono, Permitir. " +
    "Si sigue sin funcionar: Ajustes del teléfono, Apps, Chrome, Permisos, Micrófono."
  : "El micrófono está bloqueado. Haz clic en el candado junto a la dirección, Micrófono, Permitir, y recarga. " +
    "En Windows revisa también Configuración, Privacidad y seguridad, Micrófono, y deja activado el acceso para el navegador.";


// La persona puede hablar encima de la voz: se calla y la escucha (en Android el micrófono corta el audio, ahí no).
const bargeIn = !isAndroid;
// Espera esta pausa antes de enviar, para no cortar a quien da especificaciones largas con pausas.
const PAUSE_MS = 1600;
const STOP_WORDS = /^(ya|alto|para|espera|esperate|calla|callate|basta|silencio)$/;
let heard = "", sendTimer = null, speechText = "";

// La bocina se cuela al micrófono: si casi todo lo oído está en lo que se está leyendo, es eco.
function isEcho(said) {
  const words = plainText(said).split(" ").filter((w) => w.length > 2);
  if (!words.length) return false;  // «sí», «no»: respuestas cortas, el eco trae frases
  const reading = new Set(plainText(speechText).split(" "));
  return words.filter((w) => reading.has(w)).length / words.length >= 0.5;
}

function flushHeard() {
  sendTimer = null;
  const value = heard;
  heard = "";
  if (value) submit(value, true);
}

let lastMessage = "";
const SPEECH_ERROR = "Se interrumpió la lectura. Pulsa Repetir o usa tu lector de pantalla.";
let silentTurns = 0;
const speaker = createSpeaker({
  synthesis,
  makeUtterance: text => new SpeechSynthesisUtterance(text),
  onStart() {
    if (byId("voice-status").textContent === SPEECH_ERROR) byId("voice-status").textContent = "Lectura reanudada.";
  },
  onFinish(continuous) {
    speaking = false;
    byId("voice-sample").textContent = "Escuchar muestra";
    if (continuous) {
      const next = reading.next();
      if (next) return announce(next, true);
    }
    listen();
  },
  onError(message) {
    speaking = false;
    byId("voice-sample").textContent = "Escuchar muestra";
    if (voiceDialog.open) {
      voiceTip.textContent = "No pude reproducir la muestra. Prueba otra voz en español.";
      return;
    }
    byId("voice-status").textContent = SPEECH_ERROR;
    if (welcomeOpen) byId("welcome-status").textContent = message + " " + SPEECH_ERROR;
    listen();
  },
});

function silence() {
  speaking = false;
  speaker.stop();
  byId("voice-sample").textContent = "Escuchar muestra";
}

function announce(message, continuous = false, remember = true) {
  silence();
  updateControls();
  if (picker.confirming()) byId("confirm-file").focus();
  if (message && remember) lastMessage = message;
  const status = byId(welcomeOpen ? "welcome-status" : "status");
  status.textContent = welcomeOpen && message === WELCOME ? "" : message;
  status.scrollTop = 0;
  if (!synthesis || !byId("narration").checked || !message || voiceDialog.open) {
    listen();
    return;
  }
  speaking = true;
  speechText = message;
  if (listening && !bargeIn) recognition.abort();
  speaker.play(message, voiceName, rate, continuous);
  if (bargeIn) listen();  // escuchar desde ya: la persona puede contestar sin esperar a que termine
}

function interrupt() {
  silence();
  listen();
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
  clarifying = status === "needs_clarification";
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
    const dictated = pending.mode === "dictation";
    const alreadyAsking = clarifying;
    message = showResult(result);
    pending = null;
    if (dictated) byId("mode").value = "command";
    if (result.status === "ok" || result.error?.code === "REVISION_CONFLICT") {
      reading.reset();
      if (!await refreshBook(result.changes)) {
        book = null;
        drawBook();
        message += " Di «actualizar» antes de leer el archivo.";
      }
    }
    if (autoDownload && result.status === "ok") {
      const item = result.artifacts.find(a => a.format === autoDownload);
      if (item && files.has(item.file_id)) message = downloadFile(files.get(item.file_id));
    }
    autoDownload = null;
    if (dictatingAfterMove && result.status === "ok" && book) {
      byId("mode").value = "dictation";
      message += " Dicta el texto. Volveré al modo de comandos al terminar.";
    }
    dictatingAfterMove = false;
    if (dictated) message += " Volviste al modo de comandos.";
    if (result.status === "ok" && result.changes.some(c => c.chart) && !message.includes("Deshice")) {
      message += " Di «lee la gráfica» para escuchar los valores.";
    }
    if (clarifying && !alreadyAsking && !message.includes("cancelar")) message += " Para salir, di «cancelar».";
    else if (result.changes.length && accountMode === "visual" && !message.includes("Deshice")) {
      message += " Para revertirlo di «deshacer».";
    }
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
function spoken(sheet, ref) {
  const value = book.sheets[sheet]?.[ref];
  if (value === undefined || value === null || value === "") return "vacía";
  if (typeof value !== "number") return String(value);
  const format = sheetStyles(sheet)[ref]?.number;
  if (format === "currency") return money(value);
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

function readRow(sheet, r, cols) {
  const cells = book.sheets[sheet] || {};
  const parts = [];
  for (let c = 1; c <= cols; c++) {
    const ref = columnName(c) + r;
    if (cells[ref] === undefined || cells[ref] === null || cells[ref] === "") continue;
    // En un Word subido cada fila es un párrafo: la fila 1 no es título.
    const title = r > 1 && !(book.kind === "word" && sheet === "Documento") ? cells[columnName(c) + 1] : undefined;
    parts.push(title !== undefined && typeof title === "string" ? `${title}: ${spoken(sheet, ref)}` : spoken(sheet, ref));
  }
  return parts.length ? parts.join(", ") + "." : "Vacía.";
}

function help() {
  const edit = book?.kind === "word"
    ? "Di «lee el documento», «siguiente párrafo», «cambia el párrafo dos por» y tu texto, o «agrega un párrafo»."
    : "Pregunta «¿qué plantillas hay?» y elige por nombre o número. Para resumir datos di «tabla dinámica por sucursal, suma ventas». También puedes decir «tabla de ventas enero cien febrero doscientos con total y gráfica de barras». Para hacer pausas di «dictar tabla». Prueba «lee la fila dos», «lee la gráfica» o «cambia be dos a veinte».";
  return "Para abrir un Excel o Word di «sube archivo» o «vincula una carpeta». " + edit +
    " Para ajustar mi voz di «voz natural», «otra voz» o «más despacio». Para buscar, di «busca» y una palabra. También puedes decir «sigue», «repite», «deshacer» o «descarga una copia». Puedes hablarme encima para interrumpirme, o decir «espera». Escape detiene la lectura.";
}

function readAloud(plain) {
  if (/^(repite|repitelo|repitemelo|otra vez|que dijiste)$/.test(plain)) return lastMessage || help();
  if (/^(ayuda|que puedo decir|que puedo hacer|indicaciones|comandos)$/.test(plain)) return help();
  return reading.read(plain, book, shownSheet);
}

function chartSpeech(chart) {
  const { labels, series } = chartData(chart);
  const parts = [`Gráfica ${CHART_NAMES[chart.type]}${chart.title ? ", " + chart.title : ""}.`];
  for (const s of series) {
    const values = s.values.filter(v => v !== null);
    if (!values.length) continue;
    const high = s.values.indexOf(Math.max(...values)), low = s.values.indexOf(Math.min(...values));
    const say = i => `${labels[i]}, ${spoken(chart.sheet, s.refs[i])}`;
    const range = high === low ? "Todos los valores son iguales." :
      `Máximo en ${say(high)}. Mínimo en ${say(low)}.`;
    parts.push(`${s.name}. ${range}`);
    parts.push(labels.map((label, i) => say(i)).join(". ") + ".");
  }
  return parts.join(" ");
}

function readChart(sheet) {
  const charts = book.charts.filter(chart => chart.sheet === sheet);
  if (!charts.length) return `La hoja ${sheet} no tiene gráficas. Di «grafica esta tabla».`;
  return charts.map(chartSpeech).join(" ");
}

const reading = reader({
  extent, row: readRow, spoken, columnName, chart: readChart,
  selectSheet(name, target) {
    if (shownSheet !== name) { shownSheet = name; drawBook(); }
    byId("grid").querySelector(".reading")?.classList.remove("reading");
    const cell = byId("grid").querySelector('[data-ref="' + target.cell + '"]');
    if (cell) {
      (target.row ? cell.parentElement : cell).classList.add("reading");
      cell.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  },
});
const picker = filePicker({
  input: fileInput, upload: uploadButton, folder: byId("folder-button"), announce,
  ready: () => Boolean(session && !busy && !pending),
  pause() {
    selecting = true;
    byId("mode").value = "command";
    silence();
    if (listening) recognition.abort();
  },
  resume() { selecting = false; },
  open: openFile, saved: myFiles,
});

function address({sheet, cell}) {
  if (book.kind === "word") return sheet === "Documento" ? `el párrafo ${cell.slice(1)}` : `${cell} de la ${sheet}`;
  return `${cell} de la hoja ${sheet}`;
}

// A diferencia del dictado literal, una tabla se mantiene en la pestaña hasta «fin de tabla».
function captureTable(value, plain) {
  if (tableParts === null) {
    if (!/^(?:modo tabla|(?:inicia |empezar )?(?:dictar|dicta|dictado de) (?:una )?tabla)$/.test(plain)) return false;
    if (book?.kind === "word") {
      announce("Para crear una tabla de Excel abre una hoja en blanco.");
      return true;
    }
    tableParts = [];
    announce("Di las columnas y las filas. Por ejemplo, producto y precio, fila pan diez, fila leche veinte. Puedes hacer pausas. Al terminar di «fin de tabla» o «cancelar».");
    return true;
  }
  if (/^(?:cancela|cancelar)(?: tabla| el dictado)?$/.test(plain)) {
    tableParts = null;
    announce("Dictado cancelado. No cambié la hoja.");
    return true;
  }
  if (/^(?:deshacer|borra la ultima frase|quita lo ultimo)$/.test(plain)) {
    const last = tableParts.pop();
    announce(last ? "Quité la frase " + last : "Todavía no hay datos.");
    return true;
  }
  if (/^(?:repite|lee lo dictado)$/.test(plain)) {
    announce(tableParts.join(". ") || "Todavía no hay datos. Empieza con los encabezados.");
    return true;
  }
  const end = /(?:^|\s)(?:fin de (?:la )?tabla|termina(?:r)? (?:la )?tabla|listo)[.!?, ]*$/i.exec(value);
  const part = value.slice(0, end?.index).trim().replace(/[.!?]+$/, "");
  const joined = [...tableParts, part].join(" ").trim();
  if (joined.length > 1980) {
    announce("Se alcanzó el límite de la orden. Omití la última frase. Di «fin de tabla» o «deshacer».");
    return true;
  }
  if (part) tableParts.push(part);
  if (end && joined) {
    tableParts = null;
    updateControls();
    submit(/^.*\btabla\b/i.test(joined) ? joined : "Crea una tabla " + joined);
  } else if (end) {
    announce("Todavía no hay datos. Di los encabezados y las filas o «cancelar».");
  } else {
    updateControls();
    byId("status").textContent = "Frase recibida. Continúa o di «fin de tabla».";
    listen();
  }
  return true;
}

function submit(value, voice = false) {
  if (!session || busy || pending || selecting || !value.trim()) return;
  const mode = byId("mode").value;
  if (mode === "command") {
    const plain = plainText(value).replace(/ por favor$/, "");
    transcript.value = "";
    if (/^(pausa|apaga|deten|desactiva)(?: el)? microfono$/.test(plain)) {
      stopVoice("Micrófono pausado.");
      return announce("Micrófono pausado. Pulsa Alt y M para reactivarlo.");
    }
    const opening = /^(?:abre|abrir|inicia|empieza con|carga)? ?(?:la |una )?(demo(?: de ventas)?|hoja (?:en )?blanco|hoja nueva)$/.exec(plain);
    if (opening && !busy) {
      autoMic = Boolean(recognition) && handsFree;
      return sessionForm.requestSubmit(byId(opening[1].startsWith("demo") ? "start-session" : "start-blank"));
    }
    if (!picker.confirming() && captureTable(value, plain)) return;
    if (book && shownSheet !== book.active.sheet && !clarifying &&
        /\btabla (?:dinamica|pivote)\b/.test(plain) && !/\bhoja\b/.test(plain)) {
      value += " de la hoja " + shownSheet;
    }
    if (book && shownSheet !== book.active.sheet &&
        /^(?:(?:haz|crea|agrega) (?:una? )?)?(?:grafic[ao]|grafica esta tabla|graficala)(?: de (?:barras|lineas|pastel)| circular)?$/.test(plain)) {
      value += " de la hoja " + shownSheet;
    }
    if (/^(activa|enciende|desactiva|apaga) (?:la )?(?:voz|lectura|guia)$/.test(plain)) {
      byId("narration").checked = /^(activa|enciende)/.test(plain);
      return announce(byId("narration").checked ? "Guía activada. Di «ayuda» para oír ejemplos." : "Guía desactivada.");
    }
    if (!picker.confirming()) {
      const setting = voiceCommand(plain);
      if (setting) return announce(setting, false, false);
    }
    if (picker.confirming() || !clarifying) {
      if (picker.handle(plain, voice)) return;
    }
    if (plain === "actualizar") {
      busy = true;
      updateControls();
      void refreshBook().then(ok => {
        busy = false;
        announce(ok ? "Archivo actualizado. Di «lee el archivo»." : "Revisa la conexión y vuelve a decir «actualizar».");
      });
      return;
    }
    if (book && /^(?:lee|leeme|leer) (?:todo|el documento|el archivo)(?: de corrido| seguido| sin parar| completo)$/.test(plain)) {
      const first = readAloud("lee todo");
      if (!synthesis || !byId("narration").checked) return announce(first);
      return announce("Pulsa Escape para interrumpir. " + first.replace(" Di «sigue» para continuar.", ""), true);
    }
    const response = readAloud(plain);
    if (response) return announce(response);
    if (clarifying && /^(?:sube|abre|vincula|descarga|guarda)\b/.test(plain)) {
      return announce("Tengo una pregunta pendiente. Di «cancelar» antes de cambiar de archivo.");
    }
    const target = reading.current()?.target;
    if (book && shownSheet !== book.active.sheet && !clarifying &&
        /^(cambia|modifica|actualiza|corrige|edita|pon|escribe|anota|borra|elimina|vacia|limpia)\b/.test(plain) &&
        !/\b(hoja|tabla|parrafo|aqui|esta celda)\b/.test(plain)) {
      return announce("Estás leyendo " + shownSheet + ". Para editar aquí, di «ve a " + shownSheet + "» y repite el cambio.");
    }
    const relative = /^(?:c[aá]mbia(?:lo|la)|modif[ií]ca(?:lo|la)|corr[ií]ge(?:lo|la)|cambia (?:esta celda|aqu[ií]|el p[aá]rrafo actual)) (?:por|a|con) (.+)$/i.exec(value.trim());
    const erase = /^(borralo|borrala|borra esta celda|borra el parrafo actual)$/.test(plain);
    const dictate = /^(?:dictar|dictado|inicia dictado|quiero dictar)$/.test(plain);
    if ((relative || erase || dictate) && book) {
      if (target?.row) return announce("Estás leyendo una fila. Indica una celda, por ejemplo «lee be dos».");
      const at = address(target || book.active);
      if (dictate) {
        if (target && (target.sheet !== book.active.sheet || target.cell !== book.active.cell)) {
          dictatingAfterMove = true;
          value = "ve a " + at;
        } else return startDictation();
      } else value = erase ? `borra ${at}` : `cambia ${at} por ${relative[1]}`;
    }
    const download = /^(?:descarga|descargar|guarda|guardar)(?: el| una| mi)?(?: ultimo)?(?: en)?(?: (excel|word|archivo|documento|copia))?$/.exec(plain);
    if (download) {
      const fmt = download[1] === "excel" ? "xlsx" : download[1] === "word" ? "docx" : book?.kind === "word" ? "docx" : "xlsx";
      const latest = [...files.values()].reverse().find(f => f.format === fmt && f.revision === session.revision);
      if (latest) return announce(downloadFile(latest));
      autoDownload = fmt;
      value = "Exporta a " + (fmt === "xlsx" ? "Excel" : "Word");
    }
  }
  pending = {
    schema_version: 1, request_id: crypto.randomUUID(), session_id: session.id,
    expected_revision: session.revision, mode, transcript: value,
  };
  void send();
}

function startDictation() {
  byId("mode").value = "dictation";
  announce(`Dicta el texto para ${address(book.active)}. Escribiré literalmente tu siguiente frase y volveré a comandos.`);
}

function downloadFile(file) {
  file.link.click();
  return `Descarga solicitada para ${file.filename}, revisión ${file.revision}.`;
}

async function myFiles(show) {
  busy = true;
  updateControls();
  let message;
  try {
    const reply = await fetch("/api/account/files", { credentials: "same-origin" });
    if (!reply.ok) throw new Error();
    const { files } = await reply.json();
    message = files.length ? show(files.map(f => ({ id: f.id, name: f.filename })))
      : "Todavía no tienes archivos guardados. Di «sube archivo» para abrir uno.";
  } catch {
    message = "No pude consultar tus archivos. Vuelve a decir «mis archivos».";
  } finally {
    busy = false;
    updateControls();
    announce(message);
  }
}

async function openFile(item) {
  busy = true;
  updateControls();
  byId("status").textContent = `Abriendo ${item.name}.`;
  let message;
  try {
    const options = { method: "POST", credentials: "same-origin" };
    let path = "/api/upload";
    if (item.id) path = `/api/account/files/${encodeURIComponent(item.id)}/open`;
    else {
      const file = item.getFile ? await item.getFile() : item;
      if (file.size > 2 * 1024 * 1024) throw new RangeError();
      options.body = new FormData();
      options.body.append("file", file);
    }
    const reply = await fetch(path, options);
    const body = await reply.json().catch(() => null);
    if (!reply.ok || !body) message = body?.error?.message || "No pude abrir ese archivo. Elige un Excel o Word de hasta dos megabytes.";
    else {
      resetDocument();
      session.revision = body.revision;
      message = body.speech || `Abrí ${item.name}.`;
      if (!await refreshBook()) message = "Archivo recibido. Di «actualizar» para volver a cargar la lectura.";
      else if (book.kind === "excel") message += " Di «lee el archivo» o «lee la fila dos».";
    }
  } catch (error) {
    message = error instanceof RangeError ? "El archivo supera los dos megabytes. Elige otro." :
      "No pude abrirlo. Comprueba el acceso al archivo y la conexión.";
  } finally {
    busy = false;
    updateControls();
    microphone.focus();
    announce(message);
  }
}

function resetDocument() {
  tableParts = null;
  files.clear();
  reading.reset();
  picker.clear();
  pending = autoDownload = null;
  clarifying = dictatingAfterMove = false;
  transcript.value = "";
  byId("mode").value = "command";
  for (const id of ["active", "details", "artifacts"]) byId(id).replaceChildren();
  book = null;
  drawBook();
  showRevision();
}

sessionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const demo = event.submitter?.value !== "blank";
  if (busy) return;
  busy = true;
  autoMic ||= handsFree;
  silence();
  if (recognition) stopVoice("Micrófono pausado.");
  session = null;
  resetDocument();
  updateControls();
  byId("status").textContent = "Abriendo la sesión.";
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
      ? "Ya abrí la demostración. Tienes dos hojas, Ventas y Presupuesto."
      : "Ya puedes empezar. Estás en la celda A1 de la primera hoja.";
    await refreshBook();
    if (accountMode === "visual") {
      if (!autoMic && recognition) message += " Pulsa Alt y M para activar el micrófono.";
      message += " ¿Qué quieres hacer? Puedes decir «plantillas», «dictar tabla», «sube archivo» o «ayuda».";
    }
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
transcript.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    submit(transcript.value);
  }
});
retry.addEventListener("click", () => {
  if (pending && !busy) void send();
});

if (recognition) {
  recognition.lang = "es-MX";
  recognition.continuous = !isAndroid;  // en Android «continuous» repite resultados; ahí se junta entre reinicios
  recognition.interimResults = true;
  recognition.onstart = () => {
    byId("voice-status").textContent = "Escuchando.";
  };
  recognition.onresult = (event) => {
    if (selecting || !handsFree || voiceDialog.open) return;
    let final = "", interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const text = event.results[i][0].transcript.trim();
      if (event.results[i].isFinal === false) interim += " " + text; else final += " " + text;
    }
    final = final.trim();
    interim = interim.trim();
    const said = final || interim;
    if (!said) return;
    const stopWord = STOP_WORDS.test(plainText(said));
    if (speaking) {
      if (!stopWord && isEcho(said)) return;
      silence();  // la persona empezó a hablar: la voz se calla y la escucha
      byId("voice-status").textContent = "Te escucho.";
    }
    silentTurns = 0;
    voiceDetected = true;
    if (stopWord) {
      if (final) heard = "";
      return;
    }
    if (welcomeOpen) {
      if (final) answerWelcome(final);
      return;
    }
    if (busy || pending) return;
    if (final) heard = (heard + " " + final).trim();
    transcript.value = (heard + " " + (final ? "" : interim)).trim();
    clearTimeout(sendTimer);  // sigue hablando: se espera a que termine la idea
    sendTimer = setTimeout(flushHeard, PAUSE_MS);
  };
  recognition.onerror = ({ error }) => {
    if (error === "aborted" || error === "no-speech") return;
    if (error === "not-allowed" || error === "service-not-allowed") {
      stopVoice(MIC_BLOCKED);
      announce(MIC_BLOCKED);  // la voz sí funciona aunque el micrófono no
      return;
    }
    const message = error === "network"
      ? "El reconocimiento de voz necesita internet. Revisa la conexión o escribe tu solicitud."
      : "No se pudo usar el micrófono. Revisa permisos y conexión o escribe tu solicitud.";
    stopVoice(message);
    announce(message);
  };
  recognition.onend = () => {
    listening = false;
    if (!handsFree || selecting || voiceDialog.open) return;
    if (busy || pending || (speaking && !bargeIn)) {
      byId("voice-status").textContent = "Micrófono en pausa mientras se procesa la solicitud.";
    } else if (!voiceDetected && ++silentTurns >= 3) {
      const message = "No detecté voz. Pausé el micrófono. Pulsa Alt y M para reactivarlo.";
      stopVoice(message);
      announce(message);
    } else {
      setTimeout(listen, 180);
    }
  };
  microphone.addEventListener("click", () => {
    if (handsFree) {
      stopVoice("Micrófono pausado.");
      return;
    }
    silentTurns = 0;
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
const WELCOME = byId("welcome-text").textContent;
let welcomeOpen = false;
let accountMode = null;

function openWelcome() {
  welcomeOpen = true;
  byId("app").inert = true;
  silentTurns = 0;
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
    announce("Di «sí» para escuchar la guía o «no» para usar tu propio lector de pantalla.");
  }
}

async function chooseMode(mode) {
  if (!welcomeOpen) return;
  welcomeOpen = false;
  welcome.hidden = true;
  byId("app").inert = false;
  if (recognition) stopVoice("Micrófono pausado.");
  silence();
  accountMode = mode;
  fetch("/api/account", {
    method: "PUT", credentials: "same-origin",
    headers: { "Content-Type": "application/json; charset=utf-8" }, body: JSON.stringify({ mode }),
  }).catch(() => {});
  applyMode(mode);
  if (!session) {
    autoMic = true;
    sessionForm.requestSubmit(byId("start-blank"));
  } else {
    handsFree = Boolean(recognition);
    microphone.focus();
    announce("Modo cambiado. Di «ayuda» para conocer los comandos.");
  }
}

function applyMode(mode) {
  // El modo sin narración conserva las regiones de estado para el lector de pantalla.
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
      if (!session && !busy) sessionForm.requestSubmit(byId("start-blank"));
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
  if (voiceDialog.open) return;
  if (event.key === "Escape") interrupt();
  if (event.altKey && event.key.toLowerCase() === "m" && recognition && (session || welcomeOpen)) {
    event.preventDefault();
    if (welcomeOpen) {
      handsFree = true;
      silentTurns = 0;
      interrupt();
    } else microphone.click();
  }
});

byId("repeat").addEventListener("click", () => announce(lastMessage || help()));
byId("stop-reading").addEventListener("click", interrupt);
byId("help").addEventListener("click", () => announce(help()));
byId("mode").addEventListener("change", updateControls);
byId("dictate-table").addEventListener("click", () => {
  if (tableParts === null && recognition) handsFree = true;
  submit(tableParts === null ? "dictar tabla" : "fin de tabla");
});
byId("finish-table").addEventListener("click", () => submit("fin de tabla"));
byId("cancel-table").addEventListener("click", () => submit("cancelar"));
byId("create-chart").addEventListener("click", () => submit("Grafica esta tabla"));
byId("pivot-table").addEventListener("click", () => submit("Tabla dinámica"));
byId("templates").addEventListener("click", () => submit("¿Qué plantillas hay?"));
byId("confirm-file").addEventListener("click", () => picker.handle("si", false));
byId("cancel-file").addEventListener("click", () => picker.handle("cancelar", false));
byId("narration").addEventListener("change", () => {
  if (byId("narration").checked) announce("Lectura activada. Di «ayuda».");
  else interrupt();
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
