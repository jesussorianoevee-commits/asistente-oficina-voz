// Preferencias del navegador y pronunciación. Nunca se modifica el texto del archivo.
const names = "a be ce de e efe ge hache i jota ka ele eme ene o pe cu erre ese te u uve dobleuve equis ye zeta".split(" ");
const spell = value => [...value].map(c => names[c.charCodeAt(0) - 65]).join(" ");
export const sample = "Hola. Vamos paso a paso. En la celda B2 tienes mil doscientos pesos. ¿Quieres que te lea el resto de la tabla?";
export const standardRate = 0.95;
export const rates = [0.65, 0.8, 0.95, 1, 1.1, 1.25, 1.45, 1.65, 1.8];

const region = v => v.lang.replace("_", "-").toLowerCase();
export const natural = v => /natural|neural|premium|enhanced|mejorada/i.test(v.name);
function rank(v) {
  const mexico = region(v) === "es-mx";
  const latin = !["es-es", "es", "es-gq"].includes(region(v));
  return (natural(v) ? 80 : /google|online/i.test(v.name) ? 40 : 0) +
    (mexico ? 30 : latin ? 10 : 0) + (v.default ? 1 : 0);
}

export function spanishVoices(synthesis) {
  return (synthesis?.getVoices() || []).filter(v => /^es([-_]|$)/i.test(v.lang))
    .sort((a, b) => rank(b) - rank(a));
}

export function voiceLabel(v) {
  if (!v) return "Voz del navegador";
  const label = v.name.replace(/\(.*?\)|Microsoft|Online|Natural|Neural/gi, "")
    .split(" - ")[0].replace(/\s+/g, " ").trim() || v.name;
  const code = region(v).split("-")[1]?.toUpperCase();
  const country = /^[A-Z]{2}$/.test(code || "") && Intl.DisplayNames
    ? new Intl.DisplayNames(["es-MX"], {type: "region"}).of(code) : "español";
  return label + ", " + country +
    (natural(v) ? ", natural" : "") + (v.localService ? ", local" : ", en línea");
}

export function chosenVoice(voices, name) {
  return voices.find(v => v.name === name) || voices[0] || null;
}

export function pronounce(text) {
  return text
    .replace(/\b(?:MRO|CRM|PDF|IVA|SKU|MXN)\b/g, token => token === "IVA" ? "iva" :
      token === "MXN" ? "pesos mexicanos" : spell(token))
    .replace(/\bHoja(\d+)\b/g, "Hoja $1")
    .replace(/\b([A-Z]{1,2}\d{1,3}):([A-Z]{1,2}\d{1,3})\b/g, "$1 hasta $2")
    .replace(/\b([A-Z]{1,2})([1-9]\d{0,2})\b/g, (_, letters, digits) => spell(letters) + " " + digits)
    .replace(/\b(\d{1,3}(?:,\d{3})+)\b/g, value => value.replaceAll(",", ""))
    .replace(/(^|[\s(])-(?=\d)/g, "$1menos ")
    .replace(/(\d+(?:\.\d+)?)\s*%/g, "$1 por ciento")
    .replace(/\bAlt (?:\+|y) M\b/gi, "Alt y eme");
}

export function money(value) {
  const [whole, fraction] = Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false,
  }).split(".");
  const cents = Number(fraction);
  return (value < 0 ? "menos " : "") + (whole === "1" ? "un peso" : whole + " pesos") +
    (cents === 0 ? "" : cents === 1 ? " con un centavo" : " con " + cents + " centavos");
}

// Se conservan juntas las frases breves para que el motor module la entonación.
// Solo se cortan las frases largas en una coma o, como último recurso, entre palabras.
export function chunks(text, limit = 155) {
  const result = [];
  let rest = text.trim();
  while (rest.length > limit) {
    const prefix = rest.slice(0, limit + 1);
    const boundary = regex => [...prefix.matchAll(regex)].at(-1)?.index;
    let end = boundary(/(?<=[.!?…])\s/g) ?? boundary(/(?<=[,;:])\s/g) ?? boundary(/\s/g);
    if (!end) end = /[\uD800-\uDBFF]/.test(rest[limit-1]) ? limit - 1 : limit;
    result.push(rest.slice(0, end).trimEnd());
    rest = rest.slice(end).trimStart();
  }
  if (rest) result.push(rest);
  return result;
}

export function createSpeaker({ synthesis, makeUtterance, onStart, onFinish, onError }) {
  let current, timer, waiting, generation = 0;
  function stop() {
    generation++;
    clearTimeout(timer);
    if (waiting) synthesis.removeEventListener("voiceschanged", waiting);
    waiting = null;
    current = null;
    synthesis?.cancel();
  }

  function play(message, name, rate, continuous = false) {
    stop();
    const id = generation;
    const parts = chunks(pronounce(message));
    let voice = chosenVoice(spanishVoices(synthesis), name);
    let retried = false;
    function speak(i) {
      if (generation !== id) return;
      if (i === parts.length) return onFinish(continuous);
      const u = current = makeUtterance(parts[i]);
      u.lang = voice?.lang || "es-MX";
      if (voice) u.voice = voice;
      u.rate = rate;
      const active = () => generation === id && current === u;
      u.onstart = () => {
        if (!active()) return;
        clearTimeout(timer);
        timer = setTimeout(() => u.onerror(), 8000 + parts[i].length * 180 / rate);
        onStart();
      };
      u.onend = () => {
        if (!active()) return;
        current = null;
        clearTimeout(timer);
        if (i+1 === parts.length) return onFinish(continuous);
        const pause = /[.!?…]$/.test(parts[i]) ? 135 : /[,;:]$/.test(parts[i]) ? 65 : 0;
        timer = setTimeout(() => speak(i+1), pause / rate);
      };
      u.onerror = event => {
        if (!active()) return;
        clearTimeout(timer);
        const local = spanishVoices(synthesis).find(v => v.localService && v.name !== voice?.name);
        if (!retried && (local || voice) && !["not-allowed", "canceled", "interrupted"].includes(event?.error)) {
          retried = true;
          voice = local || null;
          current = null;
          synthesis.cancel();
          return speak(i);
        }
        stop();
        onError(message);
      };
      timer = setTimeout(() => u.onerror(), 5500);
      try { synthesis.speak(u); } catch { u.onerror(); }
    }
    // Algunos navegadores aún no tienen voces al primer saludo.
    if (!voice && !synthesis.getVoices().length && synthesis.addEventListener) {
      const ready = () => {
        synthesis.removeEventListener("voiceschanged", ready);
        if (waiting === ready) waiting = null;
        if (generation !== id || current) return;
        clearTimeout(timer);
        voice = chosenVoice(spanishVoices(synthesis), name);
        speak(0);
      };
      waiting = ready;
      synthesis.addEventListener("voiceschanged", ready);
      timer = setTimeout(ready, 450);
    } else speak(0);
  }

  return { stop, play };
}
