<div align="center">

<img src="assets/header.svg" width="840" alt="qwen3.blood, drawn as veins. Below the name, two vessels labeled GPU and CPU join into one.">

**One model. One Mac. Both processors.**

Runs Qwen3-1.7B on Apple silicon, with the GPU and the CPU's matrix unit working on the same prompt.

<p>
  <a href="https://github.com/anomalyco/blood"><img src="https://img.shields.io/badge/Blood-0.0.25-d11a2f?style=flat-square&labelColor=16090c" alt="Blood 0.0.25"></a>
  <img src="https://img.shields.io/badge/Apple_silicon-Metal_+_Accelerate-d11a2f?style=flat-square&labelColor=16090c" alt="Apple silicon, Metal and Accelerate">
  <img src="https://img.shields.io/badge/weights-MLX_4--bit-d11a2f?style=flat-square&labelColor=16090c" alt="MLX 4-bit weights">
  <img src="https://img.shields.io/badge/binary-1.1_MB-d11a2f?style=flat-square&labelColor=16090c" alt="1.1 MB binary">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d11a2f?style=flat-square&labelColor=16090c" alt="MIT license"></a>
</p>

[Quick start](#quick-start) · [Benchmarks](#benchmarks) · [How it works](#how-it-works) · [Correctness](#correctness) · [Limits](#limits)

<img src="assets/benchmark.svg" width="840" alt="Median tokens per second. Reading 512 tokens: qwen3.blood 1115, BaseRT 895, llama.cpp 839, MLX 819. Writing with an empty context: 100, 94, 79, 92. Writing after 512 tokens: 95, 91, 75, 85.">

</div>

**qwen3.blood** is an inference engine for [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) at 4 bits, tuned on a
base M4 MacBook Air. It tokenizes, runs the network and samples. The engine is written in
[Blood](https://github.com/anomalyco/blood) and calls Metal and Accelerate directly, with no C or Objective-C in
between. The GPU kernels are in Metal's shading language, inside [`kernels.blood`](src/kernels.blood).

- **Quick to read.** It reads a 512-token prompt 1.25 times as fast as BaseRT, 1.33 times as fast as llama.cpp and 1.36 times as fast as MLX.
- **Close to the memory limit.** It writes 100 tokens per second, where this Mac's memory allows about 110 with one token per pass.
- **Smaller weights, nothing lost.** A lossless repacking makes every token read 5.6% less memory.
- **Guesses ahead.** Text that repeats is guessed and checked up to 128 tokens at a time, which makes copying and editing several times faster.
- **Remembers conversations.** Clients of the server that take turns do not have to have their prompts read again.
- **Checked.** Tokens and predictions are compared with Hugging Face and MLX. See [Correctness](#correctness).

> [!NOTE]
> This is an experiment in how far Blood can be pushed, on a language that is itself pre-alpha. It is an independent
> project, not affiliated with the makers of Qwen or Blood.

## Quick start

You need an Apple silicon Mac with the Xcode command line tools, [Blood 0.0.25](https://github.com/anomalyco/blood) and
about 2 GB of free disk. Only a base M4 with macOS 27.3 has been tested.

```sh
git clone https://github.com/rohit746/qwen3.blood && cd qwen3.blood
mkdir -p .local/models/qwen3-1.7b-4bit
BLOOD_CPU=native blood build engine.main -o .local/engine

for f in config.json tokenizer.json model.safetensors; do
  curl -L -o .local/models/qwen3-1.7b-4bit/$f https://huggingface.co/mlx-community/Qwen3-1.7B-4bit/resolve/main/$f
done
.local/engine pack .local/models/qwen3-1.7b-4bit    # once: repacks the weights and checks them

.local/engine chat
```

Or answer a single prompt:

```sh
.local/engine run .local/models/qwen3-1.7b-4bit "Why is the sky blue? One sentence."
```

```text
The sky appears blue because molecules in the Earth's atmosphere scatter shorter wavelengths of light (blue)
more efficiently than longer wavelengths.
```

Or serve it to other programs, with the chat completions API that many of them already speak:

```sh
.local/engine serve    # http://127.0.0.1:8080/v1

curl http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"messages": [{"role": "user", "content": "Why is the sky blue? One sentence."}], "stream": true}'
```

The model and the program go in `.local/`, so deleting that folder removes both. Blood keeps its own cache in `~/.cache/blood`.

### Commands

| Command | What it does |
|---|---|
| `engine chat [DIR] [options]` | Talks to the model |
| `engine run DIR PROMPT [options]` | Answers one prompt |
| `engine serve [DIR] [options]` | Answers chat completions over HTTP |
| `engine pack DIR` | Prepares a downloaded model, once |
| `engine bench DIR [PROMPT NEW REPS]` | Measures reading and writing speed |
| `engine tokens DIR FILE` | Prints the token ids of a text |
| `engine ids DIR FILE NEW [options]` | Continues a list of token ids, for comparisons |

<details>
<summary><b>Options</b></summary>

| Option | Meaning | Default |
|---|---|---|
| `--temp T` | Sampling temperature; 0 always takes the best token | 0 |
| `--seed N` | Random seed for `--temp` | 1 |
| `--max N` | Most new tokens per answer | 2048 |
| `--ctx N` | Tokens the conversation can hold | 8192 |
| `--think` | Let the model reason first | off |
| `--no-guess` | Never guess ahead | off |
| `--exact` | Guess ahead by 8 tokens at most, so that guessing cannot change a single bit | off |
| `--share S` | Part of prompt work given to the CPU | 0.33 |
| `--neural DIR` | Read prompts on the Neural Engine too, with the models in DIR; see [below](#the-neural-engine) | off |
| `--host ADDR` | `serve`: address to listen on | 127.0.0.1 |
| `--port N` | `serve`: port to listen on; 0 takes any free one | 8080 |
| `--keep MB` | `serve`: memory for conversations that take turns; 0 keeps only the last one | 1024 |
| `--logits FILE` | `ids`: save the scores after the prompt | none |

</details>

<details>
<summary><b>The server</b></summary>

| Request | Answer |
|---|---|
| `POST /v1/chat/completions` | An answer, whole or as a stream |
| `GET /v1/models` | The model's name |
| `GET /health` | `{"status":"ok"}` once the model is loaded |

- **Understood:** `messages` with text, `stream`, `stream_options.include_usage`, `max_completion_tokens` or
  `max_tokens`, `temperature`, `seed`, `stop`, and `chat_template_kwargs.enable_thinking`. Reasoning comes back as
  `reasoning_content`. What a request leaves out is taken from the options above, so the default temperature is 0.
- **Refused:** tools, images, `logprobs`, `n` above 1 and JSON output.
- **Ignored:** `top_p`, the penalties, the `model` name and anything unknown.
- **One answer at a time.** Up to 32 requests wait in line. A client that hangs up gives its place to the next.
- **The cache is kept between requests.** Only what differs from the last conversation is read again: the previous
  answer, because the model's template drops its reasoning, and the new message.
- **Clients can take turns.** A conversation that another one replaces is copied aside and copied back when it goes on.
  `--keep` sets the memory for that. A thousand tokens take 115 MB.
- **No password and no encryption.** By default only programs on this Mac can connect. With `--host 0.0.0.0`, everyone on
  the network can.

</details>

## Benchmarks

Medians of 4 rounds in tokens per second, measured in December 2026 on a MacBook Air with a base M4 (8 GPU cores) and
16 GB of memory, on battery. The engines took turns, with a rest before every measurement because this Mac has no fan.

| Engine | Reading 512 tokens | Writing, empty context | Writing after 512 tokens |
|---|---:|---:|---:|
| **qwen3.blood** | **1115** | **100** | **95** |
| BaseRT | 895 | 94 | 91 |
| MLX | 819 | 92 | 85 |
| llama.cpp | 839 | 79 | 75 |

**Guessing ahead** goes past the memory limit when text repeats. Single runs of up to 600 new tokens, with other programs
running on the Mac:

| Task | Without guessing | With `--exact` | With guessing |
|---|---:|---:|---:|
| Add comments to a Python file | 82 | 129 | **295** |
| Rename a function in a Python file | 82 | 136 | **229** |
| Correct the spelling of a text | 81 | 111 | **138** |
| Write a JSON list | 80 | 99 | **96** |
| Explain something, tell a story | 82 | 81 to 84 | 79 to 88 |

**Taking turns.** Three clients of the server with conversations of about 1,900 tokens each: the first token of a later
turn comes after 95 ms, against 2,700 ms when the whole prompt has to be read again.

> [!NOTE]
> **How to read these numbers**
> - Reading is the clear win. Writing is only 4 to 7% ahead of BaseRT.
> - Something disturbed this engine's first round (403, 93 and 81), and BaseRT won that one. It is included in the
>   medians. Every sample is in [`bench/results`](bench/results/compare.json).
> - BaseRT and MLX run the same weights as this engine. llama.cpp runs its own 4-bit format, Q4_0.
> - The other engines have ways to guess ahead too. Those were not compared.
> - These results are for one model on one machine.

<details>
<summary><b>Versions and how to repeat it</b></summary>

- BaseRT 0.6.2, MLX 0.33 with mlx-lm 0.32, and llama.cpp b13735 with `-fa 1`.
- 512 prompt tokens, 128 new tokens and 3 repetitions per round. Every number is the rate an engine reports about
  itself, except that this engine's is wall-clock time around the whole call.

[`bench/compare.py`](bench/compare.py) expects the other engines and their models in `.local/`, at the paths in its
functions. It takes the number of rounds and the seconds to rest:

```sh
.local/venv/bin/python bench/compare.py 4 25    # writes .local/bench.json
python3 bench/chart.py                          # redraws the chart above from bench/results
```

</details>

## How it works

```mermaid
flowchart LR
    P[Prompt] --> T[Tokenizer] --> G["GPU<br/>two thirds of every matrix"] & C["CPU matrix unit<br/>the last third"]
    G --> D["Writing on the GPU<br/>28 layers, 5 passes each"]
    C --> D
    D -- last token, without leaving the GPU --> D
    D --> O[Text]
    O -. seen before .-> S["Guess up to 127 tokens"] -. checked in one pass .-> D
```

Writing is limited by memory: the GPU here reads about 105 GB/s, and every token needs all 914 MB of weights. Reading a
prompt is limited by arithmetic. The two need different tricks:

- **Weights packed without loss.** The checkpoint keeps a 16-bit scale and a 16-bit bias for every 64 weights. The scale
  can be worked out again from the bias and a 4-bit number, so both fit in 16 bits. `pack` checks all 26.9 million groups
  and refuses a model if a single scale would come back different.
- **Stored in reading order.** Eight rows by 256 columns sit together in one block, so each group of GPU threads reads
  one straight run of memory.
- **Few GPU passes.** Every pass boundary drains the GPU, which costs about 4 microseconds. Norms, rotary positions,
  activations and cache writes are folded into the matrix passes, which leaves five per layer.
- **Tokens that chain on the GPU.** Each pass reads the token the last one chose, so the CPU is never in the way.
  Sampling works the same way: random noise added to the scores gives exact temperature sampling.
- **Prompts on both processors.** The GPU and the CPU's matrix unit share memory and barely slow each other down, so the
  CPU multiplies the last third of every matrix while the GPU does the rest.
- **Careful guessing.** When the last few tokens have appeared before, the engine guesses that the same text follows, and
  picks the thread up again after an edit. Up to 8 tokens are checked by kernels that do the same arithmetic in the same
  order as the single-token one. Longer runs go through the prompt kernels, which round differently: a token from them
  only counts if its score is clearly ahead of the second best, and closer calls are decided one token at a time.

### The Neural Engine

An experiment, off by default. The Neural Engine can take most of the feed-forward part of every layer while the GPU
and the CPU do the rest, which makes reading prompts of 160 tokens and more faster:

```sh
uv run --with coremltools python bench/neural.py      # once, makes the models
.local/engine chat --neural .local/models/qwen3-1.7b-4bit/neural
```

| Prompt | Without | With | |
|---:|---:|---:|---:|
| 192 tokens | 786 | 972 | 1.2x |
| 512 tokens | 573 | 1318 | 2.3x |
| 2048 tokens | 596 | 993 | 1.7x |

These are tokens per second in single comparisons while other programs used the GPU. On a quiet Mac the engine reads 512
tokens at about 1,100 without it, so expect less there: about 1.2 to 1.5 times.

- **It costs space.** The models take 1.6 GB in 16-bit floats, on disk and in memory, and the system keeps a compiled
  copy of the same size. Compiling takes about 20 seconds the first time. Core ML runs the 4-bit weights on the CPU.
- **It is not always fast.** At times something else on the Mac slows the Neural Engine down to a third. The engine
  notices, goes on without it and tries again later, so that costs one slow piece of a prompt now and then.
- **It is about as exact.** The mean KL divergence from 32-bit scores is 4.1e-5 over 24 prompts, against 3.4e-5 without
  it, with the same best token every time.
- **Writing is not faster.** That is limited by memory, which all three processors share.

<details>
<summary><b>Where to find what</b></summary>

| File | Contents |
|---|---|
| [`main.blood`](src/main.blood) | Commands and options |
| [`engine.blood`](src/engine.blood) | GPU passes, the prompt split and the token stream |
| [`kernels.blood`](src/kernels.blood) | GPU kernels |
| [`cpu.blood`](src/cpu.blood) | The CPU's share of prompt work |
| [`guess.blood`](src/guess.blood) | Guessing tokens from earlier text |
| [`model.blood`](src/model.blood), [`pack.blood`](src/pack.blood) | The packed file format and the converter |
| [`server.blood`](src/server.blood) | The server's sockets, its line of requests and the kept cache |
| [`api.blood`](src/api.blood), [`http.blood`](src/http.blood) | Chat completions in JSON, and HTTP |
| [`tokenizer.blood`](src/tokenizer.blood), [`unicode.blood`](src/unicode.blood) | Tokenizer |
| [`metal.blood`](src/metal.blood), [`coreml.blood`](src/coreml.blood) | Metal and Core ML bindings |
| [`bench/`](bench) | Comparison with other engines, accuracy checks and the pictures above |

</details>

## Correctness

| Check | Result |
|---|---|
| Tokenizer against Hugging Face, 197 texts with about 39,600 tokens | Identical |
| Best next token against MLX in 32-bit floats, 33 prompt lengths from 1 to 1,100 | Same every time |
| Mean KL divergence from those 32-bit scores | 4.2e-5, against 7.0e-4 for MLX in its normal precision |
| Two 100-token answers against MLX in 32-bit floats | Same, token for token |
| Six answers of up to 600 tokens with and without `--exact` guessing | Same, token for token |
| The same with the longer guesses of the default | Five the same; one took the other of two tokens whose scores were 0.04 apart |
| 7,072 scores from the prompt kernels against the single-token ones | No other best token with a lead above 0.11; a guess needs 0.25 |
| Six conversations sent to the server, against Hugging Face's chat template | Same prompt length, same answers |

`blood test` runs the unit tests. [`bench/accuracy.py`](bench/accuracy.py) and [`bench/tokens.py`](bench/tokens.py)
repeat the first three checks. [`bench/server.py`](bench/server.py) repeats the last one and tries the server with many
clients at once, clients that hang up and requests that make no sense.

## Limits

- Only Qwen3-1.7B in MLX's 4-bit format has been tested.
- One answer at a time.
- The first answer of `run` can take up to a second to start. `chat` and `serve` warm up before they are ready.
- The CPU's share of prompt work is tuned for a base M4. Other chips will want another `--share`.
- Blood is pre-alpha, so a newer compiler may need changes here.

## License and credits

The code is under the [MIT license](LICENSE).

The model is by the [Qwen team](https://huggingface.co/Qwen), under the
[Apache 2.0 license](https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/LICENSE), and was converted to 4 bits by the
[MLX Community](https://huggingface.co/mlx-community/Qwen3-1.7B-4bit). It is not part of this repository.
[MLX](https://github.com/ml-explore/mlx) is the reference this engine is checked against.
