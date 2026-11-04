"""Merges locale entries into locale/<lang>/<file>.cfg (adds sections or keys).

Usage from Python: add_locale.merge("fr", "wax-o.cfg", {"item-name": {"key": "text"}})
"""

import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def parse(text):
    sections, order, current = {}, [], None
    for line in text.splitlines():
        line = line.rstrip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            if current not in sections:
                sections[current] = {}
                order.append(current)
        elif "=" in line and current:
            key, value = line.split("=", 1)
            sections[current][key] = value
    return sections, order


def merge(lang, file, additions):
    path = os.path.join(REPO, "locale", lang, file)
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    sections, order = parse(text)
    for section, entries in additions.items():
        if section not in sections:
            sections[section] = {}
            order.append(section)
        # Factorio reads a written-out backslash-n; a real line break would end the value
        sections[section].update({k: v.replace(chr(10), chr(92) + "n") for k, v in entries.items()})
    out = []
    for section in order:
        out.append(f"[{section}]")
        out.extend(f"{k}={v}" for k, v in sections[section].items())
        out.append("")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
