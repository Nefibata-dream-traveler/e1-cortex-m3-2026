"""Exercise real local ASR and TTS, fail-closed input and offline operation."""
import argparse
from dataclasses import asdict
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
from assistant.audio import decode_wav,file_blocks
from assistant.engine import Engine
from assistant.actions import Actions

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--espeak')
    p.add_argument('--offline-netns',action='store_true')
    a=p.parse_args()
    netns_verified=False
    if a.offline_netns:
        try:
            with socket.create_connection(('1.1.1.1',443),timeout=.2):
                raise AssertionError('Network namespace unexpectedly has external connectivity')
        except (OSError,TimeoutError):
            netns_verified=True
    manifest=json.loads((ROOT/'tests/fixtures/manifest.json').read_text(encoding='utf-8'))
    calls=[]
    def blocked(*args,**kwargs):
        calls.append(str(args[:1]))
        raise AssertionError('Runtime attempted Python network access')
    records=[]
    # Runtime starts AFTER explicit installation. Deny DNS/connect in Python;
    # CI additionally executes this whole process and TTS in an empty netns.
    with patch('socket.create_connection',blocked),patch('socket.getaddrinfo',blocked),patch.object(socket.socket,'connect',blocked):
        e=Engine(ROOT/'models/vosk-model-small-hi-0.22',espeak=a.espeak)
        grammar=e.intents.grammar()
        missing=[w for w in set(' '.join(grammar).split()) if e.model.vosk_model_find_word(w)<0]
        assert not missing, f'OOV grammar words: {missing}'
        for case in manifest['cases']:
            if case['profile'] not in {'calibration','negative'}:
                continue
            path=ROOT/'tests/fixtures'/case['file']
            assert hashlib.sha256(path.read_bytes()).hexdigest()==case['sha256']
            e.actions=Actions()
            before=asdict(e.actions.state)
            result,wav=e.process(file_blocks(decode_wav(path)))
            assert result['intent']==case['expected_intent'], f'{case["file"]}: {result["transcript"]} / {result["intent"]}'
            if case['expected_intent'] is not None:
                assert wav.startswith(b'RIFF') and len(wav)>44
            else:
                assert asdict(e.actions.state)==before and not result['action_executed']
            records.append({'case':case['file'],'passed':True,'transcript':result['transcript'],
                            'intent':result['intent'],'reply_wav_bytes':len(wav)})
        e.actions=Actions()
        for name in ['light_on','fan_on','status','light_off','fan_off','mute','unmute']:
            result,wav=e.process(file_blocks(decode_wav(ROOT/f'tests/fixtures/calibration-{name}.wav')))
            assert result['intent']==name
            if name=='status':
                assert result['state']['light'] and result['state']['fan']
                assert 'चालू' in result['reply']
        assert not e.actions.state.light and not e.actions.state.fan and not e.actions.state.muted
        records.append({'case':'seven-command-stateful-audio-session','passed':True})
        # Input health must be checked at the last possible point before an
        # action, including a callback overflow that occurs during decoding.
        class BrokenInput:
            def __iter__(self):
                yield from file_blocks(decode_wav(ROOT/'tests/fixtures/calibration-light_on.wav'))
            def validate(self):
                raise RuntimeError('injected input overflow')
        e.actions=Actions()
        try:
            e.process(BrokenInput())
            raise AssertionError('Overflow must abort the pending action')
        except RuntimeError as error:
            assert str(error)=='injected input overflow'
        assert not e.actions.state.light
        records.append({'case':'asynchronous-overflow-discards-action','passed':True})
        tone=(np.sin(np.arange(1600)*2*np.pi*440/16000)*4000).astype('<i2').tobytes()
        result,_=e.process(iter(lambda:tone,None))
        assert result['stop_reason']=='listen_timeout' and result['intent'] is None
        records.append({'case':'eight-second-input-bound','passed':True})
        with tempfile.TemporaryDirectory() as temp:
            original=Path.cwd()
            try:
                os.chdir(temp)
                e.process(file_blocks(decode_wav(ROOT/'tests/fixtures/calibration-time.wav')))
                assert not list(Path(temp).iterdir()), 'Runtime saved unsolicited files'
            finally:
                os.chdir(original)
        records.append({'case':'no-unsolicited-recordings-or-runtime-files','passed':True})
    assert not calls
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_*.py')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    assert result.wasSuccessful()
    report={'created_utc':datetime.now(timezone.utc).isoformat(),'all_passed':True,
            'acoustic_and_integration_cases':records,'logic_tests':result.testsRun,
            'python_network_attempts':len(calls),'os_network_namespace_verified':netns_verified,
            'provenance':'Real local decoding of declared synthetic WAV files, not human microphone speech',
            'platform':sys.platform,'espeak':e.tts.version}
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results/verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'PASS: {len(records)} acoustic/integration cases, {result.testsRun} logic tests, 0 Python network attempts; netns={netns_verified}')

if __name__=='__main__':
    main()
