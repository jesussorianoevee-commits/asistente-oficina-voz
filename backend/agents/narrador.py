def _say(value):
    if value is None or value == "":
        return "vacío"
    return round(value, 2) if isinstance(value, float) else value


def narrate(changes, results, artifacts, notes, active, value=None, edited=False, word=False, formula=False):
    messages = []
    if any(note.startswith("Generé la tabla ") for note in notes):
        # El resumen ya identifica las hojas. Evitar una lista de operaciones antes de dar la cifra.
        notes = [note for note in notes if not note.startswith("Creé la hoja ")]
        notes.sort(key=lambda note: 2 if note.startswith("Di «") else 1 if note.startswith("Agregué una gráfica") else 0)
    paragraph = word and active["sheet"] == "Documento"
    where = f"Párrafo {active['cell'][1:]}" if paragraph else f"{active['sheet']}, {active['cell']}"
    cells = [change for change in changes if not {"chart", "sheet_change", "format"} & set(change)]
    if len(cells) > 1:
        if any(note.startswith(("Generé", "Deshice", "Ordené", "Agregué 1 registro", "Columnas de")) for note in notes):
            cells = []
        elif any(note.startswith("Actualicé ") for note in notes):
            cells = [c for c in cells if c["sheet"] == active["sheet"]]
            if len(cells) == 1:
                messages.append(f"{where}. Cambié {_say(cells[0]['before'])} a {_say(cells[0]['after'])}.")
                cells = []
        sheets = dict.fromkeys(change["sheet"] for change in cells)
        headings = [change["after"] for change in cells if change["cell"].lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ") == "1"]
        if len(sheets) == 1 and len(headings) >= 2 and len(cells) > len(headings) and all(isinstance(h, str) for h in headings):
            count = sum(c["cell"][1:].isdigit() and c["cell"].startswith("A") and c["cell"] != "A1"
                        and c["after"] != "Total" for c in cells)
            messages.append(f"En {cells[0]['sheet']} escribí {count} {'fila' if count == 1 else 'filas'} "
                            f"de datos con {len(headings)} columnas. {', '.join(headings)}." if count else
                            f"En {cells[0]['sheet']} puse {len(headings)} columnas: {', '.join(headings)}. "
                            "Ya puedes dictar las filas.")
        elif cells:
            messages.append(f"Escribí {len(cells)} celdas en {', '.join(sheets)}, de {cells[0]['cell']} a {cells[-1]['cell']}.")
    else:
        for change in cells:
            if change["sheet"] == active["sheet"] and change["cell"] == active["cell"]:
                after = change["after"]
                if paragraph:
                    messages.append(f"{where}. Ahora dice {_say(after)}." if after else f"{where}. Borré el texto.")
                elif formula and isinstance(after, str) and after.startswith("="):
                    messages.append(f"{change['sheet']}, {change['cell']}: puse la fórmula {after[1:]}.")
                else:
                    messages.append(
                        f"{change['sheet']}, {change['cell']}: cambié {_say(change['before'])} a {_say(after)}."
                    )
    messages.extend(notes)  # después de las celdas: "Escribí 12 celdas… Di formato de moneda…"
    computed = [row for row in results if row["label"].startswith("Resultado de")]
    if len(computed) > 3:  # columna calculada: no leer cada fila
        messages.append(f"Calculé {len(computed)} fórmulas en {computed[0]['sheet']}, de {computed[0]['cell']} a "
                        f"{computed[-1]['cell']}. La primera da {_say(computed[0]['value'])}.")
        results = [row for row in results if row not in computed]
    messages.extend(
        f"{row['label']}: {_say(row['value'])} en {row['sheet']}, {row['cell']}."
        if row["value"] is not None else f"{row['label']}."
        for row in results
    )
    messages.extend(
        f"Preparé {'Excel' if item['format'] == 'xlsx' else 'Word'} de la revisión {item['revision']}."
        for item in artifacts
    )
    if messages:
        return " ".join(messages)
    if edited:  # pidió escribir lo que ya estaba: confirmar en vez de solo decir dónde está
        return f"{where} ya tenía {_say(value)}. No hizo falta cambiar nada."
    if paragraph:
        return f"{where}. {_say(value)}."
    return f"Celda activa: {where}" + (f", con {_say(value)}." if value is not None else ".")
