"""The subtitle typeface: bundled, CJK-capable, with a fallback list (V1, TR3)."""

from dataclasses import replace

import pytest

from realtime_subtitles.translation.languages import languages
from realtime_subtitles.ui import theme, tokens
from realtime_subtitles.ui.typeface import (families_used, font_for, load_bundled_fonts, missing_glyphs, right_to_left,
                                              subtitle_font)

TR3_EXAMPLE = "这个 PR 我等下 review"  # translation.md TR3: Chinese and English in one line


def test_the_bundled_typeface_loads(qapp):
    assert tokens.FONT_FAMILY in load_bundled_fonts()


def test_the_mixed_example_renders_with_no_missing_glyph_in_the_bundled_face(qapp):
    load_bundled_fonts()
    look = theme.load_look("dark_glass")
    for size, bold in ((look.size_original, True), (look.size_translation, False)):
        font = subtitle_font(look, size, bold)
        assert missing_glyphs(TR3_EXAMPLE, font) == 0
        assert families_used(TR3_EXAMPLE, font) == {tokens.FONT_FAMILY}


def test_a_user_font_without_chinese_falls_back_to_the_bundled_face_for_chinese(qapp):
    load_bundled_fonts()
    look = replace(theme.load_look("dark_glass"), font_family="Arial")
    font = subtitle_font(look, look.size_original)
    assert missing_glyphs(TR3_EXAMPLE, font) == 0
    assert families_used("我等下", font) == {tokens.FONT_FAMILY}
    assert families_used("review", font) == {"Arial"}


def test_a_character_no_font_has_is_reported_missing(qapp):
    font = subtitle_font(theme.load_look("dark_glass"), 22)
    assert missing_glyphs("\U0010FFFD", font) == 1  # a private-use character in the last plane


# --- every script (issue #2, PRD F11) ---------------------------------------------------------------

def test_every_language_is_drawn_whole_in_the_app_s_or_windows_own_faces(qapp):
    """Each language's own name: no empty box, and no face that only some PCs have (Adobe's, Qt's own pick)."""
    load_bundled_fonts()
    font = subtitle_font(theme.load_look("dark_glass"), 22)
    known = {tokens.FONT_FAMILY, tokens.FONT_FALLBACK, *tokens.FONT_SCRIPTS}
    strange = {}
    for code, language in languages().items():
        fitting = font_for(language.own_name, font)
        if missing_glyphs(language.own_name, fitting) or families_used(language.own_name, fitting) - known:
            strange[code] = families_used(language.own_name, fitting)
    assert strange == {}


@pytest.mark.parametrize("text, family", [
    ("Привіт, як справи? Її ґанок", "Segoe UI"), ("Příliš žluťoučký kůň", "Segoe UI"), ("Teşekkürler, İyi ğ", "Segoe UI"),
    ("Καλημέρα κόσμε", "Segoe UI"), ("Dziękuję, źle", "Segoe UI"), ("هل هذا صحيح؟", "Segoe UI"),
    ("한국어 자막입니다.", "Malgun Gothic"), ("यह एक परीक्षा है।", "Nirmala UI"),
    ("Où êtes-vous ? Ça va, cœur", "Noto Sans SC"), ("Tiếng Việt ở đâu", "Noto Sans SC"), ("日本語の字幕、です。", "Noto Sans SC")])
def test_a_word_s_letters_come_from_one_face(qapp, text, family):
    load_bundled_fonts()
    font = subtitle_font(theme.load_look("dark_glass"), 22)
    fitting, words = font_for(text, font), "".join(c for c in text if not c.isspace() and c not in ".,?")
    assert families_used(words, fitting) == {family} and missing_glyphs(text, fitting) == 0


def test_a_font_of_the_user_s_own_choice_stays_first(qapp):
    font = subtitle_font(replace(theme.load_look("dark_glass"), font_family="Arial"), 22)
    assert font_for("Привіт", font).families()[0] == "Arial"


def test_most_letters_decide_which_way_a_line_runs():
    assert right_to_left("مرحبا بالعالم") and right_to_left("YouTube هو موقع لمشاركة الفيديو") and right_to_left("שלום")
    assert not right_to_left("The word مرحبا means hello") and not right_to_left("") and not right_to_left("10:30")
