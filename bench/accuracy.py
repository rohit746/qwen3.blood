"""Compares the scores after prompts of many lengths with MLX in float32. Run from the project folder:

    .local/venv/bin/python bench/accuracy.py
"""
import os
os.makedirs(".local/tmp", exist_ok=True)
import mlx.core as mx, mlx.utils, numpy as np, subprocess
from mlx_lm import load
from mlx_lm.models.cache import make_prompt_cache
D='.local/models/qwen3-1.7b-4bit'; m,t=load(D)
nat={}
text=(open('src/tokenizer.blood').read()+open('src/cpu.blood').read()); ids=t.encode(text)
f=lambda x: np.array(m(mx.array([x]))[0,-1].astype(mx.float32))
Ls=[1,2,3,5,8,9,17,31,33,63,64,65,66,71,90,97,127,129,130,161,200,257,300,385,511,512,513,515,600,777,1023,1025,1100]
for L in Ls: nat[L]=f(ids[7:7+L])
m.update(mlx.utils.tree_map(lambda a: a.astype(mx.float32) if a.dtype==mx.bfloat16 else a, m.parameters()))
lp=lambda x:x-np.logaddexp.reduce(x.astype(np.float64)); kl=lambda r,x: float((np.exp(lp(r))*(lp(r)-lp(x))).sum())
ko=[];kn=[];ok=0
for L in Ls:
    r=f(ids[7:7+L]); open('.local/tmp/s.ids','w').write(' '.join(map(str,ids[7:7+L])))
    subprocess.run(['./.local/engine','ids',D,'.local/tmp/s.ids','1','--logits','.local/tmp/s.lg'],check=True,capture_output=True); a=np.fromfile('.local/tmp/s.lg',np.float32)
    ko.append(kl(r,a)); kn.append(kl(r,nat[L])); ok+=a.argmax()==r.argmax(); print(L,f'ours {ko[-1]:.1e} mlx {kn[-1]:.1e}', '' if a.argmax()==r.argmax() else 'WRONG', end=' | ')
print(f'\n{len(Ls)} prompt lengths 1..1100: same best token as float32 {ok}/{len(Ls)}; mean KL ours {np.mean(ko):.1e} (max {max(ko):.1e}), MLX native {np.mean(kn):.1e} (max {max(kn):.1e})')
