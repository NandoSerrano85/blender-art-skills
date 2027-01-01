"""python3 get_arena.py: fetch the three input pictures and the nine generated models of the comparison (about 250 MB) from the public set
3d-arena/3d-arena (MIT licence) into arena/ in the current folder: arena/in/<subject>.jpg and arena/<subject>/<model>.glb."""
import urllib.request as u, os, time
from concurrent.futures import ThreadPoolExecutor as P
B = 'https://huggingface.co/datasets/3d-arena/3d-arena/resolve/main/'
SUBJECTS = ('an_illustration_of_a_teapot', 'an_antique_chest', 'a_baby_penguin_wearing_a_blue_hat')
MODELS = ('Meshy-7', 'Hunyuan3D-2.1', 'TRELLIS.2-4B')
want = [f'inputs/images/{x}.jpg' for x in SUBJECTS] + [f'outputs/{m}/{x}.glb' for m in MODELS for x in SUBJECTS]


def get(s):
    p='arena/in/'+s.split('/')[-1] if s.startswith('inputs') else f'arena/{s.split("/")[-1][:-4]}/{s.split("/")[1]}.glb'; os.makedirs(os.path.dirname(p),exist_ok=True)
    if os.path.exists(p) and os.path.getsize(p)>1000: return p,os.path.getsize(p)
    err=None
    for k in range(4):
        try:
            d=u.urlopen(B+u.quote(s),timeout=100).read(); open(p,'wb').write(d); return p,len(d)
        except Exception as e: err=e; time.sleep(6)
    return s,str(err)
if __name__ == '__main__':
    for r in P(3).map(get, want): print(r, flush=True)
