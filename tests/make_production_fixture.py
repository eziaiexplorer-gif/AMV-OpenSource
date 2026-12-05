"""Local synthetic media fixtures; never calls an external voice service."""
import argparse
import json
import math
from pathlib import Path
import struct
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from production_pipeline import produce_project
from media_tools import run_media


def wav(path, frequency, seconds=.6):
    samples = [round(13000 * math.sin(2*math.pi*frequency*i/44100)) for i in range(round(seconds*44100))]
    with wave.open(str(path), 'wb') as audio:
        audio.setparams((1, 2, 44100, len(samples), 'NONE', 'not compressed'))
        audio.writeframes(struct.pack(f'<{len(samples)}h', *samples))


def make(root, ratio='16:9', kind='narration'):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if kind == 'video':
        video = root / 'source.mp4'
        run_media(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:s=320x180:r=30:d=0.6',
                   '-f', 'lavfi', '-i', 'color=c=blue:s=320x180:r=30:d=0.6',
                   '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1.2',
                   '-filter_complex_threads', '1', '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0[v]',
                   '-map', '[v]', '-map', '2:a:0', '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast', '-c:a', 'aac', str(video)])
        words = root / 'words.json'
        words.write_text(json.dumps({'words': [
            {'word': 'Pertama.', 'start': .1, 'end': .4},
            {'word': 'Kedua.', 'start': .7, 'end': 1.1},
        ]}))
        return produce_project('Pertama. Kedua.', root / 'project', ratio=ratio, offline=True,
                               input_video=video, captions=words)
    wav(root / 'first.wav', 440)
    wav(root / 'second.wav', 880)
    texts = ['Hemat 90% vs 30%.', 'Harga Rp1.500.000.']
    entries = []
    for filename, text in zip(['first.wav', 'second.wav'], texts):
        tokens = text.split()
        entries.append({'file': filename, 'words': [
            {'word': word, 'start': i*.45/len(tokens), 'end': (i+1)*.45/len(tokens)}
            for i, word in enumerate(tokens)]})
    manifest = root / 'audio.json'
    manifest.write_text(json.dumps({'scenes': entries}))
    return produce_project('\n'.join(f'RONDE {i+1}: {text}' for i, text in enumerate(texts)),
                           root / 'project', ratio=ratio, offline=True, audio_manifest=manifest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--ratio', default='16:9')
    parser.add_argument('--kind', default='narration')
    args = parser.parse_args()
    print(json.dumps(make(args.root, args.ratio, args.kind)))
