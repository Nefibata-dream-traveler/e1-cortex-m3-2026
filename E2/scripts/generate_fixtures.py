"""Generate clearly labelled synthetic Hindi acoustic fixtures, never human recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from assistant.audio import decode_wav,encode_wav
from assistant.intents import Intents
from assistant.tts import TTS

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--espeak')
    a=p.parse_args()
    tts=TTS(a.espeak)
    output=ROOT/'tests/fixtures'
    output.mkdir(parents=True,exist_ok=True)
    cases=[]
    profiles=[('calibration',165,50,'hi',None),
              ('slow_variant',145,45,'hi+m3',None),
              ('fast_noise',185,60,'hi+f3',25)]
    rng=np.random.default_rng(20261214)
    def save(name,pcm,**metadata):
        wav=encode_wav(pcm)
        (output/name).write_bytes(wav)
        cases.append({'file':name,'sha256':hashlib.sha256(wav).hexdigest(),
                      'audio_ms':round(len(pcm)/32,3),**metadata})
    for profile,speed,pitch,voice,snr in profiles:
        for command in Intents().commands:
            pcm=decode_wav(tts.synthesize(command['phrase'],speed=speed,pitch=pitch,voice=voice))
            if snr is not None:
                signal=np.frombuffer(pcm,dtype='<i2').astype(np.float64)
                power=float(np.sqrt(np.mean(signal*signal)))
                signal+=rng.normal(0,power/(10**(snr/20)),len(signal))
                pcm=np.clip(np.rint(signal),-32768,32767).astype('<i2').tobytes()
            save(f'{profile}-{command["id"]}.wav',pcm,expected_intent=command['id'],
                 text=command['phrase'],profile=profile,synthetic=True,
                 voice=voice,speed_wpm=speed,pitch=pitch,snr_db=snr)
    for index,text in enumerate(['मौसम कैसा है','दरवाजा खोलो','संगीत बजाओ','एक दो तीन']):
        pcm=decode_wav(tts.synthesize(text))
        save(f'negative-speech-{index}.wav',pcm,expected_intent=None,text=text,
             profile='negative',synthetic=True)
    save('negative-silence.wav',b'\x00'*64000,expected_intent=None,text='',profile='negative',synthetic=True)
    noise=np.clip(rng.normal(0,1500,32000),-32768,32767).astype('<i2').tobytes()
    save('negative-noise.wav',noise,expected_intent=None,text='',profile='negative',synthetic=True)
    (output/'manifest.json').write_text(json.dumps({'source':tts.version,
        'provenance':'Synthetic eSpeak NG Hindi speech and deterministic noise, not human recordings',
        'rate_hz':16000,'format':'mono PCM16 WAV','cases':cases},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Generated {len(cases)} real synthetic WAV files; calibration and two held-out profiles are labelled.')

if __name__=='__main__':
    main()
