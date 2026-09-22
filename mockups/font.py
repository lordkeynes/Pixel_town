"""A 3x5 variable-width pixel font, just big enough for shop signs.

The first pass faked signage with evenly spaced dots, and every storefront
ended up wearing the same meaningless barcode. Actual letterforms are what
make a row of buildings read as a *town* rather than as coloured slabs, and
at 3x5 a six-letter word still fits inside a 34px storefront.

M, N and W get a fourth/fifth column — at three pixels wide their diagonals
collapse into each other and every one of them renders as the same blob.
"""

GLYPHS = {
    'A': ('.X.', 'X.X', 'XXX', 'X.X', 'X.X'),
    'B': ('XX.', 'X.X', 'XX.', 'X.X', 'XX.'),
    'C': ('.XX', 'X..', 'X..', 'X..', '.XX'),
    'D': ('XX.', 'X.X', 'X.X', 'X.X', 'XX.'),
    'E': ('XXX', 'X..', 'XX.', 'X..', 'XXX'),
    'F': ('XXX', 'X..', 'XX.', 'X..', 'X..'),
    'G': ('.XX', 'X..', 'X.X', 'X.X', '.XX'),
    'H': ('X.X', 'X.X', 'XXX', 'X.X', 'X.X'),
    'I': ('XXX', '.X.', '.X.', '.X.', 'XXX'),
    'J': ('.XX', '..X', '..X', 'X.X', '.X.'),
    'K': ('X.X', 'X.X', 'XX.', 'X.X', 'X.X'),
    'L': ('X..', 'X..', 'X..', 'X..', 'XXX'),
    'M': ('X...X', 'XX.XX', 'X.X.X', 'X...X', 'X...X'),
    'N': ('X..X', 'XX.X', 'X.XX', 'X..X', 'X..X'),
    'O': ('XXX', 'X.X', 'X.X', 'X.X', 'XXX'),
    'P': ('XX.', 'X.X', 'XX.', 'X..', 'X..'),
    'Q': ('XXX', 'X.X', 'X.X', 'XXX', '..X'),
    'R': ('XX.', 'X.X', 'XX.', 'X.X', 'X.X'),
    'S': ('.XX', 'X..', '.X.', '..X', 'XX.'),
    'T': ('XXX', '.X.', '.X.', '.X.', '.X.'),
    'U': ('X.X', 'X.X', 'X.X', 'X.X', 'XXX'),
    'V': ('X.X', 'X.X', 'X.X', 'X.X', '.X.'),
    'W': ('X...X', 'X...X', 'X.X.X', 'XX.XX', 'X...X'),
    'X': ('X.X', 'X.X', '.X.', 'X.X', 'X.X'),
    'Y': ('X.X', 'X.X', '.X.', '.X.', '.X.'),
    'Z': ('XXX', '..X', '.X.', 'X..', 'XXX'),
    '0': ('XXX', 'X.X', 'X.X', 'X.X', 'XXX'),
    '1': ('.X.', 'XX.', '.X.', '.X.', 'XXX'),
    '2': ('XX.', '..X', '.X.', 'X..', 'XXX'),
    '3': ('XXX', '..X', '.XX', '..X', 'XXX'),
    '4': ('X.X', 'X.X', 'XXX', '..X', '..X'),
    '5': ('XXX', 'X..', 'XX.', '..X', 'XX.'),
    '6': ('.XX', 'X..', 'XXX', 'X.X', 'XXX'),
    '7': ('XXX', '..X', '.X.', '.X.', '.X.'),
    '8': ('XXX', 'X.X', 'XXX', 'X.X', 'XXX'),
    '9': ('XXX', 'X.X', 'XXX', '..X', 'XX.'),
    '&': ('.X.', 'X.X', '.X.', 'X.X', '.XX'),
    '.': ('.', '.', '.', '.', 'X'),
    "'": ('X', 'X', '.', '.', '.'),
    '-': ('...', '...', 'XXX', '...', '...'),
    ' ': ('.', '.', '.', '.', '.'),
}

GAP = 1


def width(s):
    s = s.upper()
    return sum(len(GLYPHS.get(c, GLYPHS[' '])[0]) + GAP for c in s) - GAP


def draw(cv, s, x, y, colour, shadow=None):
    """Draw `s` with its top-left at (x, y). `shadow` offsets a darker copy
    one pixel down-right, which is what keeps light text legible against a
    mid-tone sign board."""
    s = s.upper()
    if shadow is not None:
        _blit(cv, s, x + 1, y + 1, shadow)
    _blit(cv, s, x, y, colour)


def _blit(cv, s, x, y, colour):
    for ch in s:
        g = GLYPHS.get(ch, GLYPHS[' '])
        for j, row in enumerate(g):
            for i, k in enumerate(row):
                if k == 'X':
                    cv.put(x + i, y + j, colour)
        x += len(g[0]) + GAP


def draw_centered(cv, s, cx, y, colour, shadow=None):
    draw(cv, s, cx - width(s) // 2, y, colour, shadow)
