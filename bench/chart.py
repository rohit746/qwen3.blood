"""Draws assets/benchmark-light.svg and assets/benchmark-dark.svg from results/compare.json."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES = {
    "light": dict(ink="#1f2328", soft="#59636e", mine="#d11a2f", other="#afb8c1", line="#d1d9e0"),
    "dark": dict(ink="#f0f6fc", soft="#9198a1", mine="#e5344a", other="#4c5561", line="#3d444d"),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
TITLES = ("Reading 512 tokens", "Writing, empty context", "Writing after 512 tokens")
NAMES, PANEL, FULL, ROW = 112, 244, 180, 30


def main():
    medians = json.load(open(HERE + "/results/compare.json"))["medians"]
    rows = sorted(medians.items(), key=lambda r: -r[1][0])
    height = 44 + ROW * len(rows) + 34
    for theme, c in THEMES.items():
        spoken = "; ".join(f"{n.split()[0]} " + ", ".join(f"{x:.0f}" for x in v) for n, v in rows)
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 {height}" width="840" height="{height}" font-family="{FONT}" role="img">',
               f"<title>Tokens per second when reading 512 tokens, writing, and writing after 512 tokens: {spoken}</title>"]
        for i, (name, _) in enumerate(rows):
            style = f'fill="{c["ink"]}" font-weight="600"' if name == "qwen3.blood" else f'fill="{c["soft"]}"'
            out.append(f'<text x="8" y="{59 + i * ROW}" font-size="13" {style}>{name.split()[0]}</text>')
        for p, title in enumerate(TITLES):
            x, top = NAMES + p * PANEL, max(v[p] for _, v in rows)
            out.append(f'<text x="{x}" y="24" font-size="14" font-weight="600" fill="{c["ink"]}">{title}</text>')
            for i, (name, v) in enumerate(rows):
                y, w = 45 + i * ROW, v[p] / top * FULL
                out.append(f'<path d="M{x} {y + 1}h{w - 4:.1f}a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{c["mine" if name == "qwen3.blood" else "other"]}"/>')
                out.append(f'<text x="{x + w + 8:.1f}" y="{y + 14}" font-size="13" fill="{c["ink"]}">{v[p]:.0f}</text>')
            out.append(f'<path d="M{x} 40v{len(rows) * ROW}" stroke="{c["line"]}"/>')
        out.append(f'<text x="8" y="{height - 8}" font-size="12" fill="{c["soft"]}">Median tokens per second over 4 rounds, higher is better. MacBook Air, base M4, on battery.</text></svg>')
        with open(f"{HERE}/../assets/benchmark-{theme}.svg", "w") as f: f.write("\n".join(out) + "\n")


if __name__ == "__main__": main()
