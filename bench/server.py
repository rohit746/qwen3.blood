"""Checks the HTTP server against Hugging Face's chat template and against awkward clients. Run from the project folder:

    .local/venv/bin/python bench/server.py
"""
import http.client, json, os, re, socket, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from transformers import AutoTokenizer

M = '.local/models/qwen3-1.7b-4bit'
t = AutoTokenizer.from_pretrained(M)
os.makedirs('.local/tmp', exist_ok=True)
server = subprocess.Popen(['./.local/engine', 'serve', M, '--port', '0', '--ctx', '4096'], stderr=subprocess.PIPE, text=True)
PORT = int(re.search(r':(\d+)/v1', server.stderr.readline()).group(1))
log = open('.local/tmp/server.log', 'w')
ThreadPoolExecutor(1).submit(lambda: [log.write(x) for x in server.stderr])
failed = 0


def check(name, ok, note=''):
    global failed
    failed += not ok
    print('ok   ' if ok else 'WRONG', name, note, flush=True)


def call(path, body=None, method=None):
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=60)
    c.request(method or ('POST' if body is not None else 'GET'), path, json.dumps(body) if isinstance(body, dict) else body)
    r = c.getresponse()
    return r.status, r.read()


def chat(messages, **more):
    if isinstance(messages, str): messages = [{'role': 'user', 'content': messages}]
    status, data = call('/v1/chat/completions', {'messages': messages, **more})
    return json.loads(data) if status == 200 else (status, json.loads(data)['error'])


def text(r): return r['choices'][0]['message']['content']
def events(data): return [json.loads(x[6:]) for x in data.decode().split('\n\n') if x.startswith('data: {')]


def raw(*parts, wait=0.0):
    """Sends bytes as they are and returns all that comes back until the server is done."""
    s = socket.create_connection(('127.0.0.1', PORT), timeout=20)
    for p in parts:
        s.sendall(p)
        time.sleep(wait)
    out = b''
    while x := s.recv(65536): out += x
    return out


