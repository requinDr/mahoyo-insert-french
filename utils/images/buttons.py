"""Buttons drawn on an opaque background (tabs of the settings): a grid of cells, one
button per column, one state per row (normal, hovered…). The English image exists in the
other languages with the same buttons and another text, which shows where the English text
is; it is erased by continuing the button around it. Each label
is then written like its English one: centered, same height, letter spacing, color, glow."""
import numpy as np
from scipy import ndimage

from utils.images.effects import blur, fit_blur, over, ring
from utils.images.fonts import size_for_height
from utils.images.game import GameImage
from utils.images.text import TextLayer, first_letter, fit_lines

GLOW = 8     # extent of the glow around the letters (px)
BUTTON_ALPHA = 20  # the buttons may be half transparent, their surroundings are not drawn
BORDER = 4   # thickness of the frame of a button (px), never redrawn
MARGIN = 14  # px between a label that has to be reduced and the edges of its button


def _light(pixels):
	"""Brightness as displayed: the buttons may be half transparent."""
	return pixels[..., :3].sum(-1) * pixels[..., 3] / 255


def _erase_cell(cell, text):
	"""One cell without its text: inside the button, the band holding the text and its glow
	(from the top of the button, so that no seam crosses its gloss) is filled row by row
	between the button just left and just right of it: the button changes from top to
	bottom, hardly from left to right."""
	clean = cell.copy()
	inner = ndimage.binary_erosion(cell[..., 3] > BUTTON_ALPHA, iterations=BORDER)  # inside the frame
	text &= inner
	if not text.any():
		return clean
	rows, cols = np.flatnonzero(text.any(1)), np.flatnonzero(text.any(0))
	inside_rows, inside_cols = np.flatnonzero(inner.any(1)), np.flatnonzero(inner.any(0))
	x0 = max(cols[0] - GLOW, inside_cols[0] + 2)
	x1 = min(cols[-1] + 1 + GLOW, inside_cols[-1] - 1)
	t = (np.arange(x0, x1) - (x0 - 1)) / (x1 - x0 + 1)
	for y in range(inside_rows[0], min(rows[-1] + 1 + GLOW, inside_rows[-1] + 1)):
		left, right = cell[y, x0 - 1], cell[y, x1]
		clean[y, x0:x1] = left * (1 - t[:, None]) + right * t[:, None]
	return clean


def _glow(original, clean, letters):
	"""Color, blur and strength of the glow around light letters (None without a glow),
	measured as an opacity of its color over the background."""
	gain = _light(original) - _light(clean)
	around = ring(letters, 1, 12) & (gain > 15)
	if around.sum() <= 50:
		return None
	color = np.median(original[around & (gain > np.percentile(gain[around], 75))][:, :3], 0)
	span = np.maximum(color.sum() - _light(clean), 1)
	opacity = np.clip(gain / span, 0, 1)
	return color, *fit_blur(letters, opacity, ring(letters, 1, 12), np.arange(1.0, 8.0, 0.5))


def _label(original, clean, text):
	"""One cell redrawn: the new label with the color (light or dark) and the glow of the
	English one."""
	gain = _light(original) - _light(clean)
	dark = np.median(gain[np.abs(gain) > 0.5 * np.abs(gain).max()]) < 0  # dark text on a light button
	if dark:
		gain = -gain
		letters = gain > 0.5 * gain.max()
	else:
		letters = (gain > 0.5 * gain.max()) & (_light(original) > 600)
	cap, baseline = first_letter(letters)
	xs = np.flatnonzero(letters.any(0))
	center = (xs[0] + xs[-1] + 1) / 2
	# the button inside its cell: the columns at least half as opaque as its body (not the
	# thin glow around its frame)
	opacity = clean[..., 3].mean(0)
	button = np.flatnonzero(opacity > 0.5 * opacity.max())
	limit = 2 * min(center - button[0], button[-1] + 1 - center) - 2 * MARGIN
	_, _, [(mask, offset)] = fit_lines([text], 'helvetica', size_for_height('helvetica', cap), letters, cap, limit)
	layer = TextLayer(original.shape[1], original.shape[0])
	layer.paste_centered(mask, offset, center, baseline)
	alpha = layer.alpha()
	result = clean
	glow = None if dark else _glow(original, clean, letters)
	if glow:
		color, sigma, strength = glow
		result = over(result, color, blur(alpha, sigma, strength))
	return over(result, np.median(original[letters][:, :3], 0), alpha)


