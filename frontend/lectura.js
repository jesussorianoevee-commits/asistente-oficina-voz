import { chunks } from "./voz.js";

export const plainText = (text) => text.toLowerCase().normalize("NFD")
  .replace(/[\u0300-\u036f]/g, "").replace(/[¿?¡!.,_\-]/g, " ").replace(/\s+/g, " ").trim();

const numbers = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split(" ");
const ordinals = "cero primero segundo tercero cuarto quinto sexto septimo octavo noveno decimo".split(" ");
const letters = "a be ce de e efe ge hache i jota ka ele eme ene o pe cu erre ese te u uve dobleuve equis ye zeta".split(" ");
function column(word) {
  const index = letters.indexOf(word);
  return index < 0 ? word.toUpperCase() : String.fromCharCode(65 + index);
}
export function number(word) {
  if (/^\d{1,3}$/.test(word)) return Number(word);
  if (["un", "una", "primer", "primera"].includes(word)) return 1;
  if (word === "tercer") return 3;
  return Math.max(0, numbers.indexOf(word), ordinals.indexOf(word));
}

// El índice conserva la posición entre turnos. Nunca se descartan filas ni el final de un párrafo.
export function reader({ extent, row, spoken, columnName, chart, selectSheet }) {
  let pages = [], index = -1;
  const reset = () => { pages = []; index = -1; };
  const current = () => pages[index];
  function page(at, continuous = false) {
    if (!pages.length) return "Di «lee el archivo» para empezar.";
    if (!pages[at]) return at < 0 ? "Estás al principio." : "Llegaste al final. Di «repite» o «anterior».";
    index = at;
    const item = current();
    selectSheet(item.sheet, item.target);
    const text = item.text.replace(/([^.!?])$/, "$1.");
    if (at + 1 < pages.length) return continuous ? text : text + " Di «sigue» para continuar.";
    return text + (pages.length > 1 ? " Fin de la lectura." : "");
  }
  function add(sheet, label, text, target) {
    const parts = chunks(String(text), 320);
    if (!parts.length) parts.push("");
    parts.forEach((part, i) => pages.push({
      sheet, target, label, text: `${label}${i ? ", continuación" : ""}. ${part.trim()}`,
    }));
  }

  function read(plain, book, shown) {
    if (/^(sigue|sigue leyendo|continua(?: leyendo)?|siguiente|avanza|lee mas)$/.test(plain)) return page(index + 1);
    if (/^(anterior|regresa|vuelve atras|retrocede)$/.test(plain)) return page(index - 1);
    if (!book) return null;
    const word = book.kind === "word";
    const names = Object.keys(book.sheets);
    const { sheet: active, cell } = book.active;
    const find = /^(?:busca|buscar|encuentra|localiza) (.+)$/.exec(plain);
    if (find) {
      reset();
      let count = 0;
      for (const sheet of names) {
        for (const [ref, value] of Object.entries(book.sheets[sheet])) {
          if (!plainText(String(value)).includes(find[1])) continue;
          const paragraph = word && sheet === "Documento";
          const label = paragraph ? "Párrafo " + ref.slice(1) : sheet + ", " + ref;
          add(sheet, label, spoken(sheet, ref), { sheet, cell: ref });
          count++;
        }
      }
      if (!count) return "No encontré ese texto. Prueba con una sola palabra.";
      return (count === 1 ? "Una coincidencia. " : count + " coincidencias. ") + page(0);
    }
    if (plain === "donde estoy") {
      if (current()) return `Estás leyendo ${current().sheet}, ${current().label}. Parte ${index+1} de ${pages.length}.`;
      if (word && active === "Documento") return `Documento, párrafo ${cell.slice(1)}. ${spoken(active, cell)}.`;
      return `Estás en ${active}, celda ${cell}. Contiene ${spoken(active, cell)}.`;
    }
    if (/^(que hojas hay|cuantas hojas hay|que tablas hay|que contiene(?: el archivo)?|describe el archivo)$/.test(plain)) {
      if (word) return `Word con ${extent("Documento").rows} párrafos y ${names.length-1} tablas. Di «lee el documento».`;
      return `El libro tiene ${names.length} ${names.length === 1 ? "hoja" : "hojas"}: ${names.join(", ")}.`;
    }
    const move = /^(?:lee(?:me)? (?:el |la )?)?(?:(siguiente|anterior) (fila|parrafo)|(fila|parrafo) (siguiente|anterior))$/.exec(plain);
    if (move) {
      const paragraph = (move[2] || move[3]) === "parrafo";
      const start = current()?.target || book.active;
      const next = Number(start.cell.match(/\d+/)[0]) + ((move[1] || move[4]) === "siguiente" ? 1 : -1);
      if (next < 1) return "Ya estás al principio.";
      plain = `lee ${paragraph ? "parrafo" : "fila"} ${next}`;
    }
    if (/^(?:explica|explicame|describe|interpreta) (?:el |la )?grafic[ao]$/.test(plain)) return chart(shown || active);
    if (!/^(lee|leeme|leme|leer|dime|que hay|que dice)\b/.test(plain)) return null;
    const table = word && /\btabla (?:numero )?(\w+)$/.exec(plain);
    const explicit = /(?:de |en )?(?:la )?hoja (.+)$/.exec(plain);
    const sheet = table ? `Tabla ${number(table[1])}` : explicit
      ? names.find(n => plainText(n) === explicit[1])
      : names.find(n => plain.endsWith(" en " + plainText(n)) || plain.endsWith(" de " + plainText(n))) || shown || active;
    if (!sheet || !Object.hasOwn(book.sheets, sheet)) return `No encontré esa sección. Puedes pedir ${names.join(", ")}.`;
    let target = plain.slice(0, table ? table.index : explicit ? explicit.index : undefined).trim().replace(/ (de|en)( la)?$/, "");
    if (!explicit && !table) {
      for (const prep of [" de ", " en "]) {
        const suffix = prep + plainText(sheet);
        if (target.endsWith(suffix)) target = target.slice(0, -suffix.length);
      }
    }
    const ref = /\b(?:celda )?([a-z]{1,2}|efe|hache|jota|ele|eme|ene|erre|ese|uve|dobleuve|equis|zeta) ?(\d+|\w+)$/.exec(target);
    if (ref && number(ref[2]) && !/\b(fila|renglon|parrafo|columna)\b/.test(target)) {
      const letter = column(ref[1]);
      const address = letter + number(ref[2]);
      reset();
      const formula = book.formulas[sheet]?.[address];
      add(sheet, `${sheet}, ${address}`, spoken(sheet, address) + (formula ? `. Fórmula ${formula}.` : "."), { sheet, cell: address });
      return page(0);
    }
    if (/\bgrafic[ao]s?\b/.test(plain)) return chart(sheet);
    const paragraph = /\b(?:parrafo (?:numero )?(\w+)|(\w+) parrafo)$/.exec(plain);
    const line = /\b(?:fila|renglon) (?:numero )?(\w+)$/.exec(target);
    const requestedColumn = /\bcolumna (?:de |del )?(?:la |el |los |las )?(.+)$/.exec(target);
    if (paragraph && !word) return "Estás en Excel. Di «lee la fila dos».";
    if (paragraph || line) {
      const name = paragraph ? "Documento" : sheet;
      const label = paragraph ? paragraph[1] || paragraph[2] : line[1];
      const count = extent(name).rows;
      const n = label === "ultimo" ? count : number(label);
      if (!n || n > count) return `En ${name} hay ${count} ${paragraph ? "párrafos" : "filas"}. Pide un número dentro de ese rango.`;
      reset();
      addRow(name, n);
      return page(0);
    }
    if (requestedColumn) {
      const { rows, cols } = extent(sheet);
      const letters = Array.from({length: cols}, (_, i) => columnName(i + 1));
      const matches = letters.filter(c => plainText(String(book.sheets[sheet][c + 1] ?? "")) === requestedColumn[1]);
      if (matches.length > 1) return "Hay varias columnas con ese nombre. Dime la letra.";
      const letter = matches[0] || column(requestedColumn[1]);
      if (!letters.includes(letter)) return "No encontré esa columna. Dime la letra o el encabezado.";
      reset();
      for (let n = 1; n <= rows; n++) {
        const cell = letter + n;
        if (book.sheets[sheet][cell] != null) add(sheet, `${sheet}, ${cell}`, spoken(sheet, cell), { sheet, cell });
      }
      return pages.length ? page(0) : "La columna está vacía.";
    }
    if (!/\b(tabla|hoja|todo|libro|archivo|documento|parrafos|contenido)\b/.test(plain)) return null;
    reset();
    const all = /\b(todo|libro|archivo|documento|contenido)\b/.test(plain) && !explicit && !table;
    const scope = all ? names : [word && /\bparrafos\b/.test(plain) ? "Documento" : sheet];
    for (const name of scope) {
      const { rows, cols } = extent(name);
      for (let n = 1; n <= rows; n++) addRow(name, n, cols);
    }
    return pages.length ? page(0) : "Esta sección está vacía.";

    function addRow(name, n, cols = extent(name).cols) {
      const isText = word && name === "Documento";
      const label = isText ? `Párrafo ${n}` : `${name}, fila ${n}`;
      add(name, label, isText ? spoken(name, "A" + n) : row(name, n, cols), { sheet: name, cell: "A" + n, row: !isText });
    }
  }
  return { read, current, reset, next: () => index + 1 < pages.length ? page(index + 1, true) : null };
}
