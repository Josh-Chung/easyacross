"""The language list as it is built from Microsoft's three replies (issue #2, PRD F1); no network here."""

import tomllib

from make_language_list import language_table


def reply(**names) -> dict:
    own = {"ja": "日本語", "ar": "العربية", "ks": "کٲشُر", "mn_Mong": "x"}
    return {code.replace("_", "-"): {"name": name, "nativeName": own[code], "dir": "rtl" if code in ("ar", "ks") else "ltr"}
            for code, name in names.items()}


def test_one_line_for_each_language_without_names_microsoft_does_not_have():
    text = language_table(reply(ja="Japanese", ar="Arabic", ks="Kashmiri", mn_Mong="Mongolian (Traditional)"),
                          reply(ja="日语", ar="阿拉伯语", ks="Kashmiri", mn_Mong="x"),
                          reply(ja="日文", ar="阿拉伯文", ks="Kashmiri", mn_Mong="x"), read="2026-12-20")
    assert tomllib.loads(text) == {
        "ar": {"own": "العربية", "en": "Arabic", "zh_Hans": "阿拉伯语", "zh_Hant": "阿拉伯文", "right_to_left": True},
        "ja": {"own": "日本語", "en": "Japanese", "zh_Hans": "日语", "zh_Hant": "日文"},
        "ks": {"own": "کٲشُر", "en": "Kashmiri", "right_to_left": True}}
    assert "2026-12-20" in text and "mn-Mong" in text  # when it was read, and what is left out and why
