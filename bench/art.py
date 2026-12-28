"""Draws the header of the README: assets/header-light.svg and assets/header-dark.svg.

Every block is one of 16 reds, like the weights of the model, which are 4 bits each.
"""
import os, random

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
NAME, SIZE = "qwen3.blood", 12
LETTERS = {
    "q": [".....", ".....", ".####", "##.##", "##.##", "##.##", ".####", "...##", "...##"],
    "w": ["......", "......", "##.#.#", "##.#.#", "##.#.#", "##.#.#", ".#####"],
    "e": [".....", ".....", ".###.", "##.##", "#####", "##...", ".####"],
    "n": [".....", ".....", "####.", "##.##", "##.##", "##.##", "##.##"],
    "3": ["####.", "...##", "...##", ".###.", "...##", "...##", "####."],
    ".": ["..", "..", "..", "..", "..", "##", "##"],
    "b": ["##...", "##...", "####.", "##.##", "##.##", "##.##", "####."],
    "l": ["##", "##", "##", "##", "##", "##", "##"],
    "o": [".....", ".....", ".###.", "##.##", "##.##", "##.##", ".###."],
    "d": ["...##", "...##", ".####", "##.##", "##.##", "##.##", ".####"],
}
# Where blood runs down: column and row of its first block, and how many blocks stay in place.
DRIPS = ((4, 9, 1), (10, 7, 2), (19, 7, 1), (27, 7, 2), (34, 7, 1), (50, 7, 2), (59, 7, 1))
CSS = """<style>
@keyframes fall { 0%, 55% { transform: translateY(0); opacity: 0 } 58% { opacity: 1 } 92% { opacity: 1 } 100% { transform: translateY(36px); opacity: 0 } }
.d { opacity: 0; animation: fall 5s ease-in infinite }
@media (prefers-reduced-motion: reduce) { .d { animation: none } }
</style>"""


def red(level):
    """Color `level` of 16, from dark to bright."""
    low, high = (122, 10, 26), (240, 62, 80)
    return "#" + "".join(f"{round(a + (b - a) * level / 15):02x}" for a, b in zip(low, high))


def header(dot):
    rng, out, left = random.Random(4), [], 0
    for letter in NAME:
        rows = LETTERS[letter]
        for r, row in enumerate(rows):
            for c, on in enumerate(row):
                if on == "#":
                    fill = dot if letter == "." else red(rng.randint(3, 15))
                    out.append(f'<rect x="{(left + c) * SIZE}" y="{8 + r * SIZE}" width="10" height="10" rx="2" fill="{fill}"/>')
        left += len(rows[0]) + 1
    width = left * SIZE - SIZE - 2
    # Thinner blocks run down below a few letters, and drops fall from them.
    for i, (column, row, length) in enumerate(DRIPS):
        for r in range(length + 1):
            last = r == length
            side = 7 - 2 * r + last
            moving = f' class="d" style="animation-delay:{i * 1.7 % 5:.1f}s"' if last else ""
            out.append(f'<rect x="{column * SIZE + (10 - side) / 2}" y="{11 + row * SIZE + r * 10}" width="{side}" height="{side}" rx="2" fill="{red(rng.randint(5, 15))}"{moving}/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 168" width="{width}" height="168" role="img"><title>{NAME}</title>{CSS}\n' + "\n".join(out) + "\n</svg>\n"


if __name__ == "__main__":
    for theme, dot in (("light", "#1f2328"), ("dark", "#f0f6fc")):
        with open(os.path.join(ASSETS, f"header-{theme}.svg"), "w") as f: f.write(header(dot))
