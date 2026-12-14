from pathlib import Path
import argparse, json, subprocess, sys, importlib, shutil, hashlib, datetime
ROOT=Path(__file__).resolve().parents[1]
R=json.loads((ROOT/'runtime.json').read_text(encoding='utf-8'))
def dump(p,o):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def run(args,check=True):
    return subprocess.run([str(x) for x in args],capture_output=True,text=True,encoding='utf-8',errors='replace',check=check)
def probe(p):
    return json.loads(run([R['ffprobe'],'-v','error','-show_streams','-show_format','-of','json',p]).stdout)
def stamp(t):
    ms=round(float(t)*1000);s,ms=divmod(ms,1000);m,s=divmod(s,60);h,m=divmod(m,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'
def doctor(a):
    d={'paths':{},'python_modules':{},'packages':{}}
    for k,p in R.items():
        if k!='referenceProject':d['paths'][k]={'path':p,'exists':Path(p).exists()}
    for n in ['faster_whisper','PIL','requests','bs4','fitz','yaml']:
        try:importlib.import_module(n);d['python_modules'][n]=True
        except Exception as e:d['python_modules'][n]=str(e)
    for n in ['remotion','hyperframes','gsap','playwright-core','acorn']:
        p=ROOT/'node_modules'/n/'package.json'
        d['packages'][n]=json.loads(p.read_text())['version'] if p.exists() else None
    d['adu_pack_manifests']=len(list((ROOT/'skills/adu-motion-video/packs').rglob('manifest.json')))
    dump(ROOT/'tests/doctor.json',d);print(json.dumps(d,ensure_ascii=True,indent=2))
def scaffold(a):
    dst=Path(a.output).resolve()
    if dst.exists():raise RuntimeError('Destination must be new; existing files preserved')
    shutil.copytree(ROOT/'templates/remotion',dst)
    shutil.copy2(ROOT/'assets/sfx/pop.wav',dst/'public/pop.wav')
    pkg=json.loads((ROOT/'package.json').read_text());pkg['name']='editable-video-project'
    pkg['scripts']={'dev':'remotion studio src/index.tsx --no-open','render':'remotion render src/index.tsx Main renders/final.mp4 --codec h264 --audio-codec aac'}
    dump(dst/'package.json',pkg)
    (dst/'preview.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><title>Video preview</title><style>body{margin:0;padding:30px;background:#ece8df;color:#292724;font:18px Arial}video{width:min(100%,1280px);display:block;margin:auto}h1{text-align:center;font-size:24px}</style><h1>Video preview</h1><video src="renders/final.mp4" controls preload="metadata"></video></html>',encoding='utf-8')
    target=str(ROOT/'node_modules').replace("'","''");link=str(dst/'node_modules').replace("'","''")
    run(['powershell','-NoProfile','-Command',f"New-Item -ItemType Junction -Path '{link}' -Target '{target}' | Out-Null"])
    print(str(dst))
def transcribe(a):
    from faster_whisper import WhisperModel
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    model=WhisperModel(a.model,device='cpu',compute_type='int8',local_files_only=not a.allow_download)
    segs,info=model.transcribe(str(Path(a.input).resolve()),language=a.language,word_timestamps=True,vad_filter=True)
    records=[];srt=[]
    for i,s in enumerate(segs,1):
        records.append({'start':s.start,'end':s.end,'text':s.text,'words':[{'start':w.start,'end':w.end,'word':w.word} for w in s.words or []]})
        srt.append(f'{i}\n{stamp(s.start)} --> {stamp(s.end)}\n{s.text.strip()}\n')
    dump(out/'transcript-raw.json',{'language':info.language,'duration':info.duration,'segments':records})
    (out/'transcript-raw.srt').write_text('\n'.join(srt),encoding='utf-8')
    print(f'{len(records)} segments; raw transcript requires correction')
def asset(a):
    import requests
    p=Path(a.output).resolve()
    if p.exists():raise RuntimeError('Existing asset preserved; choose a new filename')
    p.parent.mkdir(parents=True,exist_ok=True)
    response=requests.get(a.url,timeout=90,headers={'User-Agent':'Mozilla/5.0'});response.raise_for_status()
    content=response.content
    if len(content)<64:raise RuntimeError('Download too small')
    if 'text/html' in response.headers.get('content-type','') and p.suffix.lower() not in ['.html','.htm']:
        raise RuntimeError('Received HTML instead of intended asset')
    p.write_bytes(content)
    d={'url':a.url,'source':a.source,'file':str(p),'use':a.use,'at':a.at,'display':a.display,'license':a.license,
       'downloaded':datetime.datetime.now().isoformat(),'sha256':hashlib.sha256(content).hexdigest(),'bytes':len(content),'content_type':response.headers.get('content-type')}
    try:d['media']=probe(p)
    except Exception:d['media']='Not ffprobe-readable; inspect document/image manually'
    ledger=p.parent/'sources.json';records=json.loads(ledger.read_text(encoding='utf-8')) if ledger.exists() else []
    records.append(d);dump(ledger,records);print(json.dumps(d,ensure_ascii=True))
def verify(a):
    from PIL import Image,ImageOps,ImageDraw
    p=Path(a.input).resolve();out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
    meta=probe(p);dump(out/'ffprobe.json',meta)
    video=next(s for s in meta['streams'] if s['codec_type']=='video');audio=[s for s in meta['streams'] if s['codec_type']=='audio']
    duration=float(meta['format']['duration']);num,den=map(float,video['r_frame_rate'].split('/'));fps=num/den
    dec=run([R['ffmpeg'],'-v','error','-xerror','-i',p,'-map','0:v?','-map','0:a?','-f','null','-'],False)
    (out/'decode.log').write_text(dec.stderr,encoding='utf-8')
    black=run([R['ffmpeg'],'-hide_banner','-i',p,'-vf','blackdetect=d=0.12:pix_th=0.08','-an','-f','null','-'],False)
    events=[s for s in black.stderr.splitlines() if 'black_start:' in s]
    (out/'blackdetect.log').write_text(black.stderr,encoding='utf-8')
    loud=run([R['ffmpeg'],'-hide_banner','-i',p,'-vn','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-'],False) if audio else None
    if loud:(out/'loudness.log').write_text(loud.stderr,encoding='utf-8')
    times=[max(0,min(duration-.05,(duration-.05)*i/11)) for i in range(12)]
    sheet=Image.new('RGB',(1280,4*266),'#eeeeee');draw=ImageDraw.Draw(sheet)
    for i,t in enumerate(times):
        f=out/f'frame-{i:02}.jpg'
        run([R['ffmpeg'],'-v','error','-ss',str(t),'-i',p,'-frames:v','1','-vf','scale=420:-2','-y',f])
        with Image.open(f) as im:
            thumb=ImageOps.contain(im,(420,236))
            sheet.paste(thumb,((i%3)*426+(420-thumb.width)//2,(i//3)*266+(236-thumb.height)//2))
        draw.text(((i%3)*426+8,(i//3)*266+239),f'{t:.2f}s',fill='black')
    sheet.save(out/'contact.jpg')
    issues=[]
    if dec.returncode:issues.append('Full decode failed')
    if video['width']!=a.width or video['height']!=a.height:issues.append('Resolution mismatch')
    if abs(fps-a.fps)>.001:issues.append('Frame rate mismatch')
    if a.duration is not None and abs(duration-a.duration)>.15:issues.append('Duration mismatch')
    if not audio:issues.append('Missing audio')
    result={'file':str(p),'duration':duration,'width':video['width'],'height':video['height'],'fps':fps,'audio_streams':len(audio),'full_decode_passed':dec.returncode==0,'black_candidates':events,'issues':issues,'requires_visual_and_listening_review':True}
    dump(out/'result.json',result);print(json.dumps(result,ensure_ascii=True,indent=2))
    if issues:sys.exit(1)

parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='command',required=True)
p=sub.add_parser('doctor');p.set_defaults(func=doctor)
p=sub.add_parser('scaffold');p.add_argument('output');p.set_defaults(func=scaffold)
p=sub.add_parser('transcribe');p.add_argument('input');p.add_argument('output');p.add_argument('--model',default='small');p.add_argument('--language',default='zh');p.add_argument('--allow-download',action='store_true');p.set_defaults(func=transcribe)
p=sub.add_parser('asset');p.add_argument('url');p.add_argument('output')
for opt in ['source','use','at','display']:p.add_argument('--'+opt,required=True)
p.add_argument('--license',default='unverified; inspect source terms');p.set_defaults(func=asset)
p=sub.add_parser('verify');p.add_argument('input');p.add_argument('output');p.add_argument('--width',type=int,default=1920);p.add_argument('--height',type=int,default=1080);p.add_argument('--fps',type=float,default=30);p.add_argument('--duration',type=float);p.set_defaults(func=verify)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');args=parser.parse_args();args.func(args)
