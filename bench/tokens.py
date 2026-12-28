"""Compares the tokenizer with Hugging Face's on awkward text. Run from the project folder:

    .local/venv/bin/python bench/tokens.py
"""
import subprocess, random, os
from concurrent.futures import ThreadPoolExecutor
from transformers import AutoTokenizer
t=AutoTokenizer.from_pretrained('.local/models/qwen3-1.7b-4bit'); M='.local/models/qwen3-1.7b-4bit'
random.seed(7); os.makedirs('.local/tmp', exist_ok=True)
cases=["Hello, world!","I'll say it's what we'VE done, they'D know 'tis","  leading and  double   spaces ","tabs\t\tand\r\nwindows\r\n\r\nlines \n \n x","x=1;y+=2 // 3.14159 e-10 12345",
"नमस्ते दुनिया, हिन्दी में लिखा गया वाक्य।","你好，世界！今天天气怎么样？","こんにちは世界 カタカナ","Привет, как дела? Ёлка","مرحبا بالعالم كَتَبَ","👩‍👩‍👧‍👦 family 🇮🇳 flags 🏳️‍🌈","Cafe\u0301 vs Café, A\u030angstro\u0308m","½ ² Ⅷ ٣ ５","\u00a0nbsp\u2003em\u3000wide","a\u200bb zero width","def f(x):\n    return x**2  # square\n\n\nclass A:\n\tpass\n","!!!???...---===>>>","\n\n\n","   ","a"*300,"the "*200]
cases.append(open('src/engine.blood').read()); cases.append(open('src/kernels.blood').read()[:20000])
cases+=[''.join(random.choice(c) for _ in range(n)) for c in ("abcdefghijklmnopqrstuvwxyz","etaoinshr","aab","的一是不了人我在有他","éüñß","=-+*/") for n in (120,130,700,5000)]
alph="ab Z'9\n\r\t .,!éß中\u0301नि👍\u00a0-_"
cases+=[''.join(random.choice(alph) for _ in range(random.randint(1,60))) for _ in range(150)]
def mine(ic):
    i,c=ic; f=f'.local/tmp/t{i}.txt'; open(f,'w',newline='').write(c)
    r=subprocess.run(['./.local/engine','tokens',M,f],capture_output=True,text=True,check=True).stdout; os.remove(f); return [int(x) for x in r.split()]
got=list(ThreadPoolExecutor(4).map(mine,enumerate(cases))); bad=n=0
for c,m in zip(cases,got):
    ref=t.encode(c,add_special_tokens=False); n+=len(ref)
    if m!=ref:
        bad+=1
        if bad<4: i=next((k for k,(a,b) in enumerate(zip(m,ref)) if a!=b),min(len(m),len(ref))); print('DIFF',repr(c[:70]),i,m[i:i+5],ref[i:i+5])
print(len(cases),'texts,',n,'tokens, mismatching texts:',bad)
