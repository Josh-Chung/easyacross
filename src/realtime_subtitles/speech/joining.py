"""Two recordings of the same words made into one (docs/natural-voice.md F3): the end of a part and the start of the
next say a few words twice, and the sound changes from the one to the other inside those words, where the two are
most alike in sound and pitch. So no word is lost or said twice, and the change is hard to hear (Josh, 2027-01-02).
"""

import numpy as np

STEP_SECONDS, WINDOW_SECONDS = 0.01, 0.04
BLEND_SECONDS = 0.012  # to each side of the change
BANDS = 26
WAITING_COSTS = 0.15  # one recording going on while the other waits: they seldom differ much in pace
LEAST_SHARE = 0.4  # of the next part's start: the shared words reach at least this far into it
NO_PITCH_COSTS, PITCH_WEIGHT = 3.0, 0.5  # in semitones, when only one of the two has a pitch; against the sound


def _frames(sound: np.ndarray, rate: int) -> np.ndarray:
    size, step = round(WINDOW_SECONDS * rate), round(STEP_SECONDS * rate)
    return np.lib.stride_tricks.sliding_window_view(sound, size)[::step]


def _spectra(frames: np.ndarray, rate: int) -> np.ndarray:
    size = frames.shape[1]
    power = np.abs(np.fft.rfft(frames * np.hanning(size))) ** 2
    at, edges = np.fft.rfftfreq(size, 1 / rate), np.geomspace(100, 8000, BANDS + 1)
    wide = rate / size + 1
    return np.log(np.stack([power[:, (at >= low) & (at < max(high, low + wide))].mean(axis=1)
                            for low, high in zip(edges, edges[1:])], axis=1) + 1e-4)


def _pitch(frame: np.ndarray, rate: int) -> float:
    """In Hz; 0 where there is none, as in "s" or a pause."""
    frame = frame - frame.mean()
    alike = np.correlate(frame, frame, "full")[len(frame) - 1:]
    low, high = rate // 400, rate // 100
    best = low + int(alike[low:high].argmax())
    return rate / best if alike[0] > 0.5 and alike[best] > 0.5 * alike[0] else 0.0


def _semitones(one: float, other: float) -> float:
    if one and other:
        return abs(float(np.log2(one / other))) * 12
    return NO_PITCH_COSTS if one or other else 0.0


def _same_moments(apart: np.ndarray) -> list[tuple[int, int]]:
    """Which step of the one is which of the other. The one may begin with more than is shared, the other end with more."""
    rows, columns = apart.shape
    cost, came = np.full((rows, columns), np.inf), np.zeros((rows, columns), dtype=np.int8)
    cost[:, 0] = apart[:, 0]
    for row in range(1, rows):
        for column in range(1, columns):
            ways = cost[row - 1, column - 1], cost[row - 1, column] + WAITING_COSTS, cost[row, column - 1] + WAITING_COSTS
            came[row, column] = way = ways.index(min(ways))
            cost[row, column] = ways[way] + apart[row, column]
    least = int(columns * LEAST_SHARE)
    row, column = rows - 1, least + int((cost[-1, least:] / (np.arange(least, columns) + columns / 6)).argmin())
    path = []
    while row > 0 and column > 0:
        path.append((row, column))
        way = came[row, column]
        row, column = row - (way != 2), column - (way != 1)
    return path[::-1]


def join(held: np.ndarray, following: np.ndarray, rate: int, shared_seconds: float) -> np.ndarray:
    """held, which ends with the shared words, going over into following, which begins with them for shared_seconds."""
    start = following[:round((shared_seconds * 1.5 + 0.3) * rate)]
    ends, starts = _frames(held, rate), _frames(start, rate)
    one, other = _spectra(ends, rate), _spectra(starts, rate)
    apart = np.sqrt(((one[:, None] - other[None]) ** 2).mean(axis=2))
    path = _same_moments(apart)
    inner = path[len(path) // 4:max(len(path) * 3 // 4, len(path) // 4 + 1)]  # the edges of a part sound least natural

    def unlike(place: tuple[int, int]) -> float:
        row, column = place
        near = [apart[row + by, column + by] for by in (-2, -1, 0, 1, 2)
                if 0 <= row + by < len(ends) and 0 <= column + by < len(starts)]
        return sum(near) / len(near) + PITCH_WEIGHT * _semitones(_pitch(ends[row], rate), _pitch(starts[column], rate))

    row, column = min(inner, key=unlike)
    step, half, blend = round(STEP_SECONDS * rate), round(WINDOW_SECONDS * rate) // 2, round(BLEND_SECONDS * rate)
    leave, enter = row * step + half, column * step + half
    rising = np.linspace(0, 1, 2 * blend, dtype=np.float32)
    return np.concatenate([held[:leave - blend],
                           held[leave - blend:leave + blend] * (1 - rising) + following[enter - blend:enter + blend] * rising,
                           following[enter + blend:]])
