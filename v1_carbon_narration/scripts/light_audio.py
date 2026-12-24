"""Mandarin short-form mix. Time actual takes, then place captions and foley."""
from pathlib import Path
import json, os, subprocess as sp, re
import numpy as np
from light_profile import directed_beats, check, VOICE, digest
from voice_v2 import key,version
sr=24000
rng=np.random.default_rng(33)
PYVOICE=Path.home()/'TVC/jx_v5_tvc/07_tandian/02_audio/work/.voice_venv/bin/python'
def silence(s):return np.zeros(int(sr*s))
def impact(f,d,g,low=False):
 t=np.arange(int(sr*.57))/sr
 v=0*t
 for i,r in enumerate([1,1.52,2.05,2.77,3.45] if not low else [1,1.37,2.38,4.06]):
  v+=np.sin(2*np.pi*f*r*t)*np.exp(-(1+.65*i)*t/d)/(1+i*.65)
 n=rng.normal(size=len(v))
 v+=n*np.exp(-t/.005)*.63
 return v*g
def ice(extra=0):
 y=silence(1.32)
 for at,f,g in [(0,2060,.135),(.061,3140,.06),(.161,2160,.13),(.336,1860,.085),(.372,1980,.091),(.493,3200,.055),(.59,2320,.041)]:
  j=int(at*sr)
  y[j:j+int(.57*sr)]+=impact(f,.048,g*.7)+impact(f*.34,.031,g*.67,True)+impact(3340,.073,g*.36)
  for _ in range(5):
   k=j+int(rng.uniform(0,.065)*sr)
   y[k:k+int(.57*sr)]+=impact(rng.uniform(580,2800),.016,g*.29,True)
 if extra:
  for at in rng.uniform(0,.64,20):
   j=int(at*sr)
   y[j:j+int(.57*sr)]+=impact(rng.uniform(1250,3450),.046,.03)
 return y

def sound(fx):
    if fx in ('ice','crush'): return ice(fx=='crush')
    if fx in ('paper','rip','water','train'):
        duration={'paper':.4,'rip':.43,'water':1.18,'train':1.45}[fx]
        t=np.arange(round(duration*sr))/sr
        noise=rng.normal(size=len(t))
        if fx in ('paper','rip'):
            x=np.diff(noise,prepend=0)*(.68+.32*np.sin(2*np.pi*(17 if fx=='rip' else 4)*t))
            return x*np.sin(np.pi*t/duration)**1.5*(.041 if fx=='rip' else .021)
        x=np.convolve(noise,np.hanning(26),'same')/4
        if fx=='train': x*=np.maximum(0,np.cos(t*2*np.pi*4.5))**4
        return x*np.sin(np.pi*t/duration)**2*.061
    if fx=='drop':
        t=np.arange(sr//3)/sr
        return np.sin(2*np.pi*(490*t+1650*t*t))*np.exp(-t/.052)*.19
    f,d,g={'cup':(195,.047,.21),'door':(105,.073,.18),'stamp':(132,.042,.21),'coin':(2460,.1,.105),
           'bell':(1075,.16,.084),'knock':(255,.035,.15),'key':(890,.022,.1),'wood':(332,.047,.14)}[fx]
    y=impact(f,d,g,f<500)
    if fx in ('key','coin','knock'):
        for pos in ([.105,.31,.41] if fx=='key' else [.19]):
            i=int(pos*sr)
            y[i:]+=impact(f*1.08,d,g*.68,f<500)[:-i]
    return y

def voice(b):
    x=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(key(b)),'-af','highpass=f=72,lowpass=f=10800','-ar',str(sr),'-ac','1','-f','f32le','-']),dtype='<f4').copy()
    x/=np.max(abs(x))+1e-10
    w=np.hanning(1081); w/=w.sum()
    rms=np.sqrt(np.maximum(0,np.convolve(x*x,w,'same')))
    x*=.22+.78*np.minimum(rms/.059,1)**.9
    idx=np.flatnonzero(abs(x)>.028)
    x=x[max(0,idx[0]-1020):idx[-1]+2100]
    x[:440]*=np.linspace(0,1,440)
    x[-350:]*=np.linspace(1,0,350)
    return x*min(.093/x.std(),.98/np.abs(x).max())

