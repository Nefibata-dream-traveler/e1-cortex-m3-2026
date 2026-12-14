"""Record local dependency and audio-format capabilities without recording audio."""
from datetime import datetime,timezone
import importlib.metadata
import json
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import sounddevice as sd
from assistant.tts import TTS

def main():
    tts=TTS()
    def supported(kind,**settings):
        try:
            (sd.check_input_settings if kind=='input' else sd.check_output_settings)(**settings)
            return True
        except Exception:
            return False
    info={
        'created_utc':datetime.now(timezone.utc).isoformat(),
        'system':platform.system(),'machine':platform.machine(),'python':platform.python_version(),
        'processor':platform.processor(),'espeak':tts.version,
        'packages':{name:importlib.metadata.version(name) for name in ['vosk','sounddevice','numpy','psutil']},
        'model_archive_sha256':json.loads((ROOT/'models/manifest.json').read_text())['sha256'],
        'expanded_model_bytes':sum(p.stat().st_size for p in (ROOT/'models/vosk-model-small-hi-0.22').rglob('*') if p.is_file()),
        'audio_capabilities':{
            'input_16khz_mono_pcm16_supported':supported('input',samplerate=16000,channels=1,dtype='int16'),
            'output_22050hz_mono_float32_supported':supported('output',samplerate=22050,channels=1,dtype='float32'),
            'microphone_recording_performed':False,'speaker_playback_performed':False,
        },
        'hardware_scope':'PC simulation. Capability queries do not constitute a human microphone or speaker loopback test.',
    }
    (ROOT/'results/environment.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(info,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
