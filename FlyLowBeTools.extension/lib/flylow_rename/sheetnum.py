# -*- coding: utf-8 -*-
"""Make a sheet number unique. Pure Python.

Revit needs every sheet number in a project to be different. When a number
is already taken, one of three modes finds the next free one:

    letter  A101 -> A101a, A101b ... (A101a -> A101b)
    point   A101 -> A101.1, A101.2 ... (A101.1 -> A101.2)
    next    A101 -> A102, A103 ... keeping zero padding (A099 -> A100)

Numbers are compared ignoring case, like Revit.
"""
import re

MODES = ("letter", "point", "next")
LIMIT = 10000

_LETTER_END = re.compile(r"^(.*\d)([a-z])$")
_POINT_END = re.compile(r"^(.*)\.(\d+)$")
_DIGITS_END = re.compile(r"^(.*?)(\d+)(\D*)$")


def _letters(n):
    """0 -> a, 25 -> z, 26 -> aa, 27 -> ab ..."""
    text = u""
    n += 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        text = u"abcdefghijklmnopqrstuvwxyz"[rem] + text
    return text


def _candidates(number, mode):
    if mode == "letter":
        match = _LETTER_END.match(number)
        if match:
            base, start = match.group(1), ord(match.group(2)) - ord("a") + 1
        else:
            base, start = number, 0
        for i in range(start, start + LIMIT):
            yield base + _letters(i)
    elif mode == "point":
        match = _POINT_END.match(number)
        if match:
            base, start = match.group(1), int(match.group(2)) + 1
        else:
            base, start = number, 1
        for i in range(start, start + LIMIT):
            yield u"{0}.{1}".format(base, i)
    else:
        match = _DIGITS_END.match(number)
        if match:
            head, digits, tail = match.groups()
            start, width = int(digits) + 1, len(digits)
        else:
            head, tail, start, width = number, u"", 1, 1
        for i in range(start, start + LIMIT):
            yield u"{0}{1}{2}".format(head, u"{0}".format(i).zfill(width),
                                      tail)


def next_free(number, taken, mode="letter"):
    """`number` if it's free, else the first free candidate for `mode`.

    taken is a set of lower-cased numbers. Returns None if nothing free is
    found within LIMIT tries (only possible with absurd inputs).
    """
    if number.lower() not in taken:
        return number
    if mode not in MODES:
        mode = "letter"
    for candidate in _candidates(number, mode):
        if candidate.lower() not in taken:
            return candidate
    return None
