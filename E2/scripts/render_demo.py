"""Render captured speech, replies and state telemetry into an honest demo video.

Optional authoring dependency: Pillow. Needs local FFmpeg and a Devanagari font.
This renders telemetry, not a fabricated desktop screenshot or human recording.
"""
import argparse
import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import wave
from PIL import Image,ImageDraw,ImageFont,features

ROOT=Path(__file__).resolve().parents[1]
WIDTH,HEIGHT,FPS=1280,720,15

def pcm16(data):
    with wave.open(io.BytesIO(data),'rb') as w:
        if w.getnchannels()!=1 or w.getsampwidth()!=2:
            raise ValueError('Expected mono PCM16 demo audio')
        rate=w.getframerate()
        samples=w.readframes(w.getnframes())
    if rate==16000:return samples
    # Authoring uses stdlib only for samples: delegate resampling to FFmpeg in
    # the final mix by normalizing replies to 16 kHz with a subprocess below.
    return None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ffmpeg',default=shutil.which('ffmpeg'))
    p.add_argument('--font')
    p.add_argument('--work',type=Path,required=True)
    a=p.parse_args()
    if not a.ffmpeg:raise FileNotFoundError('FFmpeg is required to author the demo')
    a.work.mkdir(parents=True,exist_ok=True)
    candidates=[a.font,'C:/Windows/Fonts/Nirmala.ttc','/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf']
    fontpath=next((s for s in candidates if s and Path(s).exists()),None)
    if not fontpath:raise FileNotFoundError('Install Noto Sans Devanagari or pass --font')
    regular=ImageFont.truetype(fontpath,27)
    heading=ImageFont.truetype(fontpath,38)
    small=ImageFont.truetype(fontpath,20)
    shaped_with='Pillow libraqm'
    text_shaper=None
    if not features.check_feature('raqm'):
        # Standard Windows Pillow lacks libraqm. Shape Devanagari explicitly;
        # drawing code points separately would break conjuncts and vowel order.
        import freetype
        import uharfbuzz as hb
        hbface=hb.Face(Path(fontpath).read_bytes())
        @lru_cache(maxsize=8)
        def shaping_font(size):
            font=hb.Font(hbface)
            font.scale=(size*64,size*64)
            hb.ot_font_set_funcs(font)
            face=freetype.Face(fontpath)
            face.set_pixel_sizes(0,size)
            return font,face
        def text_shaper(image,position,text,pillow_font,fill):
            font,face=shaping_font(pillow_font.size)
            buf=hb.Buffer()
            buf.add_str(text)
            buf.direction='ltr'
            buf.script='deva'
            buf.language='hi'
            hb.shape(font,buf)
            x,y=position
            baseline=y+face.size.ascender/64
            for info,pos in zip(buf.glyph_infos,buf.glyph_positions):
                face.load_glyph(info.codepoint,freetype.FT_LOAD_RENDER)
                glyph=face.glyph
                bitmap=glyph.bitmap
                if bitmap.width and bitmap.rows:
                    mask=Image.frombytes('L',(bitmap.width,bitmap.rows),bytes(bitmap.buffer),
                                         'raw','L',abs(bitmap.pitch),1)
                    point=(round(x+pos.x_offset/64+glyph.bitmap_left),
                           round(baseline-pos.y_offset/64-glyph.bitmap_top))
                    image.paste(Image.new('RGB',mask.size,fill),point,mask)
                x+=pos.x_advance/64
            return x
        shaped_with='HarfBuzz + FreeType'
    output=ROOT/'demo'
    session=json.loads((output/'session.json').read_text(encoding='utf-8'))
    audio=bytearray()
    scenes=[]
    def add_scene(seconds,phase,step=None,sound=None):
        frames=max(1,round(seconds*FPS))
        count=round(frames/FPS*16000)
        source=sound or b''
        source=source[:count*2].ljust(count*2,b'\x00')
        audio.extend(source)
        scenes.append((frames,phase,step))
    add_scene(3,'intro')
    for step in session['steps']:
        source=(output/step['input_file']).resolve()
        reply=output/step['reply_file']
        assert hashlib.sha256(source.read_bytes()).hexdigest()==step['input_sha256']
        assert hashlib.sha256(reply.read_bytes()).hexdigest()==step['reply_sha256']
        user_pcm=pcm16(source.read_bytes())
        normalized=subprocess.run([a.ffmpeg,'-v','error','-i',str(reply),'-f','s16le','-ar','16000','-ac','1','pipe:1'],capture_output=True,check=True).stdout
        add_scene(len(user_pcm)/32000,'input',step,user_pcm)
        elapsed=step['actual_result']['timing']['total_wall_ms']/1000
        add_scene(max(.2,elapsed-len(user_pcm)/32000),'processing',step)
        add_scene(len(normalized)/32000+.45,'reply',step,normalized)
    add_scene(3,'end')
    mix=a.work/'demo-audio.wav'
    with wave.open(str(mix),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(audio))
    def wrapped(draw,text,x,y,font,width,color):
        line=''
        for word in text.split():
            proposal=(line+' '+word).strip()
            if draw.textlength(proposal,font=font)>width and line:
                write(draw,(x,y),line,font,color)
                y+=43
                line=word
            else:line=proposal
        write(draw,(x,y),line,font,color)
        return y+43
    def write(draw,position,text,font,color):
        if text_shaper and any('\u0900'<=c<='\u097f' for c in text):
            text_shaper(draw._image,position,text,font,color)
        else:
            draw.text(position,text,font=font,fill=color)
    def frame_for(phase,step):
        im=Image.new('RGB',(WIDTH,HEIGHT),'#101820')
        d=ImageDraw.Draw(im)
        d.text((44,28),'E2  Offline Hindi assistant',font=heading,fill='#FFFFFF')
        d.text((46,88),'LOCAL VOSK ASR  >  ALLOWLIST INTENT  >  LOCAL ESPEAK NG',font=small,fill='#98B4CB')
        d.rounded_rectangle((44,137,1236,191),radius=12,fill='#233749')
        d.text((64,149),'PC simulation | Synthetic WAV inputs | Actual captured outputs',font=small,fill='#FFFFFF')
        if step:
            result=step['actual_result']
            captions={'input':'LISTENING TO TEST AUDIO','processing':'DECODING / ENDPOINT / SYNTHESIS','reply':'LOCAL RESPONSE'}
            color={'input':'#8BC9F7','processing':'#F0CE83','reply':'#8FE2B0'}[phase]
            d.text((49,218),captions[phase],font=small,fill=color)
            wrapped(d,step['input_text'],48,263,heading,1140,'#FFFFFF')
            if phase=='reply':
                write(d,(49,331),'Recognized: '+(result['transcript'] or '(rejected)'),regular,'#A7C9DF')
                wrapped(d,result['reply'],48,383,regular,1140,'#8FE2B0')
                intent=result['intent'] or 'REJECTED - NO ACTION'
                delay=result['timing']['response_after_speech_end_ms']
                d.text((49,500),f'Intent: {intent}   |   Reply ready: {delay:.0f} ms after voice end',font=small,fill='#E8EDF2')
                state=result['state']
                labels=[('LAMP (SIMULATED)',state['light']),('FAN (SIMULATED)',state['fan'])]
                for index,(label,on) in enumerate(labels):
                    x=48+index*410
                    d.rounded_rectangle((x,552,x+385,616),radius=10,fill='#2B614A' if on else '#28333D')
                    d.text((x+18,568),label+('  ON' if on else '  OFF'),font=small,fill='#FFFFFF')
            else:
                d.text((49,402),'Input speech is synthesized test audio, not a human recording.',font=small,fill='#98B4CB')
                d.text((49,451),'The model processes PCM locally; no cloud service is called.',font=small,fill='#98B4CB')
        elif phase=='intro':
            wrapped(d,'स्थानीय हिन्दी सहायक',48,247,heading,1130,'#8FE2B0')
            lines=['14 Hindi commands; model loaded locally once',
                   'Real paced speech recognition and local spoken replies',
                   'Lights and fan are explicitly simulated appliance state',
                   f'Model cold load in this recorded run: {session["model_load_ms"]:.0f} ms']
            for i,text in enumerate(lines):d.text((49,338+i*51),text,font=regular,fill='#E1EAF2')
        else:
            d.text((49,253),'Session complete',font=heading,fill='#8FE2B0')
            for i,text in enumerate(['Actual ASR transcripts, reply audio and state are in session.json.',
                                     'This is telemetry replay of a real run, not a desktop recording.',
                                     'PC timings do not claim Raspberry Pi performance.',
                                     'Unknown speech is rejected without changing simulated devices.']):
                wrapped(d,text,49,342+i*55,regular,1140,'#E1EAF2')
        d.text((46,663),'Offline operation after explicit installation | No microphone audio saved by default',font=small,fill='#7F9BAF')
        return im
    movie=output/'hindi-assistant.mp4'
    proc=subprocess.Popen([a.ffmpeg,'-v','error','-y','-f','rawvideo','-pixel_format','rgb24',
                           '-video_size',f'{WIDTH}x{HEIGHT}','-framerate',str(FPS),'-i','pipe:0','-i',str(mix),
                           '-c:v','libx264','-preset','ultrafast','-crf','23','-pix_fmt','yuv420p',
                           '-c:a','aac','-b:a','96k','-movflags','+faststart','-shortest',str(movie)],
                          stdin=subprocess.PIPE,stderr=subprocess.PIPE)
    gifs=[]
    for frames,phase,step in scenes:
        im=frame_for(phase,step)
        raw=im.tobytes()
        for index in range(frames):
            proc.stdin.write(raw)
        gifs.append((im.resize((960,540)),min(2500,round(frames/FPS*1000))))
        if step and phase=='reply':
            im.save(a.work/f'{step["name"]}-reply.png')
    proc.stdin.close()
    errors=proc.stderr.read().decode('utf-8','replace')
    if proc.wait()!=0:raise RuntimeError(errors)
    gifs[0][0].save(output/'preview.gif',save_all=True,append_images=[g[0] for g in gifs[1:]],
                    duration=[g[1] for g in gifs],loop=0,optimize=True)
    (output/'media.json').write_text(json.dumps({'video':movie.name,'width':WIDTH,'height':HEIGHT,
        'fps':FPS,'duration_s':sum(s[0] for s in scenes)/FPS,'audio_hz':16000,
        'video_sha256':hashlib.sha256(movie.read_bytes()).hexdigest(),
        'provenance':session['provenance'],'indic_shaping_backend':shaped_with},indent=2)+'\n',encoding='utf-8')
    print(f'Created {movie.name}: {movie.stat().st_size} bytes; duration {sum(s[0] for s in scenes)/FPS:.1f}s')

if __name__=='__main__':
    main()
