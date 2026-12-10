const byId = (id) => document.getElementById(id);
const sessionForm = byId("session");
const commandForm = byId("command");
const microphone = byId("microphone");
const transcript = byId("transcript");
const retry = byId("retry");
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

function updateControls() {
  byId("controls").disabled = !session;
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

function announce(message) {
  byId("status").textContent = message;
  if (!synthesis || !byId("narration").checked || !message) {
    listen();
    return;
  }
  speaking = true;
  if (listening) recognition.abort();
  const utterance = new SpeechSynthesisUtterance(message);
  utterance.lang = "es-MX";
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
    ...changes.map(({ sheet, cell, before, after }) =>
      `${sheet}, ${cell}: ${before ?? "vacío"} → ${after ?? "vacío"}`),
    ...results.map(({ label, sheet, cell, value }) =>
      `${label}: ${value} (${sheet}, ${cell})`),
  ];
  byId("details").replaceChildren(...rows.map((row) => {
    const item = document.createElement("li");
    item.textContent = row;
    return item;
  }));
  artifacts.forEach(addArtifact);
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

function submit(value) {
  if (!session || busy || pending || !value.trim()) return;
  const mode = byId("mode").value;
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

sessionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  if (recognition) stopVoice("Micrófono pausado.");
  session = null;
  pending = null;
  files.clear();
  transcript.value = "";
  byId("mode").value = "command";
  for (const id of ["active", "details", "artifacts"]) byId(id).replaceChildren();
  showRevision();
  updateControls();
  byId("status").textContent = "Abriendo la sesión con datos de ejemplo.";
  let message;
  try {
    const reply = await fetch("/api/sessions", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json; charset=utf-8" },
      body: JSON.stringify({ demo: true }),
    });
    if (!reply.ok) throw new Error("No se pudo iniciar la sesión");
    const { schema_version, session_id, revision } = await reply.json();
    if (schema_version !== 1 || typeof session_id !== "string" || !session_id.trim() ||
        !Number.isSafeInteger(revision) || revision < 0) {
      throw new Error("Respuesta de sesión inválida");
    }
    session = { id: session_id, revision };
    byId("start-session").textContent = "Empezar una nueva sesión de demostración";
    message = `Sesión de demostración iniciada. Revisión ${revision}.`;
  } catch {
    byId("start-session").textContent = "Reintentar inicio de sesión";
    message = "No se pudo iniciar la sesión. Inténtalo de nuevo.";
  } finally {
    busy = false;
    showRevision();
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

if (recognition) {
  recognition.lang = "es-MX";
  recognition.onstart = () => {
    byId("voice-status").textContent = "Escuchando.";
  };
  recognition.onresult = (event) => {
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
    stopVoice("No se pudo usar el micrófono. Revisa permisos y conexión o escribe tu solicitud.");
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
  byId("voice-status").textContent = "El reconocimiento de voz no está disponible en este navegador. Puedes escribir tu solicitud.";
}

if (!synthesis) byId("narration").disabled = true;
