"""Lines read from a picture become the text as it was written (docs/screen-lookup.md F3)."""

from realtime_subtitles.lookup.lines_into_text import into_text
from realtime_subtitles.lookup.screen_reader import Line

UNIT = 10.0  # the width of a narrow character in these pictures; a line is 20 high, every 30


def picture(*rows: str) -> list[Line]:
    """Rows as an even-width font shows them; leading spaces move a row in, an empty one leaves room."""
    lines = []
    for number, row in enumerate(rows):
        words = row.strip()
        if words:
            left = (len(row) - len(row.lstrip())) * UNIT
            width = sum(2 if ord(character) > 0x2E80 else 1 for character in words) * UNIT
            lines.append(Line(words, left, number * 30.0, left + width, number * 30.0 + 20))
    return lines


def test_wrapped_lines_become_sentences_again():
    assert into_text(picture("it was the best of times,", "it was the worst of times,", "it was so")) == \
        "it was the best of times, it was the worst of times, it was so"


def test_no_space_between_chinese_characters_and_one_between_words():
    assert into_text(picture("这个问题其实很简单，只要", "你先打开设置，然后点保存", "就行。")) == "这个问题其实很简单，只要你先打开设置，然后点保存就行。"
    assert into_text(picture("we met at the old station", "after work, and then took", "the bus")) == \
        "we met at the old station after work, and then took the bus"


def test_a_word_cut_at_the_edge_is_put_together():
    assert into_text(picture("nobody could under-", "stand what had hap-", "pened")) == "nobody could understand what had happened"


def test_code_keeps_its_lines_and_its_indentation():
    code = ("def lines(self):", "    for line in self.rows:", "        yield line", "    return")
    assert into_text(picture(*code)) == "\n".join(code)


def test_a_list_and_short_messages_keep_their_lines():
    assert into_text(picture("1. milk and bread", "2. eggs", "3. rice")) == "1. milk and bread\n2. eggs\n3. rice"
    assert into_text(picture("see you there at eight", "ok", "bring a coat")) == "see you there at eight\nok\nbring a coat"


def test_a_gap_is_a_new_paragraph():
    rows = picture("the first part goes on and", "on until here.", "", "", "the second one starts here", "and ends.")
    assert into_text(rows) == "the first part goes on and on until here.\nthe second one starts here and ends."


def test_pieces_of_one_row_are_put_side_by_side_whatever_order_they_come_in():
    left, right, below = Line("Total:", 0, 0, 60, 20), Line("42", 200, 2, 220, 21), Line("Paid", 0, 30, 40, 50)
    assert into_text([below, right, left]) == "Total: 42\nPaid"


def test_nothing_read_is_no_text():
    assert into_text([]) == ""
    assert into_text(picture("hello")) == "hello"