def glow_tabs(image: GameImage, config: dict):
	"""config: {"texts": label of each column, "states": number of rows}. Buttons whose
	states are side by side repeat their label in "texts", with "states": 1."""
	original = image.target
	# the English text: where the image differs from the same one in every other language
	text = np.min([np.abs(_light(original) - _light(o)) for o in image.language_variants()], 0) > 60
	columns, rows = len(config['texts']), config['states']
	width, height = image.width // columns, image.height // rows
	result = original.copy()
	for row in range(rows):
		for column, label in enumerate(config['texts']):
			cell = (slice(row * height, (row + 1) * height), slice(column * width, (column + 1) * width))
			found = text[cell].copy()
			if found.sum() < 50:  # same text as the other languages there: contrast with the button
				inner = original[cell][..., 3] > BUTTON_ALPHA
				found = np.abs(_light(original[cell]) - np.median(_light(original[cell])[inner])) > 60
			clean = _erase_cell(original[cell], found)
			result[cell] = _label(original[cell], clean, label)
	image.target = result


def tab_grid(image: GameImage, config: dict):
	"""Tabs of a menu: identical buttons, one per column, one state per row. The game swaps
	the rows on hover: the labels share one size and letter spacing, and each keeps the same
	place in every state.
	config: {"texts": label of each column, "states": number of rows, "left": x of the first
	column, "pitch": [width, height] of a cell} (px)."""
	columns, (width, height) = len(config['texts']), config['pitch']
	boxes = [[(slice(row * height, (row + 1) * height),
	           slice(config['left'] + column * width, config['left'] + (column + 1) * width))
	          for column in range(columns)] for row in range(config['states'])]
	original = image.target
	sources = [original] + image.language_variants()
	# the button alone: at every pixel, the darkest of all the copies (no text there)
	clean = []
	for row in boxes:
		copies = np.array([source[cell] for source in sources for cell in row])
		light = _light(copies)
		button = np.take_along_axis(copies, np.argmin(light, 0)[None, ..., None], 0)[0]
		# where most labels overlap, some glow is left. The gloss only fades from left to right:
		# whatever is brighter than the button on its left is glow
		covered = (light > light.min(0) + 25).mean(0) > 0.7
		rows, cols = np.flatnonzero(covered.any(1)), np.flatnonzero(covered.any(0))
		inside = (slice(rows[0] - GLOW, rows[-1] + GLOW), slice(cols[0] - 2 * GLOW, cols[-1] + 2 * GLOW))
		faded = np.minimum.accumulate(button[inside], 1)
		button[inside] = ndimage.gaussian_filter(faded, (0, 4, 0), mode='nearest')
		clean.append(button)
	# the first English label, in every state, gives the style
	english = [original[row[0]] for row in boxes]
	letters = [(_light(e) - _light(c) > 0.5 * (_light(e) - _light(c)).max()) & (_light(e) > 600)
	           for e, c in zip(english, clean)]
	caps, baselines = zip(*(first_letter(mask) for mask in letters))
	cap, baseline = float(np.median(caps)), float(np.median(baselines))
	button = np.flatnonzero(clean[0][..., 3].mean(0) > 0.5 * clean[0][..., 3].mean(0).max())
	center = (button[0] + button[-1] + 1) / 2
	_, _, lines = fit_lines(config['texts'], 'helvetica', size_for_height('helvetica', cap), letters[0], cap,
	                        len(button) - 2 * MARGIN, config.get('spacing'))
	alphas = []
	for mask, offset in lines:
		layer = TextLayer(width, height)
		layer.paste_centered(mask, offset, center, baseline)
		alphas.append(layer.alpha())
	result = original.copy()
	for row, e, c, mask in zip(boxes, english, clean, letters):
		glow = _glow(e, c, mask)
		for cell, alpha in zip(row, alphas):
			drawn = c
			if glow:
				color, sigma, strength = glow
				drawn = over(drawn, color, blur(alpha, sigma, strength))
			result[cell] = over(drawn, np.median(e[mask][:, :3], 0), alpha)
	image.target = result
