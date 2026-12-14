"""Streaming on-device speech pipeline with bounded utterances and no network."""
import json
import os
from pathlib import Path
import time

os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')

from vosk import Model, KaldiRecognizer, SetLogLevel
from .actions import Actions
from .audio import RATE, BLOCK_SAMPLES, rms
from .intents import Intents
from .tts import TTS

class Engine:
    def __init__(self, model_path, espeak=None, grammar=True, silence_ms=450, threshold=0.008):
        path = Path(model_path)
        if not (path/'am/final.mdl').is_file():
            raise FileNotFoundError('Hindi model is missing. Run scripts/download_model.py during setup first.')
        SetLogLevel(-1)
        self.intents = Intents()
        self.actions = Actions()
        self.tts = TTS(espeak)
        self.grammar = grammar
        self.silence_ms = silence_ms
        self.threshold = threshold
        started = time.perf_counter()
        self.model = Model(str(path)) # Explicit local path; never Model(lang=...).
        self.model_load_ms = (time.perf_counter()-started)*1000

    def recognizer(self):
        args = [self.model, RATE]
        if self.grammar:
            args.append(json.dumps(self.intents.grammar(),ensure_ascii=False))
        recognizer = KaldiRecognizer(*args)
        recognizer.SetWords(True)
        return recognizer

    def process(self, blocks, realtime=False, clocked_source=False):
        started = time.perf_counter()
        rec = self.recognizer()
        recognizer_ready = time.perf_counter()
        stream_start = recognizer_ready
        consumed = 0
        voiced_samples = 0
        last_voice_samples = 0
        silence_samples = 0
        segments = []
        asr_compute_ms = 0.0
        stop_reason = 'end_of_source'
        for block in blocks:
            if not block or len(block)%2:
                raise ValueError('Input must contain complete PCM16 samples')
            count = len(block)//2
            consumed += count
            if realtime:
                time.sleep(max(0.0,stream_start+consumed/RATE-time.perf_counter()))
            active = rms(block) >= self.threshold
            if active:
                voiced_samples += count
                last_voice_samples = consumed
                silence_samples = 0
            elif last_voice_samples:
                silence_samples += count
            work_start = time.perf_counter()
            if rec.AcceptWaveform(block):
                segments.append(json.loads(rec.Result()))
            asr_compute_ms += (time.perf_counter()-work_start)*1000
            if last_voice_samples and silence_samples*1000/RATE >= self.silence_ms:
                stop_reason = 'silence_endpoint'
                break
            if consumed >= RATE*8:
                stop_reason = 'listen_timeout'
                break
        final_start = time.perf_counter()
        segments.append(json.loads(rec.FinalResult()))
        asr_compute_ms += (time.perf_counter()-final_start)*1000
        text = ' '.join(segment.get('text','') for segment in segments).strip()
        words = [word for segment in segments for word in segment.get('result',[])]
        confidence = sum(word['conf'] for word in words)/len(words) if words else 0.0
        enough_speech = voiced_samples >= RATE*0.15
        intent = self.intents.parse(text, confidence) if enough_speech and stop_reason != 'listen_timeout' else None
        if hasattr(blocks,'validate'):
            blocks.validate() # Recheck asynchronous overflow before any state mutation.
        nlu_done = time.perf_counter()
        action = self.actions.execute(intent)
        tts_begin = time.perf_counter()
        wav = self.tts.synthesize(action['reply']) if enough_speech else b''
        ready = time.perf_counter()
        # File replay has an exact source clock. Live blocks already arrive in
        # real time; start clock is when the microphone stream is opened.
        response_after_speech_end_ms = ((ready-stream_start)-last_voice_samples/RATE)*1000 if last_voice_samples else None
        result = {
            'transcript': text, 'confidence': round(confidence,4), 'intent': intent,
            **action, 'stop_reason': stop_reason, 'source_ms': round(consumed*1000/RATE,2),
            'voiced_ms': round(voiced_samples*1000/RATE,2),
            'timing': {
                'recognizer_init_ms': round((recognizer_ready-started)*1000,3),
                'asr_compute_ms': round(asr_compute_ms,3),
                'tts_ms': round((ready-tts_begin)*1000,3),
                'total_wall_ms': round((ready-started)*1000,3),
                'processing_ms': round((recognizer_ready-started)*1000+asr_compute_ms+(ready-nlu_done)*1000,3),
                'response_after_speech_end_ms': round(max(0.0,response_after_speech_end_ms),3)
                    if response_after_speech_end_ms is not None and (realtime or clocked_source) else None,
                'realtime_replay': realtime,
                'clocked_source': clocked_source,
            },
        }
        return result, wav
