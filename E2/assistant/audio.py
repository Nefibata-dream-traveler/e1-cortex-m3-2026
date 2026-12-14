import io
from pathlib import Path
import wave
import numpy as np

RATE = 16000
BLOCK_SAMPLES = 1600

def decode_wav(data, rate=RATE):
    """Read PCM16 WAV and resample to a mono model input. No ffmpeg needed."""
    if isinstance(data, (str, Path)):
        data = Path(data).read_bytes()
    with wave.open(io.BytesIO(data), 'rb') as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != 'NONE':
            raise ValueError('Expected an uncompressed 16-bit PCM WAV')
        channels, source_rate = wav.getnchannels(), wav.getframerate()
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').astype(np.float64)
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if source_rate != rate and len(samples):
        length = round(len(samples) * rate / source_rate)
        samples = np.interp(np.arange(length) * source_rate / rate,
                            np.arange(len(samples)), samples)
    return np.clip(np.rint(samples), -32768, 32767).astype('<i2').tobytes()

def encode_wav(pcm, rate=RATE):
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    return buffer.getvalue()

def rms(pcm):
    x = np.frombuffer(pcm, dtype='<i2').astype(np.float64)
    return float(np.sqrt(np.mean(x*x))/32768.0) if len(x) else 0.0

def play_wav(data, gain=1.0, device=None):
    if not data:
        return
    import sounddevice as sd
    with wave.open(io.BytesIO(data), 'rb') as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2').astype(np.float32)/32768.0
        channels, rate = wav.getnchannels(), wav.getframerate()
    samples = (samples*max(0.0,min(1.0,gain))).reshape(-1,channels)
    sd.play(samples, samplerate=rate, device=device, blocking=True)

def file_blocks(pcm, trailing_silence_ms=800):
    data = pcm + b'\x00' * (RATE * 2 * trailing_silence_ms // 1000)
    for i in range(0,len(data),BLOCK_SAMPLES*2):
        block = data[i:i+BLOCK_SAMPLES*2]
        yield block.ljust(BLOCK_SAMPLES*2,b'\x00')
