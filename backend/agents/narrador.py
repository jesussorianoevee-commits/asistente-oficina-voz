def _say(value):
    if value is None:
        return "vacío"
    return round(value, 2) if isinstance(value, float) else value


def narrate(changes, results, artifacts, notes, active):
    messages = list(notes)
    cells = [change for change in changes if "chart" not in change and "sheet_change" not in change]
    if len(cells) > 1:
        if notes:  # resumen o deshacer: la nota ya dice qué pasó
            cells = []
        sheets = dict.fromkeys(change["sheet"] for change in cells)
        if cells:
            messages.append(f"Escribí {len(cells)} celdas en {', '.join(sheets)}, de {cells[0]['cell']} a {cells[-1]['cell']}.")
    else:
        for change in cells:
            if change["sheet"] == active["sheet"] and change["cell"] == active["cell"]:
                after = change["after"]
                if isinstance(after, str) and after.startswith("="):
                    messages.append(f"{change['sheet']}, {change['cell']}: puse la fórmula {after[1:]}.")
                else:
                    messages.append(
                        f"{change['sheet']}, {change['cell']}: cambié {_say(change['before'])} a {_say(after)}."
                    )
    messages.extend(
        f"{row['label']}: {_say(row['value'])} en {row['sheet']}, {row['cell']}."
        if row["value"] is not None else f"{row['label']}."
        for row in results
    )
    messages.extend(
        f"Preparé {'Excel' if item['format'] == 'xlsx' else 'Word'} de la revisión {item['revision']}."
        for item in artifacts
    )
    return " ".join(messages) or f"Celda activa: {active['sheet']}, {active['cell']}."
