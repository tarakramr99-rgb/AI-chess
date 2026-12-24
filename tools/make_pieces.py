"""Save the pieces and the banner of the README as pictures: python3 tools/make_pieces.py"""
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STYLE = {"cut": 'fill="none" stroke="#4b4842" stroke-width="1.6" stroke-linecap="round"', "dot": 'fill="#4b4842" stroke="none"'}

with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
    page = f.read()
shapes = dict(re.findall(r'<symbol id="(\w+)" viewBox="0 0 48 48">(.*?)</symbol>', page))
colours = dict(re.findall(r'(?s)(<linearGradient id="(?:ivory|gold)".*?</linearGradient>)()', page))
party = []
for name in ("pawn", "knight", "bishop", "rook", "queen", "king"):
    colour = "gold" if name == "king" else "ivory"
    body = shapes[name].replace('<use href="#base"/>', shapes["base"])
    for k, v in STYLE.items():
        body = body.replace('class="%s"' % k, v)
    with open(os.path.join(ROOT, "docs", "pieces", name + ".svg"), "w", encoding="utf-8") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48"><defs>%s</defs>'
                '<g fill="url(#%s)" stroke="#4b4842" stroke-width="1.5" stroke-linejoin="round">%s</g></svg>\n' % (
                    next(c for c in colours if 'id="%s"' % colour in c), colour, body))
    party.append('<g transform="translate(%d 178) scale(2.5)" fill="url(#%s)" stroke="#4b4842" stroke-width="1.5" stroke-linejoin="round"%s>%s</g>' % (
        len(party) * 160 + 180, colour, ' opacity=".5"' if name == "king" else "", body))

board = "".join('<rect x="%d" y="%d" width="80" height="80" fill="#%s"/>' % (x * 80, y * 80 + 160, "739552" if (x + y) % 2 else "ebecd0") for x in range(16) for y in range(2))
font = "font-family=\"Segoe UI,-apple-system,Helvetica,Arial,sans-serif\" text-anchor=\"middle\""
with open(os.path.join(ROOT, "docs", "banner.svg"), "w", encoding="utf-8") as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 320" role="img" aria-label="AI-chess: find the missing king"><defs>%s'
            '<clipPath id="r"><rect width="1280" height="320" rx="18"/></clipPath></defs><g clip-path="url(#r)"><rect width="1280" height="320" fill="#262421"/>%s'
            '<text x="640" y="82" fill="#fff" font-size="64" font-weight="800" %s>AI-chess</text>'
            '<text x="640" y="128" fill="#cfcac2" font-size="26" %s>Understand AI coding, one chess move at a time. Can you find the missing king?</text>%s'
            '<text x="1092" y="212" fill="#8f3a2d" font-size="44" font-weight="800" %s>?</text></g></svg>\n' % ("".join(colours), board, font, font, "".join(party), font))