def compact(x,cap):
    # Keep consonants and breaths, only remove the middle of long quiet gaps.
    energy=np.max(abs(x[:len(x)//120*120]).reshape(-1,120),axis=1)
    start,end=np.where(np.diff(np.r_[0,(energy<.011).astype(int),0])!=0)[0].reshape(-1,2).T
    for a,b in reversed(list(zip(start,end))):
        if b-a>cap+6:
            lo=(a+cap//2)*120;hi=(b-cap//2)*120
            f=np.linspace(0,1,120)
            x=np.r_[x[:lo],x[lo:lo+120]*(1-f)+x[hi-120:hi]*f,x[hi:]]
    return x

def prepare(b,chat):
    x=voice(b)
    if not chat:return x
    return compact(x,b.get('silence_cap',28 if b.get('actor','narrator')=='narrator' else 30))

def tempo(x,rate):
    if abs(rate-1)<.002:return x
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-f','f32le','-ar',str(sr),'-ac','1','-i','-','-af',f'atempo={rate}','-f','f32le','-'],input=x.astype('<f4').tobytes()),dtype='<f4')

from caption_phrases import chunks as subtitle_chunks, audit as audit_captions

def captions(x,start,text,extra=()):
    parts=subtitle_chunks(text,extra)
    weights=np.array([len(p.strip('？！'))+.55 for p in parts])
    ends=np.cumsum(weights)/weights.sum()
    env=np.mean(np.abs(x[:len(x)//240*240].reshape(-1,240)),axis=1)
    last=0
    for i,(p,t) in enumerate(zip(parts,ends)):
        end=len(x)/sr
        if i<len(parts)-1:
            k=np.arange(len(env))
            score=np.convolve(env,np.ones(6)/6,'same')+.045*((k-t*len(env))/22)**2
            end=max(last+.17,np.argmin(score)/100)
        yield dict(start=round(start+last,3),end=round(start+end,3),word=p)
        last=end

import carbon_profile as carbon

def original_audio(path,b):
    start,end=b['clip']
    raw=sp.check_output(['ffmpeg','-v','error','-ss',str(start),'-i',str(path),'-t',str(end-start),
                         '-map','0:a:0','-vn','-ac','1','-ar',str(sr),'-f','f32le','-'])
    pcm=np.frombuffer(raw,dtype='<f4').copy()
    if abs(len(pcm)/sr-(end-start))>.035 or not np.isfinite(pcm).all() or pcm.std()<.0005:
        raise ValueError('原声缺失、静音或截断 '+str(path))
    pcm[:240]*=np.linspace(0,1,240)
    pcm[-240:]*=np.linspace(1,0,240)
    return pcm*min(.099/pcm.std(),.96/np.max(abs(pcm)))

def render(m,segments,card,audio,out,tag,manifest):
    check(m)
    locked=carbon.active(m)
    if locked: carbon.freeze(m,manifest.parent)
    shots=segments+([card] if card and not locked else [])
    flat=[b for shot in shots for b in directed_beats(m,shot)]
    if locked:
        for b in flat: carbon.check_beat(b,True)
    spoken=lambda b: carbon.speech(b) if locked else b
    jobspec=[spoken(b) for b in flat if not carbon.original(b)]
    missing=[b for b in jobspec if not key(b).is_file() or key(b).stat().st_size<8000]
    if missing:
        jobs=audio/f'takes_{tag}.json'
        jobs.write_text(json.dumps(missing,ensure_ascii=False,indent=2))
        sp.run([str(PYVOICE),str(Path(__file__).with_name('voice_v2.py')),str(jobs)],check=True)
    chat=m.get("delivery","chat_b")=="chat_b"
    def take(shot,b):
        if carbon.original(b): return original_audio(carbon.clip_path(manifest.parent,shot['id']),b)
        return prepare(spoken(b),chat)
    groups=[[(b,take(shot,b)) for b in directed_beats(m,shot)] for shot in shots]
    def params(gr,factor):
        gaps=[b.get('pause',.3) for b,x in gr]
        if locked:
            return [(b,x,1.,gap) for (b,x),gap in zip(gr,gaps)]
        dur=[len(x)/sr/b.get('rate',1) for b,x in gr]
        factor=max(factor,sum(dur)/(7.83-sum(gaps)))
        return [(b,x,min(1.20,max(.95,b.get('rate',1)*factor)),gap) for (b,x),gap in zip(gr,gaps)]
    def estimate(f):
        return sum(len(x)/sr/r+gap for gr in groups for b,x,r,gap in params(gr,f))
    factor=1.
    if card and not locked:
        while estimate(factor)>105 and factor<1.2:factor+=.01

    chunks=[silence(.075)]
    pos=len(chunks[0]);words=[];records=[];cues=[];bounds=[0.]
    for i,gr in enumerate(groups):
        for j,(b,x,r,gap) in enumerate(params(gr,factor)):
            y=tempo(x,r);t=pos/sr
            for row in captions(y,t,b['text'],m.get('caption_terms',())):
                if locked: row['role']=not carbon.narrator(b)
                words.append(row)
            end=t+len(y)/sr
            if b.get('fx'):cues.append((end+.035,b['fx']))
            chunks.extend([y,silence(gap)])
            pos+=len(y)+len(chunks[-1])
            if carbon.original(b):
                path=carbon.clip_path(manifest.parent,i+1)
                meta=dict(take=path.name,source_sha256=carbon.hash_file(path))
            else:
                meta=dict(take=key(spoken(b)).name,spoken_text=spoken(b)['text'])
            records.append(dict(b,shot=i+1,at=round(t,3),end=round(end,3),speed=round(r,3),**meta))
        if i==len(groups)-1 and card and not locked:
            ep_dur=float(m.get('epilogue_duration',2.4))
            pos+=round(max(.45,ep_dur-(pos/sr-bounds[-1]))*sr)
        bounds.append(pos/sr)
    if locked and card:
        ep_dur=float(m.get('epilogue_duration',2.4))
        pos+=round(.20*sr)
        bounds[-1]=pos/sr
        pos+=round(ep_dur*sr)
        bounds.append(pos/sr)
    audit_captions(words,m.get('caption_terms',()),''.join(b['text'] for b in flat))
    spans=np.diff(bounds)
    if card and bounds[-1]<48:
        raise ValueError(f'实测仅 {bounds[-1]:.1f} 秒。请补充有来源的具体细节或人物反应，保留语速和自然停顿。')
    if max(spans)>8.01 or (card and bounds[-1]>107.9):
        if locked: raise ValueError('原速超时，调整停顿或镜头分配，禁止删原稿或强制加速 '+str(spans.round(2)))
        raise ValueError('调整超长镜头文本或停顿 '+str(spans.round(2)))
    x=np.concatenate(chunks)
    x=np.pad(x,(0,pos-len(x)))
    fx=np.zeros(len(x))
    for t,name in cues:
        k=round(t*sr)
        snd=sound(name)[:len(fx)-k];fx[k:k+len(snd)]+=snd
    for path,wav in [(audio/f'narration_{tag}.mp3',x),(out/f'sfx_{tag}.wav',fx),(out/f'mixed_{tag}.m4a',x+fx)]:
        sp.run(['ffmpeg','-loglevel','error','-y','-f','f32le','-ar',str(sr),'-ac','1','-i','-','-ar','48000','-b:a','160k',str(path)],input=np.tanh(wav*1.35).astype('<f4').tobytes(),check=True)
    log=dict(delivery=m.get("delivery","chat_b"),voice=VOICE,profile=version,style=m['style'],tone=m['tone'],takes=records,cues=cues,bounds=bounds,manifest_sha256=digest(manifest))
    (audio/f'words_{tag}.json').write_text(json.dumps(words,ensure_ascii=False,indent=2))
    if locked: log['production_profile']=carbon.PROFILE
    log['caption_sha256']=digest(audio/f'words_{tag}.json')
    log['caption_policy']='protected_terms_v1'
    (out/f'mix_{tag}.json').write_text(json.dumps(log,ensure_ascii=False,indent=2))
    print('V2',m['slug'],round(bounds[-1],2),spans.round(2),flush=True)
    return words,bounds
