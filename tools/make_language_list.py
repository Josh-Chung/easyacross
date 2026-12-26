"""Writes the app's list of languages from Microsoft Translator's own (issue #2, PRD F1).

The languages method needs no key ("Authentication isn't required"; its
page, read 2026-12-19) and gives each language's code, direction, own name,
and its name in the language asked for. It is asked three times, in the
interface's languages. Where Microsoft has no Chinese name it repeats the
English one; those are left out, and the app then shows the language's own.

Run from the repository root, when Microsoft's list has changed:
    .venv/Scripts/python tools/make_language_list.py
"""

import json
from datetime import date
from pathlib import Path

import httpx2

URL = "https://api.cognitive.microsofttranslator.com/languages"
PARAMS = {"api-version": "3.0", "scope": "translation"}
OUT = Path(__file__).resolve().parents[1] / "src" / "realtime_subtitles" / "translation" / "languages.toml"
LEFT_OUT = {
    "mn-Mong": "Mongolian in its traditional script is written from top to bottom, which the window cannot show",
    "tlh-Piqd": "Windows has no font for Klingon's own letters",
}
# Microsoft's name here says the script twice (繁體中文 (繁體)); written as its Simplified list writes both.
OWN_NAMES = {"zh-Hant": "中文 (繁體)"}
TRADITIONAL_NAMES = {"zh-Hans": "中文 (簡體)", "zh-Hant": "中文 (繁體)"}


def language_table(english: dict, simplified: dict, traditional: dict, read: str) -> str:
    """The TOML file: one line for each language, in the order of their English names."""
    lines = [f"# The languages Microsoft Translator offers: {URL}?api-version=3.0&scope=translation,",
             f"# read {read}. Written by tools/make_language_list.py: run it again, do not edit.",
             "# No zh_Hans or zh_Hant: Microsoft gives no Chinese name; the app shows the language's own.",
             "# Left out:", *(f"# - {code}: {why}." for code, why in LEFT_OUT.items()), ""]
    for code in sorted(english.keys() - LEFT_OUT.keys(), key=lambda code: (english[code]["name"], code)):
        name = english[code]["name"]
        row = {"own": OWN_NAMES.get(code, english[code]["nativeName"]), "en": name}
        for key, names, fixed in (("zh_Hans", simplified, {}), ("zh_Hant", traditional, TRADITIONAL_NAMES)):
            if names[code]["name"] != name:
                row[key] = fixed.get(code, names[code]["name"])
        cells = [f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in row.items()]
        cells += ["right_to_left = true"] if english[code]["dir"] == "rtl" else []
        lines.append(f"{code} = {{ {', '.join(cells)} }}")
    return "\n".join(lines) + "\n"


def main() -> None:
    replies = []
    for interface in ("en", "zh-Hans", "zh-Hant"):
        response = httpx2.get(URL, params=PARAMS, headers={"Accept-Language": interface}, timeout=20.0)
        response.raise_for_status()
        replies.append(response.json()["translation"])
    OUT.write_text(language_table(*replies, read=date.today().isoformat()), encoding="utf-8", newline="\n")
    print(f"{len(replies[0]) - len(LEFT_OUT)} languages written to {OUT.name}")


if __name__ == "__main__":
    main()
