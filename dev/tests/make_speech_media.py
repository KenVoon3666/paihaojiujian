"""Makes the test videos (all sounds are kept above 160 Hz, so the test can measure the music alone below 100 Hz) for the speech-aware music ducking test (dev/tests/audio_mix.py).

  talk.mp4   12 s: 0-3 s quiet room, 3-~7 s a person talking (macOS `say`), then 8-12 s loud street-like noise
  street.mp4 12 s: wind/traffic noise + a few car horn tones the whole time, nobody talks
  mute.mp4   12 s: no sound track at all
  voice.m4a  a short spoken narration, used as a recorded voice-over

Needs macOS `say` and ffmpeg. Output: dev/tests/media/speech/ (+ times.json with where the talking is).
"""
import json, pathlib, subprocess

D = pathlib.Path(__file__).resolve().parent / 'media' / 'speech'
D.mkdir(parents=True, exist_ok=True)

def run(*a): subprocess.run(a, check=True, capture_output=True)

def dur(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(f)], capture_output=True, text=True).stdout)

run('say', '-o', str(D / 'talk.aiff'), 'Hello everyone, welcome to our little shop. Today I want to show you how we make this by hand.')
run('say', '-o', str(D / 'voice.aiff'), 'This was the best day of our trip, and we will never forget it.')
run('ffmpeg', '-y', '-v', 'error', '-i', str(D / 'voice.aiff'), '-af', 'highpass=f=160,highpass=f=160', '-c:a', 'aac', '-b:a', '128k', str(D / 'voice.m4a'))
t_talk = min(dur(D / 'talk.aiff'), 4.6)

# talk.mp4: room tone, talking from 3 s, street noise from 8 s
run('ffmpeg', '-y', '-v', 'error',
    '-f', 'lavfi', '-i', 'color=c=0x336699:s=720x1280:r=30:d=12',
    '-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=0.004:d=12:r=48000',
    '-i', str(D / 'talk.aiff'),
    '-f', 'lavfi', '-i', 'anoisesrc=color=brown:amplitude=0.5:d=4:r=48000',
    '-filter_complex',
    f'[2:a]atrim=0:{t_talk:.2f},aresample=48000,highpass=f=160,highpass=f=160,volume=1.6,adelay=3000|3000[t];'
    '[3:a]lowpass=f=1200,highpass=f=160,highpass=f=160,volume=0.5,adelay=8000|8000[n];'
    '[1:a][t][n]amix=inputs=3:normalize=0:duration=first[a]',
    '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-shortest', str(D / 'talk.mp4'))

# street.mp4: noise + horn-like tones, no talking
run('ffmpeg', '-y', '-v', 'error',
    '-f', 'lavfi', '-i', 'color=c=0x996633:s=720x1280:r=30:d=12',
    '-f', 'lavfi', '-i', 'anoisesrc=color=brown:amplitude=0.6:d=12:r=48000',
    '-f', 'lavfi', '-i', 'sine=f=440:d=0.6:r=48000',
    '-f', 'lavfi', '-i', 'sine=f=554:d=0.4:r=48000',
    '-filter_complex',
    '[1:a]lowpass=f=1200,highpass=f=160,highpass=f=160,volume=0.5[n];[2:a]volume=0.15,adelay=4000|4000[h1];[3:a]volume=0.15,adelay=9000|9000[h2];'
    '[n][h1][h2]amix=inputs=3:normalize=0:duration=first[a]',
    '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-shortest', str(D / 'street.mp4'))

# mute.mp4: no sound track
run('ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x669933:s=720x1280:r=30:d=12', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(D / 'mute.mp4'))

(D / 'times.json').write_text(json.dumps({'talk': [3.0, 3.0 + t_talk], 'noise': [8.0, 12.0], 'voice': dur(D / 'voice.m4a')}))
for f in ['talk.aiff', 'voice.aiff']: (D / f).unlink()
print('made', sorted(p.name for p in D.iterdir()), 'talking', 3.0, '-', round(3 + t_talk, 2))
