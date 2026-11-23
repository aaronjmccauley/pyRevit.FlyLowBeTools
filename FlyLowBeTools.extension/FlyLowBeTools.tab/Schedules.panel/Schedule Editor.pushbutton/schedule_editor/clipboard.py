"""Excel-compatible tab-delimited clipboard text. Pure Python.

Excel writes rows separated by CRLF with a trailing CRLF, cells separated by
tabs, and wraps a cell in double quotes when it contains a tab, newline or
quote (doubling inner quotes).
"""


def parse_tsv(text):
    """Parse clipboard text into a list of rows (lists of strings)."""
    if text is None:
        return []
    text = text.replace(u"\r\n", u"\n").replace(u"\r", u"\n")
    if text.endswith(u"\n"):
        text = text[:-1]
    if text == u"":
        return [[u""]]

    rows, row, cell = [], [], []
    i, n = 0, len(text)
    at_cell_start = True
    in_quotes = False
    while i < n:
        ch = text[i]
        if in_quotes:
            if ch == u'"':
                if i + 1 < n and text[i + 1] == u'"':
                    cell.append(u'"')
                    i += 1
                else:
                    in_quotes = False
            else:
                cell.append(ch)
        elif ch == u'"' and at_cell_start:
            in_quotes = True
            at_cell_start = False
        elif ch == u"\t":
            row.append(u"".join(cell))
            cell = []
            at_cell_start = True
        elif ch == u"\n":
            row.append(u"".join(cell))
            rows.append(row)
            row, cell = [], []
            at_cell_start = True
        else:
            cell.append(ch)
            at_cell_start = False
        i += 1
    row.append(u"".join(cell))
    rows.append(row)

    width = max(len(r) for r in rows)
    return [r + [u""] * (width - len(r)) for r in rows]


def _quote(cell):
    cell = cell if cell is not None else u""
    if any(c in cell for c in (u"\t", u"\n", u"\r", u'"')):
        return u'"' + cell.replace(u'"', u'""') + u'"'
    return cell


def format_tsv(rows):
    """Format rows as Excel clipboard text (CRLF rows, trailing CRLF)."""
    return u"".join(u"\t".join(_quote(c) for c in row) + u"\r\n"
                    for row in rows)
