"""Synthetic markers to validate edited-time mask/caption/gesture transport."""
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from media_tools import probe_media, run_media
from production_pipeline import produce_project


def make(directory):
    root = Path(directory)
    source, words, plan, broll = (root / name for name in ('in.mp4', 'words.json', 'plan.json', 'broll.mp4'))
    run_media(['ffmpeg', '-v', 'error', '-y',
               '-f', 'lavfi', '-i', 'color=red:s=240x240:r=60:d=1.5',
               '-f', 'lavfi', '-i', 'color=blue:s=240x240:r=60:d=1.5',
               '-f', 'lavfi', '-i', "aevalsrc=sin(2*PI*440*t)*0.3*(lt(t\\,0.7)+gte(t\\,2)):d=3",
               '-filter_complex_threads', '1',
               '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0,crop=160:200:40:20[v]',
               '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-threads', '1', '-c:a', 'aac', str(source)])
    run_media(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=green:s=160x200:r=60:d=1',
               '-an', '-c:v', 'libx264', '-threads', '1', str(broll)])
    words.write_text(json.dumps({'words': [{'word': 'Pertama.', 'start': .1, 'end': .65},
                                          {'word': 'Kedua.', 'start': 2.04, 'end': 2.8}]}))
    before, after = 'Pertama.', 'Kedua.'
    def context(quote):
        return {'sourceQuote': quote, 'reason': 'Controlled timeline marker.'}

    def video(quote, layout, start, end):
        return dict(context(quote), layout=layout, start=start, end=end,
                    topic='Synthetic marker', rights='Local synthetic data', file=broll.name)

    plan.write_text(json.dumps(dict(version=2,
        treatments=[
            dict(context(before), id='intro', mode='speaker', start=0, end=.15, caption_band='upper',
                 caption_motion=dict(enter_ms=120, exit_ms=80, lift_em=.25, accent='fill')),
            dict(context(before), id='depth', mode='smart-roto-hook', start=.15, end=1.64),
            dict(context(after), id='paper', mode='paper-kinetic-whip', transition='whip',
                 title=after, text_style_id='red-pencil', start=1.64, end=1.9)],
        broll=[video(before, 'background', .15, .5), video(after, 'cutaway', 1.16, 1.44)],
        camera=[dict(start=0, end=1.64, keyframes=[
            dict(at=0, scale=1, anchor=[.5,.25]), dict(at=.86, scale=1.15, anchor=[.5,.25]),
            dict(at=1.64, scale=1, anchor=[.5,.25])])],
        assets=[dict(id='marker', kind='native', template_id='process', params={'steps': ['Marker']},
                     rights='Local synthetic data', provenance='Test fixture')],
        cues=[dict(context(before), id='bound', asset_id='marker', start=.23, end=.73,
                   layer='front', placement='hand', motion='hold')],
        gesture_bindings=[dict(context(before), cue_id='bound', event_id='gesture-001')])))

    def tracking(edited, *_, foreground_mask, **__):
        fps = 60
        count = int(probe_media(edited)['video']['nb_frames'])
        colors = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(edited),
                                 '-vf', 'scale=4:4,format=rgb24', '-f', 'rawvideo', '-'],
                                check=True, capture_output=True).stdout
        cut = next(i for i in range(count) if colors[i*48 + 2] > colors[i*48])
        blocks = [bytes([255])*80 + bytes(80), bytes(80) + bytes([255])*80]
        pixels = b''.join(blocks[i >= cut]*200 for i in range(count))
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'gray',
                        '-s', '160x200', '-r', '60', '-i', '-', '-an', '-c:v', 'libvpx-vp9',
                        '-lossless', '1', '-threads', '1', '-pix_fmt', 'yuv420p', str(foreground_mask)],
                       input=pixels, check=True)
        frames = []
        for i in range(count):
            x = .24 if i < cut else .76
            hand = dict(id="Left", palm=[x,.72], indexTip=[x,.72], stableGesture="POINT_UP")
            frames.append(dict(time=i/fps, head=None, hands=[hand] if i/fps < .73 or i >= cut else []))
        return dict(backend='mediapipe', processedFrames=count, sourceFps=fps, frames=frames, warnings=[],
                    gestureEvents=[dict(id="gesture-001", type="POINT_UP", onset=.23, end=.73,
                        anchor="indexTip", hands=["Left"], source="synthetic-marker", status="stable")])

    with patch('continuous_tracking.track_video', side_effect=tracking):
        return produce_project(f'{before} {after}', root / 'project', input_video=source, captions=words,
                               tracking='mediapipe', rotoscope=True, offline=True, cut_style='natural', shot_plan=plan)


if __name__ == '__main__':
    print(json.dumps(make(sys.argv[1])))
