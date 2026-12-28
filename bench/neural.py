"""Makes the Neural Engine's models from a packed model, for `--neural`. Run from the project folder:

    uv run --with coremltools python bench/neural.py [DIR]

Each of the 28 models is one layer's feed-forward part for its first NEURONS neurons, in 16-bit floats,
for exactly SPAN tokens; both numbers must match src/engine.blood. They take 1.6 GB in DIR/neural, and the
system keeps a compiled copy of the same size.
"""
import os, shutil, sys, tempfile
import numpy as np
import coremltools as ct
from coremltools.converters.mil import Builder as mb
from coremltools.converters.mil.mil import types

NEURONS, SPAN = 4864, 256
HEADER, TILE = 16384, 1088
half = np.float16


class Packed:
    """The file described in src/model.blood."""
    def __init__(self, path):
        self.file = np.memmap(path, np.uint8, 'r')
        head = np.frombuffer(self.file[:HEADER].tobytes(), np.uint64)
        if int(head[0]) != 0x31444c4244454c42 or int(head[1]) != 1: raise SystemExit(f'{path} is not a packed model')
        self.hidden, self.layers, heads, kv_heads, head_dim, self.ffn, vocab = (int(x) for x in head[2:9])
        shapes = [(vocab, self.hidden)] + [((heads + 2 * kv_heads) * head_dim, self.hidden), (self.hidden, heads * head_dim),
                                           (2 * self.ffn, self.hidden), (self.hidden, self.ffn)] * self.layers
        self.mats, at = [], HEADER
        for i, (rows, cols) in enumerate(shapes):
            self.mats.append((at, rows // 8, cols // 256, int(head[11 + i])))
            at += -(-(rows // 8 * (cols // 256) * TILE) // 16384) * 16384

    def matrix(self, i):
        """Matrix `i` as 32-bit floats, one row per output."""
        at, blocks, tiles, base = self.mats[i]
        raw = np.asarray(self.file[at:at + blocks * tiles * TILE]).reshape(blocks, tiles, TILE)
        words = raw[:, :, :1024].copy().view(np.uint32).reshape(blocks, tiles, 32, 8, 1)
        codes = ((words >> (4 * np.arange(8, dtype=np.uint32))) & 15).transpose(0, 3, 1, 2, 4).reshape(blocks * 8, tiles * 256)
        g = raw[:, :, 1024:].copy().view(np.uint16).astype(np.uint32).reshape(blocks, tiles, 4, 8)
        bias = ((((g & 0x7FF0) << 12) + (base << 23)) | ((g & 0x8000) << 16)).astype(np.uint32).view(np.float32)
        bits = (bias * (np.float32(-1) / (g & 15).astype(np.float32))).view(np.uint32).astype(np.uint64)
        scale = ((bits + 0x7FFF + ((bits >> 16) & 1)) & 0xFFFF0000).astype(np.uint32).view(np.float32)
        wide = lambda a: np.repeat(a.transpose(0, 3, 1, 2).reshape(blocks * 8, tiles * 4), 64, 1)
        return codes * wide(scale) + wide(bias)


def convert(m, layer, out, tmp):
    # A row block holds four gate rows, then the four up rows of the same neurons.
    rows = np.arange(2 * m.ffn).reshape(-1, 8)
    both, down = m.matrix(3 + layer * 4), m.matrix(4 + layer * 4)[:, :NEURONS]
    gate, up = both[rows[:, :4].ravel()[:NEURONS]], both[rows[:, 4:].ravel()[:NEURONS]]
    conv = lambda x, w, **k: mb.conv(x=x, weight=w.astype(half)[:, :, None, None], **k)

    @mb.program(input_specs=[mb.TensorSpec(shape=(1, m.hidden, 1, SPAN), dtype=types.fp16)], opset_version=ct.target.iOS18)
    def program(x):
        g = conv(x, gate)
        # The silu operation looks its values up in a coarse table, which makes the result 12 times less exact.
        silu = mb.real_div(x=g, y=mb.add(x=mb.exp(x=mb.mul(x=g, y=half(-1))), y=half(1)))
        return conv(mb.mul(x=silu, y=conv(x, up)), down, name='y')

    model = ct.convert(program, minimum_deployment_target=ct.target.iOS18, compute_units=ct.ComputeUnit.CPU_AND_NE,
                       compute_precision=ct.precision.FLOAT16, skip_model_load=True, outputs=[ct.TensorType(name='y', dtype=half)])
    package, compiled = f'{tmp}/ff{layer}.mlpackage', f'{out}/ff{layer}.mlmodelc'
    model.save(package)
    shutil.rmtree(compiled, ignore_errors=True)
    ct.models.utils.compile_model(package, compiled)
    shutil.rmtree(package)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else '.local/models/qwen3-1.7b-4bit'
    m, out = Packed(f'{folder}/packed.blood.bin'), f'{folder}/neural'
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for layer in range(m.layers):
            convert(m, layer, os.path.abspath(out), tmp)
            print(f'\r{layer + 1} of {m.layers} layers', end='', flush=True)
    print(f'\nadd --neural {out} to use them')


if __name__ == '__main__': main()
