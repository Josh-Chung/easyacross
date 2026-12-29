"""Pictures of text whose words are known, drawn as Kindle, VS Code and chat apps show it (docs/screen-lookup.md)."""

import html
import re

import numpy as np
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QTextDocument

LIGHT, DARK, SEPIA = ("#222222", "#ffffff"), ("#c8c8c8", "#000000"), ("#5b4636", "#f4ecd8")
EDITOR, BUBBLE, NIGHT = ("#d4d4d4", "#1e1e1e"), ("#111111", "#95ec69"), ("#dddddd", "#2c2c2c")

BOOK = [
    "It was the best of times, it was the worst of times, it was the age of wisdom, it was the age of foolishness, it "
    "was the epoch of belief, it was the epoch of incredulity, it was the season of Light, it was the season of Darkness.",
    "“Well,” said Mr. Dashwood, “if you insist, I shan't argue: the 1st of May, then, at No. 12—not a day later!” She "
    "laughed; it cost £3,500 (roughly $4,410), he'd said."]
CHINESE_BOOK = [
    "学而时习之，不亦说乎？有朋自远方来，不亦乐乎？人不知而不愠，不亦君子乎？温故而知新，可以为师矣。学而不思则罔，思而不学则殆。"
    "知之为知之，不知为不知，是知也。",
    "他说：“2008年以后，世界变了。”《比特币白皮书》只有九页，却改变了许多人对货币的看法；至于它能走多远，谁也说不准……"]
CODE = [
    'def read_ready(self) -> np.ndarray:\n    """Everything that waits; never blocks."""\n    if self.given >= 10 and '
    'not_done[0]:\n        return {"key": None, "rate": 0.5}\n    for i, x in enumerate(items):\n        total += x ** 2 '
    '/ (i + 1)',
    '# 先检查剪贴板，再决定是否复制 selection\nresult = lookup(text, language="zh-Hans")  # 返回译文\nif not result:\n    raise '
    'ValueError("没有找到文字")  # 不要静默失败',
    "error: Uncaught TypeError: Cannot read properties of undefined (reading 'map')\n    at renderList "
    "(src/components/List.tsx:42:17)\nwarning: 3 unused variables; run `npm run lint -- --fix`"]
CHAT = ["hey, are we still on for tmrw at 3:30pm? I'll bring the docs :) let me know if that doesn't work"]
CHINESE_CHAT = [
    "明天下午三点半开会，记得把合同带上。对了，BTC 今天涨了 5%，你看到了吗？",
    "这个 PR 我 review 过了，LGTM！但是 CI 还没跑完，等 build 绿了再 merge 吧。"]


def _looks(texts, font, pixels, width, *colours):
    """Each text in each pair of colours, and once at 150% display scale."""
    return [(text, font, pixels, width, pair) for text in texts for pair in colours] + [
        (text, font, pixels * 3 // 2, width * 3 // 2, colours[0]) for text in texts]


KINDS = {
    "Kindle": _looks(BOOK, "Georgia", 18, 620, LIGHT, DARK, SEPIA) + _looks(CHINESE_BOOK, "SimSun", 18, 620, LIGHT, DARK, SEPIA),
    "VS Code": _looks(CODE, "Consolas", 14, 760, EDITOR, LIGHT),
    "chat": _looks(CHAT, "Segoe UI", 14, 420, BUBBLE, NIGHT) + _looks(CHINESE_CHAT, "Microsoft YaHei", 14, 420, LIGHT, NIGHT),
}


def drawn(text: str, font: str, pixels: int, width: int, colours: tuple[str, str]) -> np.ndarray:
    """The text as a program would show it, wrapped at width: rows of blue-green-red pixels, their own copy."""
    letters = QFont(font)
    letters.setPixelSize(pixels)
    page = QTextDocument()
    page.setDefaultFont(letters)
    words = html.escape(text).replace("\n", "<br>")
    page.setHtml(f"<p style='white-space:pre-wrap; color:{colours[0]}'>{words}</p>")
    page.setTextWidth(width)
    picture = QImage(width + 20, int(page.size().height()) + 20, QImage.Format.Format_RGB32)
    picture.fill(QColor(colours[1]))
    painter = QPainter(picture)
    painter.translate(10, 10)
    page.drawContents(painter)
    painter.end()
    picture = picture.convertToFormat(QImage.Format.Format_BGR888)
    rows = np.frombuffer(picture.constBits(), np.uint8).reshape(picture.height(), picture.bytesPerLine())
    return rows[:, :picture.width() * 3].reshape(picture.height(), picture.width(), 3).copy()


def share_right(meant: str, read: str) -> float:
    """The part of the characters that is right. Spaces do not count, nor does a wide mark for a narrow one."""
    meant, read = (_plain(text) for text in (meant, read))
    before = list(range(len(read) + 1))
    for count, wanted in enumerate(meant, 1):
        now = [count]
        for place, got in enumerate(read, 1):
            now.append(min(now[-1] + 1, before[place] + 1, before[place - 1] + (wanted != got)))
        before = now
    return 1 - before[-1] / len(meant)


def _plain(text: str) -> str:
    text = re.sub(r"\s", "", text).replace("…", "...")
    return text.translate(str.maketrans("，。？！：；（）“”‘’—", ",.?!:;()\"\"''-"))
