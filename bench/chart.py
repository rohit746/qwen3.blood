"""Draws assets/benchmark.svg from results/compare.json, in the style of the header."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
TITLES = ("Reading 512 tokens", "Writing, empty context", "Writing after 512 tokens")
WIDTH, NAMES, PANEL, FULL, ROW, THICK = 1000, 154, 280, 200, 38, 14


def main():
    medians = json.load(open(HERE + "/results/compare.json"))["medians"]
    rows = sorted(medians.items(), key=lambda r: -r[1][0])
    height = 76 + ROW * len(rows) + 44
    spoken = "; ".join(f"{n.split()[0]} " + ", ".join(f"{x:.0f}" for x in v) for n, v in rows)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" font-family="{FONT}" role="img">',
           f"<title>Tokens per second when reading 512 tokens, writing, and writing after 512 tokens: {spoken}</title>",
           "<style>.cells { animation: flow 1.6s linear infinite } @keyframes flow { to { stroke-dashoffset: -40 } } @media (prefers-reduced-motion: reduce) { .cells { animation: none } }</style>",
           '<defs><linearGradient id="room" x2="1" y2="1"><stop stop-color="#2a0912"/><stop offset="1" stop-color="#12050a"/></linearGradient></defs>',
           f'<rect width="{WIDTH}" height="{height}" rx="22" fill="url(#room)"/>']
    for i, (name, _) in enumerate(rows):
        style = 'fill="#fff1ec" font-weight="700"' if name == "qwen3.blood" else 'fill="#c9a5a8"'
        out.append(f'<text x="28" y="{81 + i * ROW}" font-size="16" {style}>{name.split()[0]}</text>')
    for p, title in enumerate(TITLES):
        x, top = NAMES + p * PANEL, max(v[p] for _, v in rows)
        out.append(f'<text x="{x}" y="40" font-size="16" font-weight="600" fill="#fff1ec">{title}</text>')
        for i, (name, v) in enumerate(rows):
            y, end, mine = 76 + i * ROW, x + v[p] / top * FULL, name == "qwen3.blood"
            # The round ends add half the thickness on both sides, so the line itself is that much shorter.
            line = f'<path d="M{x + THICK / 2:g},{y}H{end - THICK / 2:.1f}" stroke-linecap="round" '
            out.append(line + f'stroke="{"#e8283f" if mine else "#6b4a50"}" stroke-width="{THICK}"/>')
            if mine: out.append(line + 'class="cells" stroke="#ffd9d2" stroke-width="6" stroke-dasharray="0 40"/>')
            out.append(f'<text x="{end + 9:.1f}" y="{y + 5}" font-size="16" fill="#fff1ec"{" font-weight=" + chr(34) + "700" + chr(34) if mine else ""}>{v[p]:.0f}</text>')
    out.append(f'<text x="28" y="{height - 20}" font-size="13" fill="#c9a5a8">Median tokens per second over 4 rounds, higher is better. MacBook Air, base M4, on battery.</text></svg>')
    with open(HERE + "/../assets/benchmark.svg", "w") as f: f.write("\n".join(out) + "\n")


if __name__ == "__main__": main()
