"""Benchmarks this engine against BaseRT, MLX and llama.cpp on the same model.

    .local/venv/bin/python bench/compare.py [ROUNDS] [COOL_SECONDS]

One engine runs at a time. The order rotates every round and the machine rests before each measurement,
because a fanless Mac slows down as it warms up. BaseRT and MLX run the very weights this engine
does; llama.cpp runs its own 4-bit format (Q4_0), which is the same size per weight.
Each number is a rate the engine itself reports, except that ours is wall-clock time around the call.
"""
import json, os, re, statistics, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = os.path.join(ROOT, '.local')
MODEL = f'{L}/models/qwen3-1.7b-4bit'
ENV = dict(os.environ, HOME=f'{L}/rivals/home', BASERT_NO_UPDATE='1', HF_HUB_OFFLINE='1')
PROMPT, NEW, REPS = 512, 128, 3


cool = 0.0


def sh(cmd):
    time.sleep(cool)
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, cwd=ROOT)
    if r.returncode:
        raise SystemExit(f'{cmd[0]} failed:\n{r.stdout[-800:]}\n{r.stderr[-800:]}')
    return r.stdout + r.stderr


def ours():
    a = sh([f'{L}/engine', 'bench', MODEL, str(PROMPT), str(NEW), str(REPS)])
    b = sh([f'{L}/engine', 'bench', MODEL, '1', str(NEW), str(REPS)])
    f = lambda s: [float(x) for x in re.findall(r'([\d.]+) tok/s', s)]
    return f(a)[0], f(b)[1], f(a)[1]


def basert():
    exe, m = f'{L}/rivals/basert/basert-bench', f'{L}/models/basert/qwen3-1.7b-q4.base'
    a = sh([exe, m, '-p', str(PROMPT), '-n', str(NEW), '-r', str(REPS), '-w', '1', '--fill', 'random'])
    b = sh([exe, m, '-p', '0', '-n', str(NEW), '-r', str(REPS), '-w', '1', '--tg-at', str(PROMPT)])
    rate = lambda s, tag: float(re.search(tag + r'[^|]*\|\s*([\d.]+)', s).group(1))
    return rate(a, f'pp{PROMPT}'), rate(a, f'tg{NEW}'), rate(b, rf'tg{NEW}@{PROMPT}')


def mlx():
    run = lambda p: sh([f'{L}/venv/bin/python', '-m', 'mlx_lm', 'benchmark', '--model', MODEL, '-p', str(p), '-g', str(NEW), '-n', str(REPS)])
    avg = lambda s: [float(x) for x in re.search(r'Averages: prompt_tps=([\d.]+), generation_tps=([\d.]+)', s).groups()]
    a, b = avg(run(PROMPT)), avg(run(1))
    return a[0], b[1], a[1]


def llama():
    exe = f'{L}/rivals/llamacpp/llama-b13735/llama-bench'
    run = lambda *x: json.loads(re.search(r'\[\s*\{.*\]', sh([exe, '-m', f'{L}/models/gguf/Qwen3-1.7B-Q4_0.gguf', '-r', str(REPS), '-fa', '1', '-o', 'json', *x]), re.S).group(0))
    a, b = run('-p', str(PROMPT), '-n', str(NEW)), run('-p', '0', '-n', str(NEW), '-d', str(PROMPT))
    return a[0]['avg_ts'], a[1]['avg_ts'], b[0]['avg_ts']


ENGINES = {'qwen3.blood': ours, 'BaseRT 0.6.2': basert, 'MLX 0.33 / mlx-lm 0.32': mlx, 'llama.cpp b13735': llama}


def main():
    global cool
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    cool = float(sys.argv[2]) if len(sys.argv) > 2 else 25
    names, got = list(ENGINES), {n: [] for n in ENGINES}
    for r in range(rounds):
        for n in names[r % len(names):] + names[:r % len(names)]:
            got[n].append(ENGINES[n]())
            print(f'round {r + 1}  {n:24}', '  '.join(f'{x:7.1f}' for x in got[n][-1]), flush=True)
    med = {n: [statistics.median(c) for c in zip(*v)] for n, v in got.items()}
    print(f'\nMedians of {rounds} rounds, tokens per second\n')
    print(f'| Engine | Prompt ({PROMPT} tokens) | Decode, empty context | Decode after {PROMPT} tokens |\n|---|---:|---:|---:|')
    for n, m in med.items():
        print(f'| {n} | ' + ' | '.join(f'{x:.0f}' if n == names[0] else f'{x:.0f} (we are {med[names[0]][i] / x:.2f}x)' for i, x in enumerate(m)) + ' |')
    json.dump({'power': sh(['pmset', '-g', 'batt']).splitlines()[0], 'rounds': got, 'medians': med}, open(f'{L}/bench.json', 'w'), indent=1)


main()
