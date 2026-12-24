"""Approved Mandarin V2. Local inference, content-addressed takes, no voice fallback."""
import hashlib, json, os, subprocess as sp, sys, shutil, fcntl
from pathlib import Path

asset=Path(__file__).resolve().parents[1]/'assets/mandarin_v2'
ref=asset/'N4_1201.wav'
prompt=(asset/'C.txt').read_text().strip()
version=hashlib.sha256(ref.read_bytes()+prompt.encode()+b'6bit-0.58-32-0.87-1').hexdigest()
cache=Path.home()/'.cache/comic-mandarin-v2'
cache.mkdir(exist_ok=True,parents=True)
model=None
def key(line):
    ident=[version,line['text'],line.get('seed',1215),line.get('actor','narrator')]
    return cache/(hashlib.sha256(json.dumps(ident,ensure_ascii=False).encode()).hexdigest()+'.wav')
def gen(line):
    global model
    path=key(line)
    if path.is_file() and path.stat().st_size>=8000: return path
    master=asset/'approved'/path.name
    if master.is_file():
        tmp=path.with_suffix('.tmp.wav')
        shutil.copyfile(master,tmp)
        tmp.replace(path)
        return path
    text=line['text']
    actor=line.get('actor','narrator')
    args=['ffmpeg','-v','error','-y']
    raw=None
    if actor=='narrator':
        os.environ["HF_HUB_OFFLINE"]="1"
        import mlx.core as mx, numpy as np
        if model is None:
            from mlx_audio.tts.utils import load_model
            model=load_model(str(next(Path.home().glob('.cache/huggingface/hub/models--mlx-community--Qwen3-TTS-12Hz-1.7B-Base-6bit/snapshots/*'))))
        mx.random.seed(line.get('seed',1215))
        audio=next(model.generate(text=text,ref_audio=str(ref),ref_text=prompt,lang_code='chinese',temperature=.58,top_k=32,top_p=.87,max_tokens=round(len(text)*4.3)+40))
        raw=np.array(audio.audio,dtype='<f4').flatten().tobytes()
        args+=['-f','f32le','-ar',str(model.sample_rate),'-ac','1','-i','-']
        mx.clear_cache()
    else:
        voice={'owner':'Yunjian','guest':'Yunxi','visitor':'Xiaoxiao','clerk':'Yunyang'}[actor]
        cmd=[str(Path.home()/'comic/.venv/bin/python'),'-m','edge_tts','--voice',f'zh-CN-{voice}Neural','--rate=+3%','--text',text,'--write-media','-']
        raw=sp.check_output(cmd,timeout=60)
        args+=['-i','-']
    tmp=path.with_suffix('.tmp.wav')
    sp.run(args+['-ar','24000','-ac','1',str(tmp)],input=raw,check=True)
    if tmp.stat().st_size<8000: raise ValueError(text)
    tmp.replace(path)
    print(path.name[:7],round(path.stat().st_size/48000,2),text,flush=True)
    return path
def generate(lines):
    with (cache/'.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        for line in lines:
            gen(line)
if __name__=='__main__':
    for name in sys.argv[1:]:
        generate(json.loads(Path(name).read_text()))
