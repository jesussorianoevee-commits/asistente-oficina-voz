import test from "node:test";
import assert from "node:assert/strict";
import { chunks, spanishVoices, chosenVoice, createSpeaker, money, pronounce } from "./voz.js";

const remote = { name: "Dalia Natural", lang: "es-MX", localService: false };
const local = { name: "Sabina", lang: "es-MX", localService: true };

function browser(voices = [local, remote]) {
  const synthesis = new EventTarget();
  const played = [], events = [];
  synthesis.getVoices = () => voices;
  synthesis.speak = u => played.push(u);
  synthesis.cancel = () => {};
  const speaker = createSpeaker({
    synthesis, makeUtterance: text => ({text}),
    onStart: () => events.push("start"), onFinish: () => events.push("finish"), onError: () => events.push("error"),
  });
  return { speaker, synthesis, played, events };
}

test("Se prefiere la voz mexicana natural, respetando la elección explícita", () => {
  const { synthesis } = browser([local, {name:"English", lang:"en-US"}, {name:"Elvira Natural", lang:"es-ES"}, remote]);
  const list = spanishVoices(synthesis);
  assert.equal(list.length, 3);
  assert.equal(list[0], remote);
  assert.equal(chosenVoice(list, "Sabina"), local);
});

test("La narración pronuncia referencias, siglas, centavos y porcentajes", () => {
  assert.equal(pronounce("MRO y CRM, B2:AA20. Total -1,200.25%."), "eme erre o y ce erre eme, be 2 hasta a a 20. Total menos 1200.25 por ciento.");
  assert.equal(money(1.005), "un peso con un centavo");
  assert.equal(money(-103.56), "menos 103 pesos con 56 centavos");
  assert.equal(money(1.01), "un peso con un centavo");
  assert.equal(money(350), "350 pesos");
});

test("Corta por frases, respeta cifras y conserva todo el texto", () => {
  const lines = "Listo. ¿Quieres escuchar el total? Son 15,000.50 pesos en la hoja de ventas.";
  const parts = chunks(lines, 38);
  assert.equal(parts[0], "Listo. ¿Quieres escuchar el total?");
  assert.equal(parts.join(" "), lines);
  assert.ok(parts.every(p => p.length <= 38));
  assert.equal(chunks("dato ".repeat(200)).join(" "), "dato ".repeat(200).trim());
  assert.equal(chunks("á".repeat(500)).join(""), "á".repeat(500));
});

test("Una voz tardía llega a tiempo para la bienvenida", () => {
  const voices = [];
  const {speaker, synthesis, played, events} = browser(voices);
  speaker.play("Hola", "", 0.95);
  assert.equal(played.length, 0);
  voices.push(remote);
  synthesis.dispatchEvent(new Event("voiceschanged"));
  assert.equal(played[0].voice, remote);
  played[0].onend();
  assert.deepEqual(events, ["finish"]);
});

test("Un fallo de red usa la voz local una vez sin repetir el turno", () => {
  const {speaker, played, events} = browser();
  speaker.play("En B2", "", 0.8);
  played[0].onerror({error:"network"});
  assert.equal(played[1].voice, local);
  assert.equal(played[1].rate, 0.8);
  assert.equal(played[1].text, "En be 2");
  played[0].onend();
  played[1].onstart();
  played[1].onend();
  played[1].onerror();
  assert.deepEqual(events, ["start", "finish"]);
});

test("Escape durante una pausa impide la siguiente frase y los eventos anteriores", async () => {
  const {speaker, played, events} = browser();
  speaker.play("Primera frase. " + "Segunda parte. ".repeat(15), "", 1);
  played[0].onend();
  speaker.stop();
  played[0].onerror();
  await new Promise(resolve => setTimeout(resolve, 180));
  assert.equal(played.length, 1);
  assert.deepEqual(events, []);
});
