"""What counts as one unit of text, in any of the scripts the app hears (issue #2, docs/more-languages-prd.md F10).

A Chinese, Japanese or Korean character is a unit of its own; in every other
script a word or a number is. Cutting lines, the echo guard and the PC test's
error rate all count in these. For text in English and Chinese the units are
the ones used before more languages came.
"""

# A CJK ideograph, a kana (with the repeat and long-vowel marks) or a Hangul syllable
CHARACTER = r"\u3005-\u3007\u3041-\u3096\u30a1-\u30fa\u30fc-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7a3\uf900-\ufaff"
# Vowel signs and accents that Python does not count as letters: Latin, Arabic, Devanagari
MARKS = r"\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963"
# A run of any other script's letters and digits
LETTERS = rf"(?:(?![{CHARACTER}])[^\W_]|[{MARKS}])+"
