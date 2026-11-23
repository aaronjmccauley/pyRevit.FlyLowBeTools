"""Excel-style fill series for the fill handle. Pure Python, 2/3 compatible.

Rules (as Excel's fill handle):
- One cell of text ending in a number ("D-101") counts up: D-102, D-103...
- Two or more cells with a constant step (1, 3 or D-1, D-3) continue it.
- One plain number copies; holding Ctrl swaps copy and series.
- Anything else (text, lengths, Yes/No, uneven steps) repeats the pattern.
Filling up or left continues the series backwards.
"""
import re

from schedule_editor import values as V

_PLAIN = re.compile(r"^\s*(-?)(\d+)\s*$")
_TEXT_NUMBER = re.compile(r"^(.*?)(\d+)(\D*)$")


def _parse(spec, kind):
    """(class, prefix, number, suffix, pad) for a value spec, or None.

    class is "plain" for a number on its own, "text" for text ending in one.
    """
    if kind not in (V.KIND_INTEGER, V.KIND_STRING):
        return None
    if spec[0] == "raw" and kind == V.KIND_INTEGER and spec[1] == kind:
        return ("plain", u"", int(spec[2]), u"", 0)
    text = spec[2] if spec[0] == "raw" and spec[1] == V.KIND_STRING else (
        spec[3] if spec[0] == "raw" else spec[1])
    text = text or u""
    match = _PLAIN.match(text)
    if match:
        digits = match.group(2)
        pad = len(digits) if digits.startswith(u"0") and len(digits) > 1 else 0
        number = int(digits) * (-1 if match.group(1) else 1)
        return ("plain", u"", number, u"", pad)
    if kind != V.KIND_STRING:
        return None
    match = _TEXT_NUMBER.match(text)
    if match:
        digits = match.group(2)
        pad = len(digits) if digits.startswith(u"0") and len(digits) > 1 else 0
        return ("text", match.group(1), int(digits), match.group(3), pad)
    return None


def _format(kind, parts, number):
    cls, prefix, _, suffix, pad = parts
    if cls == "text" and number < 0:
        return None
    digits = u"{0}".format(abs(number))
    if pad:
        digits = digits.zfill(pad)
    if number < 0:
        digits = u"-" + digits
    if kind == V.KIND_INTEGER:
        return ("raw", V.KIND_INTEGER, number, u"{0}".format(number))
    text = prefix + digits + suffix
    return ("raw", V.KIND_STRING, text, text)


def line_filler(specs, kind, invert=False):
    """Return value_at(k): the spec for offset k along one fill line.

    `specs` are the source cells of the line in order; k = 0 is the first
    source cell and may be negative (filling up or left). `invert` is the
    Ctrl modifier.
    """
    n = len(specs)

    def copy(k):
        return specs[k % n]

    parsed = [_parse(spec, kind) for spec in specs]
    if any(p is None for p in parsed):
        return copy
    classes = set(p[0] for p in parsed)
    if len(classes) != 1:
        return copy
    cls = classes.pop()
    if cls == "text" and len(set((p[1], p[3]) for p in parsed)) != 1:
        return copy

    numbers = [p[2] for p in parsed]
    if n == 1:
        series = (cls == "text") != invert
        step = 1
    else:
        steps = set(b - a for a, b in zip(numbers, numbers[1:]))
        series = len(steps) == 1 and not invert
        step = steps.pop() if len(steps) == 1 else 0
    if not series:
        return copy

    first, template = numbers[0], parsed[0]

    def value_at(k):
        return _format(kind, template, first + step * k) or copy(k)

    return value_at
