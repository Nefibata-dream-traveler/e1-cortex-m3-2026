"""Measure real local decoding, intent correctness, and optionally paced latency."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import platform
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import psutil
from assistant.engine import Engine
from assistant.actions import Actions
from assistant.audio import decode_wav,file_blocks

def percentile(values,n):
    return round(float(np.percentile(values,n)),3) if values else None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--espeak')
    p.add_argument('--baseline',action='store_true')
    p.add_argument('--realtime',action='store_true')
    p.add_argument('--profile',default='all',choices=['all','calibration','holdout','negative'])
    p.add_argument('--output',type=Path,default=ROOT/'results/benchmark.json')
    a=p.parse_args()
    manifest=json.loads((ROOT/'tests/fixtures/manifest.json').read_text(encoding='utf-8'))
    e=Engine(ROOT/'models/vosk-model-small-hi-0.22',espeak=a.espeak,grammar=not a.baseline)
    start=time.perf_counter()
    cases=[]
    for case in manifest['cases']:
        profile=case['profile']
        if a.profile!='all' and not (a.profile==profile or a.profile=='holdout' and profile in {'slow_variant','fast_noise'}):
            continue
        path=ROOT/'tests/fixtures'/case['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=case['sha256']:
            raise ValueError('Fixture hash mismatch: '+case['file'])
        e.actions=Actions() # Each labelled case is independent; session tests are separate.
        result,wav=e.process(file_blocks(decode_wav(path)),realtime=a.realtime)
        expected=case['expected_intent'] # Only the evaluator reads labels.
        correct=result['intent']==expected
        cases.append({'file':case['file'],'profile':profile,'expected_intent':expected,
                      'correct':correct,'reply_wav_bytes':len(wav),**result})
        print(f'{case["file"]}: expected={expected} actual={result["intent"]} correct={correct}',flush=True)
    positives=[c for c in cases if c['expected_intent'] is not None]
    negatives=[c for c in cases if c['expected_intent'] is None]
    delays=[c['timing']['response_after_speech_end_ms'] for c in positives if c['timing']['response_after_speech_end_ms'] is not None]
    summary={
        'created_utc':datetime.now(timezone.utc).isoformat(),
        'host':{'system':platform.system(),'release':platform.release(),'machine':platform.machine(),
                'processor':platform.processor(),'logical_cpus':psutil.cpu_count(),
                'memory_gib':round(psutil.virtual_memory().total/2**30,2),
                'python':platform.python_version(),'platform_scope':'PC simulation; not Raspberry Pi measurements'},
        'mode':'unconstrained_baseline' if a.baseline else 'limited_grammar',
        'fixture_provenance':manifest['provenance'],'profile_filter':a.profile,
        'realtime_replay':a.realtime,'model_load_ms':round(e.model_load_ms,3),
        'elapsed_s':round(time.perf_counter()-start,3),
        'rss_mib_after_run':round(psutil.Process().memory_info().rss/2**20,3),
        'summary':{
            'positive_cases':len(positives),'correct_positive':sum(c['correct'] for c in positives),
            'intent_accuracy':sum(c['correct'] for c in positives)/len(positives) if positives else None,
            'negative_cases':len(negatives),'rejected_negative':sum(c['correct'] for c in negatives),
            'false_accepts':sum(not c['correct'] for c in negatives),
            'processing_p50_ms':percentile([c['timing']['processing_ms'] for c in positives],50),
            'processing_p95_ms':percentile([c['timing']['processing_ms'] for c in positives],95),
            'response_after_speech_end_p50_ms':percentile(delays,50),
            'response_after_speech_end_p95_ms':percentile(delays,95),
            'response_after_speech_end_max_ms':round(max(delays),3) if delays else None,
            'all_paced_responses_under_2s':all(v<2000 for v in delays) if delays else None,
        },
        'latency_definition':'Paced PCM replay: end of last RMS-positive 100 ms source block to complete locally generated reply WAV; excludes playback duration and model cold start',
        'cases':cases,
    }
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary['summary'],ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
