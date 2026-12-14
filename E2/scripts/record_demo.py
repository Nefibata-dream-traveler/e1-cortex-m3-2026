"""Record real offline pipeline outputs for an explicitly synthetic audio-file demo."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from assistant.engine import Engine
from assistant.audio import decode_wav,file_blocks

def main():
    output=ROOT/'demo'
    (output/'replies').mkdir(parents=True,exist_ok=True)
    e=Engine(ROOT/'models/vosk-model-small-hi-0.22')
    steps=['hello','light_on','fan_on','status','negative-speech-0','light_off','fan_off','time','exit']
    records=[]
    commands={c['id']:c for c in e.intents.commands}
    for index,name in enumerate(steps):
        filename=f'{name}.wav' if name.startswith('negative') else f'calibration-{name}.wav'
        source=ROOT/'tests/fixtures'/filename
        pcm=decode_wav(source)
        result,wav=e.process(file_blocks(pcm),realtime=True)
        relative=f'replies/{index:02d}-{name}.wav'
        (output/relative).write_bytes(wav)
        records.append({'name':name,'input_file':f'../tests/fixtures/{filename}',
                        'input_text':commands[name]['phrase'] if name in commands else 'मौसम कैसा है',
                        'input_ms':len(pcm)/32,'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                        'reply_file':relative,'reply_sha256':hashlib.sha256(wav).hexdigest(),
                        'actual_result':result})
        print(name,result['intent'],result['timing']['response_after_speech_end_ms'],flush=True)
    (output/'session.json').write_text(json.dumps({
        'created_utc':datetime.now(timezone.utc).isoformat(),'model_load_ms':round(e.model_load_ms,3),
        'provenance':'Actual paced offline processing of synthetic Hindi WAV inputs; telemetry replay video, not a microphone recording or screen capture',
        'simulated_appliances':True,'espeak':e.tts.version,'steps':records},
        ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    main()
