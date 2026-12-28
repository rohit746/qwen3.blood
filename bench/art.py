"""Draws the header of the README, assets/header.svg.

The name is drawn as veins. Below it, the GPU and the CPU are two vessels that join into one,
as they do when the engine reads a prompt.
"""
import os

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
NAME, WIDTH, HEIGHT, GAP = "qwen3.blood", 1000, 310, 26
# Each letter: its width, and a path from its left edge. The baseline is at 150, the x-height at 90.
RING = "M{b},120a30 30 0 1 1 -60 0a30 30 0 1 1 60 0"
LETTERS = {
    "q": (60, RING + "M{b},90V182"),
    "w": (80, "M{a},90V130a20 20 0 0 0 40 0V90M{m},130a20 20 0 0 0 40 0V90"),
    "e": (60, "M{a},120H{b}A30 30 0 1 0 {e},141.2"),
    "n": (60, "M{a},150V90M{a},120a30 30 0 0 1 60 0V150"),
    "3": (48, "M{t},72a21 21 0 1 1 18 31a23.5 23.5 0 1 1 -21 34"),
    ".": (22, ""),
    "b": (60, "M{a},60V150" + RING),
    "l": (0, "M{a},60V150"),
    "o": (60, RING),
    "d": (60, RING + "M{b},60V150"),
}
GPU = "M-10,220H250C340,220 350,248 440,248"
CPU = "M-10,276H250C340,276 350,248 440,248"
TRUNK = "M440,248H1010"
CAPILLARIES = ("M-10,60C120,20 180,60 300,24S560,40 700,-10", "M1010,96C900,60 860,30 760,34S560,20 480,-10",
               "M560,320C640,284 720,300 800,276S940,290 1010,262", "M-10,150C30,140 40,110 70,-10")
CSS = """<style>
.cells { animation: flow 1.6s linear infinite }
.slow { animation-duration: 2.6s }
@keyframes flow { to { stroke-dashoffset: -52 } }
.drop { animation: beat 1.6s ease-in-out infinite; transform-origin: center; transform-box: fill-box }
@keyframes beat { 0%, 40%, 100% { transform: scale(1) } 12% { transform: scale(1.16) } 24% { transform: scale(.98) } }
@media (prefers-reduced-motion: reduce) { .cells, .drop { animation: none } }
</style>"""


def main():
    x = (WIDTH - sum(LETTERS[c][0] for c in NAME) - GAP * (len(NAME) - 1)) / 2
    word, drop, tail = "", "", ""
    for c in NAME:
        w, path = LETTERS[c]
        if c == ".":
            drop = f'<path class="drop" d="M{x + 11:g},112C{x + 16:g},124 {x + 24:g},131 {x + 24:g},142A13 13 0 0 1 {x - 2:g},142C{x - 2:g},131 {x + 6:g},124 {x + 11:g},112z" fill="#fff1ec"/>'
        if c == "q": tail = f"M{x + w:g},176C{x + w:g},206 {x + w + 16:g},220 {x + w + 56:g},220"
        word += path.format(a=f"{x:g}", b=f"{x + w:g}", m=f"{x + 40:g}", e=f"{x + 51.2:g}", t=f"{x + 6:g}")
        x += w + GAP

    # The walls of all veins come first and the blood after them, so that joints have no seams.
    veins = ((GPU + CPU + tail, 9, "cells slow"), (TRUNK, 14, "cells"), (word, 17, "cells"))
    layer = lambda path, color, width, more="": f'<path d="{path}" stroke="{color}" stroke-width="{width:g}"{more}/>'
    drawn = [layer(path, "#5c0a19", size + 5) for path, size, _ in veins]
    drawn += [layer(path, "url(#blood)", size) for path, size, _ in veins]
    drawn += [layer(path, "#ff8a8f", size * .22, ' opacity=".35"') for path, size, _ in veins]
    drawn += [layer(path, "#ffd9d2", size * .42, f' class="{cells}" stroke-dasharray="0 52" opacity=".9"') for path, size, cells in veins]

    label = lambda text, y: f'<text x="24" y="{y}" font-size="12" font-weight="700" letter-spacing="2" fill="#c98b90" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">{text}</text>'
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img"><title>{NAME}</title>{CSS}',
           '<defs><linearGradient id="blood" gradientUnits="userSpaceOnUse" x1="0" y1="50" x2="1000" y2="260"><stop stop-color="#ff4d55"/><stop offset=".5" stop-color="#df1f38"/><stop offset="1" stop-color="#a80f2c"/></linearGradient>',
           '<radialGradient id="room" cx=".5" cy=".42" r=".75"><stop stop-color="#3a0b16"/><stop offset="1" stop-color="#12050a"/></radialGradient>',
           f'<clipPath id="card"><rect width="{WIDTH}" height="{HEIGHT}" rx="22"/></clipPath></defs>',
           f'<g clip-path="url(#card)"><rect width="{WIDTH}" height="{HEIGHT}" fill="url(#room)"/>',
           '<g fill="none" stroke-linecap="round" stroke-linejoin="round">',
           f'<path d="{"".join(CAPILLARIES)}" stroke="#7a1426" stroke-width="3" opacity=".45"/>',
           *drawn, "</g>", drop,
           label("GPU", 204), label("CPU", 260), "</g></svg>"]
    with open(os.path.join(ASSETS, "header.svg"), "w") as f: f.write("\n".join(out) + "\n")


if __name__ == "__main__": main()
