"""Invoke local eSpeak NG with text on stdin. No shell or cloud fallback."""
import os
from pathlib import Path
import shutil
import subprocess

class TTS:
    def __init__(self, executable=None, speed=165):
        self.executable = executable or os.getenv('E2_ESPEAK') or shutil.which('espeak-ng')
        if not self.executable or not Path(self.executable).exists():
            raise FileNotFoundError('Install eSpeak NG or set E2_ESPEAK to its executable')
        self.speed = speed
        self.version = subprocess.run([self.executable,'--version'], capture_output=True,
                                      text=True,encoding='utf-8',errors='replace',check=True).stdout.splitlines()[0]

    def synthesize(self, text, speed=None, pitch=50, voice='hi'):
        process = subprocess.run([self.executable,'-v',voice,'-s',str(speed or self.speed),
                                  '-p',str(pitch),'--stdout','--stdin'],
                                 input=text.encode('utf-8'),capture_output=True,
                                 timeout=10,check=True,
                                 creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if not process.stdout.startswith(b'RIFF') or len(process.stdout) <= 44:
            raise RuntimeError('eSpeak NG did not produce PCM WAV audio')
        return process.stdout
