import { number, plainText } from "./lectura.js";

const supported = name => /\.(xlsx|docx)$/i.test(name) && !name.startsWith("~$");
const stem = name => plainText(name.replace(/\.(xlsx|docx)$/i, ""));

// Los permisos son del navegador. Las referencias locales solo viven en esta pestaña.
// No se recorren subcarpetas ni se envía la lista local al servidor.
export function filePicker({ input, upload, folder, announce, pause, resume, open, saved, ready }) {
  let local = [], list = [], offset = 0, choice, picking = false;
  const show = (items, start = 0) => {
    list = items;
    offset = start;
    if (!list.length) return "No encontré archivos de Excel o Word. Di «sube archivo» para elegir otro.";
    const lines = list.slice(start, start + 5).map((f, i) => `${start+i+1}, ${f.name}`);
    return lines.join(". ") + ". Di «abre archivo» y el número." +
      (list.length > start + 5 ? " O di «más archivos»." : "");
  };
  function confirm(file) {
    choice = file;
    announce(`¿${file.id ? "Abro" : "Subo"} ${file.name}? Se reemplazará el documento en pantalla. Di «sí» o «cancelar».`);
  }
  function finish(message) {
    picking = false;
    resume();
    if (message) announce(message);
  }
  function chooseInput() {
    if (!ready() || picking) return;
    choice = null;
    picking = true;
    pause();
    try { input.showPicker ? input.showPicker() : input.click(); }
    catch { finish("Pulsa Enter en Subir archivo y elige un Excel o Word."); }
  }
  upload.addEventListener("click", chooseInput);
  input.addEventListener("cancel", () => finish("Selección cancelada. Sigues en el mismo documento."));
  input.addEventListener("change", () => {
    const selected = Array.from(input.files).filter(f => supported(f.name));
    input.value = "";
    finish();
    if (!selected.length) return announce("Elige un archivo con extensión xlsx o docx.");
    if (selected.length === 1) {
      local = list = selected;
      offset = 0;
      return confirm(selected[0]);
    }
    local = selected;
    announce(show(local));
  });
  folder.hidden = !window.showDirectoryPicker;
  folder.addEventListener("click", async () => {
    if (!ready() || picking) return;
    choice = null;
    picking = true;
    pause();
    try {
      const dir = await window.showDirectoryPicker({ mode: "read" });
      const entries = [];
      for await (const item of dir.values()) {
        if (item.kind === "file" && supported(item.name)) entries.push(item);
      }
      local = entries.sort((a, b) => a.name.localeCompare(b.name, "es", { numeric: true }));
      finish(`En ${dir.name}. ` + show(local));
    } catch (error) {
      finish(error.name === "AbortError" ? "Cancelado. Sigues en el mismo documento." :
        "No pude acceder a esa carpeta. Di «sube archivo» para elegir uno o varios archivos.");
    }
  });
  function askAccess(directory, voice) {
    const button = directory && !folder.hidden ? folder : upload;
    button.focus();
    if (!voice && navigator.userActivation?.isActive) return button.click();
    announce(button === folder
      ? "Pulsa Enter en Vincular carpeta y autoriza la lectura. Luego di «archivos locales» o «sube» y el nombre."
      : "Pulsa Enter en Subir archivo. Elige un Excel o Word y pulsa Enter. También puedes seleccionar varios y abrirlos por voz.");
  }
  function handle(plain, voice) {
    if (choice) {
      const selected = choice;
      if (/^(si|si por favor|confirmo|confirmar|aceptar|adelante|abrir|subelo)$/.test(plain)) {
        choice = null;
        void open(selected);
      } else if (/^(no|cancelar|cancela|no gracias)$/.test(plain)) {
        choice = null;
        announce("Cancelado. Sigues en el mismo documento.");
      } else confirm(selected);
      return true;
    }
    const request = /^(?:sube|subir|carga|cargar|abre|abrir|importa|importar|selecciona|elige)(?:me)? (?:un |el |mi )?(.*)$/.exec(plain);
    if (/^(?:vincula|vincular|autoriza|conecta|abre|abrir|elige) (?:una |la |mi )?carpeta$/.test(plain)) {
      askAccess(true, voice);
    } else if (/^(?:mis )?archivos locales$|^(?:lista|lee|enumera) (?:los |mis )?archivos(?: locales)?$/.test(plain)) {
      if (local.length) announce(show(local));
      else askAccess(true, voice);
    } else if (/^(mis archivos|archivos guardados)$/.test(plain)) {
      void saved(show);
    } else if (plain === "mas archivos") {
      announce(offset + 5 < list.length ? show(list, offset + 5) : "Llegaste al final de la lista.");
    } else if (request && /^(?:archi[bv]o[s]?|documento|word|excel|fichero)$/.test(request[1])) {
      askAccess(false, voice);
    } else if (request && !/^(?:hoja |la hoja |celda |la celda |tabla |la tabla )/.test(request[1])) {
      const query = request[1].replace(/^(?:archivo |documento |fichero )?(?:numero )?/, "");
      const n = number(query);
      const source = /^(?:sub|carg|import)/.test(plain) && !list.some(f => !f.id) ? local : list;
      const exact = source.filter(f => stem(f.name) === query || plainText(f.name) === query);
      const matches = n ? [source[n-1]].filter(Boolean) : exact.length ? exact : source.filter(f => stem(f.name).includes(query));
      if (matches.length === 1) confirm(matches[0]);
      else if (matches.length > 1) announce("Hay varias coincidencias. " + show(matches));
      else if (!source.length) askAccess(true, voice);
      else announce("No encontré ese archivo. Di «archivos locales» o «mis archivos» para escuchar la lista.");
    } else return false;
    return true;
  }
  return { handle, clear: () => { choice = null; }, confirming: () => Boolean(choice) };
}
