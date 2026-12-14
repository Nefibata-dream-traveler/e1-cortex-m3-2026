"""Microphone is opened only when the user explicitly starts listen mode."""
import queue
import sounddevice as sd
from .audio import RATE, BLOCK_SAMPLES

class AudioOverflow(RuntimeError):
    pass

class Microphone:
    def __init__(self, device=None):
        self.device = device
        self.queue = queue.Queue(maxsize=20) # At most two seconds of PCM.
        self.failed = False
        self.stream = None

    def __enter__(self):
        def callback(data, frames, timing, status):
            if status:
                self.failed = True
            try:
                self.queue.put_nowait(bytes(data))
            except queue.Full:
                self.failed = True
        self.stream = sd.RawInputStream(samplerate=RATE,blocksize=BLOCK_SAMPLES,
                                       channels=1,dtype='int16',device=self.device,callback=callback)
        self.stream.start()
        return self

    def __iter__(self):
        while True:
            if self.failed:
                raise AudioOverflow('Microphone overflow: utterance discarded, no action executed')
            try:
                data = self.queue.get(timeout=2)
            except queue.Empty:
                raise TimeoutError('No microphone data received')
            if self.failed:
                raise AudioOverflow('Microphone overflow: utterance discarded, no action executed')
            yield data

    def validate(self):
        if self.failed:
            raise AudioOverflow('Microphone overflow: utterance discarded, no action executed')

    def __exit__(self, *args):
        if self.stream:
            self.stream.stop()
            self.stream.close()

def devices():
    return [{'index':i,'name':d['name'],'inputs':d['max_input_channels'],
             'outputs':d['max_output_channels'],'default_rate':d['default_samplerate']}
            for i,d in enumerate(sd.query_devices())]
