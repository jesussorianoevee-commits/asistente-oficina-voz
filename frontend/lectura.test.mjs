import test from "node:test";
import assert from "node:assert/strict";
import { reader, plainText } from "./lectura.js";
import { filePicker } from "./archivos.js";

function documentReader() {
  const book = {
    kind: "word", active: { sheet: "Documento", cell: "A1" }, formulas: {},
    sheets: {
      Documento: { A1: "Informe", A2: "El lunes", A3: "Texto ".repeat(110) + "última palabra" },
      "Tabla 1": { A1: "Mes", B1: "Total", A2: "Enero", B2: 230 },
    },
  };
  let sheet = "Documento";
  const nav = reader({
    extent: name => ({ rows: name === "Documento" ? 3 : 2, cols: 2 }),
    row: (name, n) => book.sheets[name]["A" + n] + " " + book.sheets[name]["B" + n],
    spoken: (name, cell) => book.sheets[name][cell],
    selectSheet: name => { sheet = name; },
    columnName: n => String.fromCharCode(64 + n),
  });
  return { nav, say: text => nav.read(plainText(text), book, sheet) };
}

test("El lector conserva la ubicación y llega al final del texto y las tablas", () => {
  const { say, nav } = documentReader();
  assert.match(say("Léeme el documento"), /Informe/);
  assert.match(say("Sigue"), /lunes/);
  assert.match(say("Dónde estoy"), /Párrafo 2/);
  let text = "";
  for (let part = nav.next(); part; part = nav.next()) text += part;
  assert.match(text, /última palabra.*Enero 230.*Fin de la lectura/);
  assert.match(say("anterior"), /Mes Total/);
  nav.reset();
  assert.match(say("sigue"), /para empezar/);
});

test("Una búsqueda y una referencia hablada señalan el destino de la siguiente edición", () => {
  const { say, nav } = documentReader();
  assert.match(say("busca lunes"), /Párrafo 2/);
  assert.equal(nav.current().target.cell, "A2");
  assert.match(say("lee la celda be dos de la tabla uno"), /B2.*230/);
  assert.deepEqual(nav.current().target, { sheet: "Tabla 1", cell: "B2" });
  assert.match(say("lee la tabla cuatro"), /No encontré/);
  assert.match(say("lee el párrafo nueve"), /3 párrafos/);
});

test("Elegir varios archivos mantiene los datos locales hasta la confirmación del nombre", () => {
  const input = new EventTarget(), folder = new EventTarget(), upload = new EventTarget();
  const opened = [], messages = [];
  const previous = globalThis.window;
  try {
    globalThis.window = {};
    const picker = filePicker({
      input, folder, upload, ready: () => true, pause() {}, resume() {},
      open: item => opened.push(item.name), announce: message => messages.push(message),
    });
    input.files = ["Ventas enero.xlsx", "Ventas febrero.xlsx", "otro.txt"].map(name => ({ name }));
    input.dispatchEvent(new Event("change"));
    picker.handle("sube ventas", true);
    assert.match(messages.at(-1), /varias coincidencias/);
    picker.handle("abre archivo dos", true);
    picker.handle("cancelar", true);
    assert.deepEqual(opened, []);
    picker.handle("sube ventas enero", true);
    assert.deepEqual(opened, []);
    picker.handle("si", true);
    assert.deepEqual(opened, ["Ventas enero.xlsx"]);
  } finally {
    if (previous === undefined) delete globalThis.window;
    else globalThis.window = previous;
  }
});
