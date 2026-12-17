"""Check the standard narrated delivery. Review detected intervals manually."""
import subprocess as sp, sys, json, re
from fractions import Fraction

def check(path):
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',path]))
    v,a=[next(s for s in info['streams'] if s['codec_type']==kind) for kind in ('video','audio')]
    errors=[]
    for stream,required in [(v,dict(codec_name='h264',width=1296,height=2304,pix_fmt='yuv420p',
                                   color_space='bt709',nb_frames='884')),
                            (a,dict(codec_name='aac',sample_rate='48000',channels=2))]:
        for key,value in required.items():
            if stream.get(key)!=value:
                errors.append(f'{key} expected {value} got {stream.get(key)}')
    for key in ('avg_frame_rate','r_frame_rate'):
        if Fraction(v[key])!=Fraction(30000,1001): errors.append(key)
    if abs(float(a['duration'])-float(v['duration']))>.05: errors.append('audio length')
    log=sp.run(['ffmpeg','-nostats','-xerror','-i',path,'-vf',
        'blackdetect=d=0.06:pix_th=0.07,freezedetect=n=-50dB:d=0.35','-af',
        'silencedetect=n=-48dB:d=0.5,ebur128=peak=true:framelog=verbose',
        '-f','null','-'],stderr=sp.PIPE,text=True,check=True).stderr
    for line in log.splitlines():
        if any(x in line for x in ('black_start','freeze_','silence_')): print('REVIEW',line)
    loud=float(re.findall(r'I:\s+([-\d.]+) LUFS',log)[-1])
    peak=float(re.findall(r'Peak:\s+([-\d.]+) dBFS',log)[-1])
    print('LUFS',loud,'dBTP',peak)
    if abs(loud+14)>1 or peak>-1: errors.append('mastering')
    if errors: raise SystemExit(', '.join(errors))
    if any(x in log for x in ("black_start","freeze_start","silence_start")): raise SystemExit("Review flagged intervals before release")
    print('Stream checks passed. Resolve REVIEW lines and complete visual and audio review.')
if __name__=='__main__':
    check(sys.argv[1])
