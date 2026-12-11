def narrate(changes, results, artifacts, notes, active):
    messages = list(notes)
    for change in changes:
        if change["sheet"] == active["sheet"] and change["cell"] == active["cell"]:
            previous = change["before"] if change["before"] is not None else "vacío"
            current = change["after"] if change["after"] is not None else "vacío"
            messages.append(
                f"{change['sheet']}, {change['cell']}: "
                f"cambié {previous} a {current}."
            )
    messages.extend(
        f"{row['label']}: {row['value']} en {row['sheet']}, {row['cell']}."
        if row["value"] is not None else f"{row['label']}."
        for row in results
    )
    messages.extend(
        f"Preparé {item['format'].upper()} de la revisión {item['revision']}."
        for item in artifacts
    )
    return " ".join(messages) or f"Celda activa: {active['sheet']}, {active['cell']}."
