# mide aciertos (palabras) y demora de whisper.cpp con frases que se le dicen a FRIDAY; voces armadas por computadora
import subprocess, time, json, re, unicodedata, urllib.request, uuid, os, glob, io, wave
import numpy as np
from scipy.signal import resample_poly
M='C:/m/'
F=['Friday, poneme música tranquila.','Friday, subí el volumen al cincuenta por ciento.','Che Friday, qué hora es en Madrid.','Anotá que mañana tengo que llamar al contador.',
 'Friday, abrí el Spotify y poné algo de Soda Stereo.','Mové el dentista para el jueves a las cinco de la tarde.','Friday.','Friday, apagá las luces del living.','Qué tengo hoy en la agenda.',
 'Friday, recordame sacar la basura en veinte minutos.','Cerrá todas las ventanas menos el navegador.','Cuánto es doscientos treinta por cuatro.','Friday, qué clima va a hacer el sábado en Buenos Aires.',
 'Poné modo oscuro.','Siguiente canción.','Friday, callate un rato.','Buscame vuelos baratos a Córdoba para febrero.','Contame un chiste corto.','Friday, bajá el brillo de la pantalla.','Mandale a mamá que llego tarde.']
P='Friday, asistente de voz en español rioplatense. Friday, poneme, abrí, subí, anotá, cerrá.'
NUM={'50':'cincuenta','20':'veinte','230':'doscientos treinta','4':'cuatro','5':'cinco','17:00':'cinco','%':' por ciento'}
def lim(t):
    t=t.lower()
    for a,b in sorted(NUM.items(),key=lambda x:-len(x[0])): t=t.replace(a,b)
    t=''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn'); return re.sub(r'[^a-z0-9 ]',' ',t).split()
def dist(a,b):
    d=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        p=d[:]; d[0]=i
        for j,y in enumerate(b,1): d[j]=min(p[j]+1,d[j-1]+1,p[j-1]+(x!=y))
    return d[-1]
rng=np.random.default_rng(3); A=[]
for v in ('es_AR-daniela-high','es_MX-claude-high','es_ES-davefx-medium','es_ES-sharvard-medium'):
    for i,f in enumerate(F):
        o=f'{M}{v}-{i}.wav'; subprocess.run([M+'piper/piper.exe','-m',M+v+'.onnx','-f',o],input=f.replace('Friday','Fráidei').encode(),capture_output=True)
        if not os.path.exists(o) or os.path.getsize(o)<2000: print('sin voz',v,i); continue
        w=wave.open(o); sr=w.getframerate(); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(float)/32768
        x=resample_poly(x,16000,sr); x=np.concatenate([np.zeros(4800),x,np.zeros(8000)])
        for snr in (99,12):
            y=x if snr==99 else x+rng.normal(size=len(x)).cumsum()*0+np.convolve(rng.normal(size=len(x)),np.ones(6)/6,'same')*np.sqrt((x**2).mean()/10**(snr/10))*2.4
            b=io.BytesIO(); q=wave.open(b,'wb'); q.setnchannels(1); q.setsampwidth(2); q.setframerate(16000); q.writeframes((np.clip(y,-1,1)*32767).astype(np.int16).tobytes()); q.close()
            A.append((f,v,snr,len(y)/16000,b.getvalue()))
def pedir(port,wav):
    B=uuid.uuid4().hex; p=b''
    for k,v in (('response_format','verbose_json'),('temperature','0'),('prompt',P),('language','es')): p+=f'--{B}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    p+=f'--{B}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()+wav+f'\r\n--{B}--\r\n'.encode()
    r=urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{port}/inference',p,{'Content-Type':'multipart/form-data; boundary='+B}),timeout=90); return json.loads(r.read())
exe=[e for e in glob.glob(M+'whisper-bin-x64/**/whisper-server.exe',recursive=True)][0]; print(exe, os.cpu_count(),'hilos', os.environ.get('PROCESSOR_IDENTIFIER')); port=8990
for mod in ('base-q5_1','small-q5_1','large-v3-turbo-q5_0'):
  for ac in (0,512):
    port+=1; t=time.time(); s=subprocess.Popen([exe,'-m',M+mod+'.bin','--host','127.0.0.1','--port',str(port),'-l','es','-t',str(os.cpu_count())]+(['-ac',str(ac)] if ac else []),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(120):
        try: urllib.request.urlopen(f'http://127.0.0.1:{port}/',timeout=2); break
        except Exception: time.sleep(.25)
    arr=time.time()-t; e={99:[0,0],12:[0,0]}; T=[]; bien=0; fri=[0,0]; mal=[]; sub=A if mod!='large-v3-turbo-q5_0' else A[:40]
    for f,v,snr,d,w in sub:
        t=time.time()
        try: j=pedir(port,w); x=' '.join(j.get('text','').split())
        except Exception as ex: x='ERR '+str(ex)
        T.append(time.time()-t); a,b=lim(f),lim(x); k=dist(a,b); e[snr][0]+=k; e[snr][1]+=len(a); bien+=k==0
        if 'friday' in a: fri[1]+=1; fri[0]+='friday' in b
        if k and len(mal)<9: mal.append(f'{f} → {x} ({v[:5]},{snr})')
    mem=subprocess.run(['powershell','-c',f'(Get-Process -Id {s.pid}).PeakWorkingSet64/1MB'],capture_output=True,text=True).stdout.strip()
    print(f'\n== {mod} ac={ac}: arranca {arr:.1f}s · mediana {np.median(T):.2f}s peor {max(T):.2f}s · frases perfectas {bien}/{len(sub)} · palabras mal limpio {100*e[99][0]/max(1,e[99][1]):.0f}% ruido {100*e[12][0]/max(1,e[12][1]):.0f}% · Friday {fri[0]}/{fri[1]} · memoria {mem} MB',flush=True); print('\n'.join('   '+m for m in mal),flush=True); s.kill()
