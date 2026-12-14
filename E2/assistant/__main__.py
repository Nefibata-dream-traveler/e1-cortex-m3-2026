import argparse
import json
import os
from pathlib import Path
import sys

from .intents import ROOT

def main():
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description='Offline Hindi voice assistant: local ASR, actions and TTS')
    p.add_argument('mode',choices=['listen','file','devices','commands'])
    p.add_argument('--model',default=str(ROOT/'models/vosk-model-small-hi-0.22'))
    p.add_argument('--espeak')
    p.add_argument('--wav',type=Path)
    p.add_argument('--save-reply',type=Path,help='Explicitly opt in to saving generated audio')
    p.add_argument('--play',action='store_true',help='Play audio in file mode; listen mode always plays unless muted')
    p.add_argument('--realtime',action='store_true',help='Pace file PCM as a live stream for honest response timing')
    p.add_argument('--input-device',type=int)
    p.add_argument('--output-device',type=int)
    p.add_argument('--baseline',action='store_true')
    a=p.parse_args()
    if a.mode=='devices':
        from .microphone import devices
        print(json.dumps(devices(),ensure_ascii=False,indent=2))
        return 0
    if a.mode=='commands':
        from .intents import Intents
        print(json.dumps(Intents().commands,ensure_ascii=False,indent=2))
        return 0
    from .engine import Engine
    from .audio import decode_wav,file_blocks,play_wav
    e=Engine(a.model,espeak=a.espeak,grammar=not a.baseline)
    def respond(blocks,realtime,clocked_source=False):
        result,wav=e.process(blocks,realtime=realtime,clocked_source=clocked_source)
        if a.save_reply and wav:
            a.save_reply.parent.mkdir(parents=True,exist_ok=True)
            a.save_reply.write_bytes(wav)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        return result,wav
    if a.mode=='file':
        if not a.wav:
            p.error('--wav is required in file mode')
        result,wav=respond(file_blocks(decode_wav(a.wav)),a.realtime)
        if a.play:
            play_wav(wav,gain=0 if e.actions.state.muted else e.actions.state.volume,device=a.output_device)
        return 0 if result['intent'] else 2
    from .microphone import Microphone,AudioOverflow
    print('Offline Hindi assistant ready. Microphone active only while listening; Ctrl+C stops.',flush=True)
    while e.actions.state.running:
        try:
            # Half duplex: close input before playing replies, preventing the
            # recognizer from executing its own spoken response.
            with Microphone(a.input_device) as microphone:
                result,wav=respond(microphone,False,clocked_source=True)
            play_wav(wav,gain=0 if e.actions.state.muted else e.actions.state.volume,device=a.output_device)
        except (AudioOverflow,TimeoutError) as error:
            print(json.dumps({'discarded':True,'error':str(error)},ensure_ascii=False),flush=True)
    return 0

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('\nStopped. No microphone recordings saved.')
        raise SystemExit(0)
