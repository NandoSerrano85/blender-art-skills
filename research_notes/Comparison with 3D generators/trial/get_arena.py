import json,urllib.request as u,os,time
from concurrent.futures import ThreadPoolExecutor as P
S=json.load(open('arena_files.json')); B='https://huggingface.co/datasets/3d-arena/3d-arena/resolve/main/'
subj=('an_antique_chest','an_illustration_of_a_teapot','an_armchair','a_baby_penguin_wearing_a_blue_hat','a_knight_holding_a_long_sword','a_fox')
mods=('Meshy-7','Hunyuan3D-2.1','TRELLIS.2-4B','TripoSG')
want=[s for s in S if any(s==f'inputs/images/{x}.jpg' for x in subj) or any(s==f'outputs/{m}/{x}.glb' for m in mods for x in subj[:5])]
def get(s):
    p='arena/in/'+s.split('/')[-1] if s.startswith('inputs') else f'arena/{s.split("/")[-1][:-4]}/{s.split("/")[1]}.glb'; os.makedirs(os.path.dirname(p),exist_ok=True)
    if os.path.exists(p) and os.path.getsize(p)>1000: return p,os.path.getsize(p)
    err=None
    for k in range(4):
        try:
            d=u.urlopen(B+u.quote(s),timeout=100).read(); open(p,'wb').write(d); return p,len(d)
        except Exception as e: err=e; time.sleep(6)
    return s,str(err)
for r in P(3).map(get,want): print(r,flush=True)
