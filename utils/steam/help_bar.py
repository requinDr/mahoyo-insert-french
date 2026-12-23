"""Rectangles of the words of the help bars (keys at the bottom right of the menus).

The engine draws a bar from right to left with pictures of the keys (help_key.cbg) and words
taken in help_txt_en.cbg, whose rectangles (left, top, right, bottom) are in a table of
.rdata; the width of a rectangle is the room its word takes in the bar. The words of
help_txt_fr.png (drawn by utils/images/help_words.py) have their own rectangles, given with
them in sources/image-texts.json; version.dll puts them in the table (rdata_fr.bin in the
archive).
"""
import json
import struct
from pathlib import Path

IMAGE_TEXTS = Path(__file__).resolve().parents[2] / "sources" / "image-texts.json"

ENGLISH = [
	(8, 8, 60, 36), (72, 8, 107, 36), (120, 8, 177, 36), (184, 8, 254, 36), (263, 8, 309, 36), (318, 8, 396, 36),
	(404, 8, 462, 36), (8, 44, 60, 72), (84, 44, 136, 72), (160, 44, 298, 72), (310, 44, 412, 72), (8, 80, 123, 108),
	(164, 80, 287, 108), (308, 80, 438, 108), (8, 116, 180, 144), (194, 116, 349, 144), (364, 116, 428, 144),
	(8, 152, 289, 180), (122, 188, 234, 216), (8, 188, 110, 216), (246, 188, 376, 216), (390, 188, 438, 216),
	(8, 224, 138, 252), (146, 224, 201, 252),
]


def data_patches() -> bytes:
	with open(IMAGE_TEXTS, encoding="utf-8") as f:
		words = json.load(f)["help_words"]["help_txt"]
	if len(words) != len(ENGLISH):
		raise ValueError(f"help_words: {len(words)} words instead of {len(ENGLISH)}")
	before = b"".join(struct.pack("<4i", *box) for box in ENGLISH)
	after = b"".join(struct.pack("<4i", *word[1:]) for word in words)
	return struct.pack("<I", len(before)) + before + after