def main():
    u, a = lambda x: {'role': 'user', 'content': x}, lambda x: {'role': 'assistant', 'content': x}
    sys_ = {'role': 'system', 'content': 'Answer like a pirate.'}
    cases = [([u('Name three rivers.')], False), ([sys_, u('Who are you?')], False), ([u('2+2?'), a('4'), u('And times 3?')], False),
             ([u('2+2?'), a('<think>\nEasy.\n</think>\n\n4'), u('Sure?')], False), ([u('  Cafe\u0301 你好 👩‍👩‍👧 \n\n')], False), ([sys_, u('Why is ice slippery?')], True)]
    for i, (msgs, think) in enumerate(cases):
        want = t.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=think, tokenize=False)
        ids = t.encode(want, add_special_tokens=False)
        r = chat(msgs, max_tokens=16, chat_template_kwargs={'enable_thinking': think})
        f = f'.local/tmp/s{i}.ids'
        open(f, 'w').write(' '.join(map(str, ids)))
        out = subprocess.run(['./.local/engine', 'ids', M, f, '16'], capture_output=True, text=True, check=True).stdout.split()
        ref = t.decode([int(x) for x in out]).split('<|im_end|>')[0]
        m = r['choices'][0]['message']
        got = m.get('reasoning_content', m['content'])
        check(f'template, conversation {i + 1}', r['usage']['prompt_tokens'] == len(ids) and got == re.sub(r'^<think>\n+', '', ref), repr(got[:40]))

    q = 'Write one sentence about the sea.'
    whole = chat(q)
    status, data = call('/v1/chat/completions', {'messages': [u(q)], 'stream': True, 'stream_options': {'include_usage': True}})
    ev = events(data)
    joined = ''.join(e['choices'][0]['delta'].get('content', '') for e in ev if e['choices'])
    check('a stream adds up to the whole answer', joined == text(whole) and ev[-1]['usage']['completion_tokens'] == whole['usage']['completion_tokens'] and data.endswith(b'data: [DONE]\n\n'))
    more = chat([u(q), a(text(whole)), u('Now one about the sky.')])
    check('a follow-up reuses the cache', more['usage']['prompt_tokens_details']['cached_tokens'] >= 10, str(more['usage']))
    # Clients that take turns: the cache must come back, whole, and say the same as if it had been read again.
    long = [[u(f'{n}. ' + ' '.join(f'{w} {i * n}' for i in range(120)) + '. What is the last number?')] for n, w in ((3, 'red'), (5, 'blue'), (7, 'green'))]
    first = [chat(m, max_tokens=12) for m in long]
    again = [chat(m, max_tokens=12) for m in long]
    kept = [r['usage']['prompt_tokens'] - r['usage']['prompt_tokens_details']['cached_tokens'] for r in again]
    check('clients that take turns keep their cache', kept == [1, 1, 1] and [text(r) for r in first] == [text(r) for r in again], f'{kept} tokens read again')
    on = [chat(m + [a(text(r)), u('Double it.')], max_tokens=12) for m, r in zip(long, first)]
    check('their conversations go on', all(r['usage']['prompt_tokens'] - r['usage']['prompt_tokens_details']['cached_tokens'] < 60 for r in on), str([r['usage'] for r in on][0]))
    cut = chat('Count from 1 to 20, separated by commas.', stop=['7'])
    check('a stop string ends the answer', '6' in text(cut) and '7' not in text(cut) and cut['choices'][0]['finish_reason'] == 'stop', repr(text(cut)))
    check('max_tokens ends the answer', chat(q, max_tokens=3)['choices'][0]['finish_reason'] == 'length')
    hot = [text(chat(q, temperature=1.5, max_tokens=20, **k)) for k in ({'seed': 5}, {'seed': 5}, {}, {})]
    check('a seed repeats an answer and no seed does not', hot[0] == hot[1] and hot[2] != hot[3])

    qs = [f'What is {n} plus {n}? Give only the number.' for n in range(3, 15)]
    alone = [text(chat(x)) for x in qs]
    together = [text(r) for r in ThreadPoolExecutor(12).map(chat, qs)]
    check('12 clients at once get the same answers as one by one', alone == together)

    c = http.client.HTTPConnection('127.0.0.1', PORT)
    c.request('POST', '/v1/chat/completions', json.dumps({'messages': [u('Write a very long story.')], 'stream': True}))
    r = c.getresponse()
    r.read(2000)
    t0 = time.time(); call('/health'); busy = time.time() - t0
    check('small requests are answered during an answer', busy < 0.2, f'{busy * 1000:.0f} ms')
    r.close(); c.close()
    t0 = time.time(); chat('Hi', max_tokens=1); after = time.time() - t0
    check('hanging up frees the engine', after < 1, f'{after * 1000:.0f} ms')
    long = chat('word ' * 5000)
    check('a prompt that is too long is refused', long[0] == 400 and long[1]['code'] == 'context_length_exceeded', long[1]['message'])
    full = chat('word ' * 4060 + 'Tell me a story.')
    check('the answer ends where the context does', full['choices'][0]['finish_reason'] == 'length' and full['usage']['total_tokens'] == 4096, str(full['usage']))

    body = json.dumps({'messages': [u('Hi')], 'max_tokens': 2}).encode()
    head = b'POST /v1/chat/completions HTTP/1.1\r\nContent-Length: %d\r\n' % len(body)
    last = b'GET /health HTTP/1.1\r\nConnection: close\r\n\r\n'
    slow = head + b'Connection: close\r\n\r\n' + body
    check('a request in single bytes', b' 200 OK' in raw(*[slow[i:i + 1] for i in range(len(slow))], wait=0.001))
    check('requests sent ahead are answered in order', re.findall(rb'chat\.completion|"status"', raw(head + b'\r\n' + body + head + b'\r\n' + body + last)) == [b'chat.completion'] * 2 + [b'"status"'])
    check('a client that asks first is told to go on', raw(head + b'Expect: 100-continue\r\nConnection: close\r\n\r\n', body, wait=0.2).startswith(b'HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200 OK'))
    check('requests that cannot be read are refused', all(raw(x).startswith(b'HTTP/1.1 ' + s) for x, s in [
        (b'\x00\xff\r\n\r\n', b'400'), (b'\x16\x03\x01' * 30000, b'431'), (b'POST / HTTP/1.1\r\nContent-Length: 999999999\r\n\r\n', b'413'),
        (b'POST /v1/chat/completions HTTP/1.1\r\nConnection: close\r\nContent-Length: 3\r\n\r\n{\xff}', b'400'), (b'DELETE /health HTTP/1.1\r\nConnection: close\r\n\r\n', b'405')]))
    grown = (b'POST /v1/chat/completions HTTP/1.0\r\nContent-Length: %d\r\n\r\n' % (len(body) + 16)) + body[:-1] + b', "stream": true}'
    check('an HTTP/1.0 stream has no chunks', b'chunked' not in raw(grown) and raw(grown).endswith(b'\n\ndata: [DONE]\n\n'))
    idle = [socket.create_connection(('127.0.0.1', PORT)) for _ in range(150)]
    check('idle connections make room', call('/health')[0] == 200)
    for s in idle: s.close()
    check('the server is still there', text(chat(q)) == text(whole) and server.poll() is None)
    print('everything as expected' if not failed else f'{failed} checks failed')


try: main()
finally: server.kill()
raise SystemExit(failed > 0)
