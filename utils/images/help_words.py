"""Words of the help bars (help_txt): a sheet of words, each in its own rectangle. The French
ones have other widths than the English ones, so they have their own rectangles, which the
engine is given by the patch (utils/steam/help_bar.py)."""
import numpy as np
from scipy import ndimage

from utils.images.effects import over
from utils.images.fonts import size_for_height
from utils.images.game import GameImage
from utils.images.text import MIN_TRACKING, TextLayer, first_letter, fit_lines
from utils.steam.help_bar import ENGLISH

FONT = 'helvetica'
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
LEFT = 1   # px between the left edge of a rectangle and its word, as in English
RIGHT = 7  # px left free on the right: the gap with the picture of the next key


def _cells(pixels: np.ndarray, boxes) -> list[np.ndarray]:
	return [pixels[top:bottom, left:right] for left, top, right, bottom in boxes]


def _letters(cell: np.ndarray) -> np.ndarray:
	return cell[..., :3].mean(-1) * cell[..., 3] / 255 > 140


def _fit_shadow(cells: list[np.ndarray]) -> tuple[tuple[int, int], float, float]:
	"""Offset (down, right), blur and opacity of the black shadow of the English words."""
	best = None
	for down in range(4):
		for right in range(4):
			for sigma in (0.0, 0.5, 1.0):
				wanted, given = [], []
				for cell in cells:
					white = np.where(cell[..., :3].mean(-1) > 200, cell[..., 3] / 255, 0)
					black = cell[..., :3].mean(-1) < 20
					shadow = ndimage.shift(white, (down, right), order=0)
					shadow = ndimage.gaussian_filter(shadow, sigma) if sigma else shadow
					wanted.append(np.where(black, cell[..., 3] / 255, 0)[white == 0])
					given.append(shadow[white == 0])
				wanted, given = np.concatenate(wanted), np.concatenate(given)
				strength = (wanted * given).sum() / max((given ** 2).sum(), 1e-6)
				error = ((wanted - strength * given) ** 2).mean()
				if best is None or error < best[0]:
					best = (error, (down, right), sigma, strength)
	return best[1:]


def help_words(image: GameImage, config: list):
	"""config: [word, left, top, right, bottom] in the order of the table of the engine."""
	english = _cells(image.target, ENGLISH)
	offset, sigma, strength = _fit_shadow(english)
	letters = _letters(english[0])
	cap, baseline = first_letter(letters)
	size = size_for_height(FONT, cap)
	layer = TextLayer(image.width, image.height)
	for word, left, top, right, bottom in config:
		limit = right - left - LEFT - RIGHT
		_, _, [(mask, above)] = fit_lines([word], FONT, size, letters, cap, limit + 2, spacing=MIN_TRACKING)
		layer.paste(mask, above, left + LEFT, top + baseline)
	alpha = layer.alpha()
	shadow = ndimage.shift(alpha, offset, order=0)
	shadow = ndimage.gaussian_filter(shadow, sigma) if sigma else shadow
	result = over(np.zeros_like(image.target), BLACK, np.clip(shadow * strength, 0, 1))
	image.target = over(result, WHITE, alpha)
