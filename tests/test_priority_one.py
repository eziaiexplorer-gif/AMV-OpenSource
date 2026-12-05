import json
import math
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from auto_corrector import normalize_input_to_timeline, build_word_tokens
from semantic_visual_architect import extract_metrics_and_numbers
from timeline_tools import (align_video_scenes, apply_scene_audio, apply_video_captions, retime_estimated,
                            timeline_errors, remap_caption_words, validate_caption_words)
from talking_head_auto_editor import speech_intervals, run_ffmpeg_silence_removal_and_loudnorm
from media_tools import probe_media, run_media
from production_pipeline import produce_project
from project_output import project_output
from elevenlabs_tts import generate_narration


def tone(path, seconds, frequency=440, pulse=None):
    samples = []
    for i in range(round(seconds * 44100)):
        t = i / 44100
        amplitude = 0.4 if pulse is None or t % pulse[0] < pulse[1] else 0
        samples.append(round(32767 * amplitude * math.sin(2 * math.pi * frequency * t)))
    with wave.open(str(path), 'wb') as audio:
        audio.setparams((1, 2, 44100, len(samples), 'NONE', 'not compressed'))
        audio.writeframes(struct.pack(f'<{len(samples)}h', *samples))


class TimelineTests(unittest.TestCase):
    def test_metric_values_units_and_equal_values_are_preserved(self):
        values = extract_metrics_and_numbers('Produk A 90% dan Produk B 30%. Harga Rp1.500.000 dan Rp750.000.')
        self.assertEqual([v['value'] for v in values], [90, 30, 1500000, 750000])
        self.assertEqual([v['suffix'] for v in values[:2]], ['%', '%'])
        equal = extract_metrics_and_numbers('A 30% dan B 30%.')
        self.assertEqual(len(equal), 2)
        self.assertEqual(extract_metrics_and_numbers('Tidak ada angka.'), [])

    def test_long_script_has_no_words_after_its_scene(self):
        timeline = normalize_input_to_timeline('RONDE 1: ' + 'kata ' * 1000)
        self.assertGreater(timeline['durationSeconds'], 10)
        self.assertEqual(timeline_errors(timeline), [])
        self.assertLessEqual(timeline['scenes'][0]['wordTokens'][-1]['endFrame'], timeline['totalFrames'])

    def test_eight_rounds_and_explicit_script_cannot_be_silently_discarded(self):
        self.assertEqual(len(normalize_input_to_timeline('Topik', target_rounds=8)['scenes']), 8)
        with self.assertRaisesRegex(ValueError, 'does not match'):
            normalize_input_to_timeline('RONDE 1: Satu.\nRONDE 2: Dua.', target_rounds=1)

    def test_too_many_words_for_measured_audio_is_an_error(self):
        with self.assertRaisesRegex(ValueError, 'Too many caption'):
            build_word_tokens('kata ' * 20, 0, 10)

    def test_changed_chunk_boundary_is_detected(self):
        timeline = normalize_input_to_timeline('RONDE 1: Satu kalimat.')
        timeline['scenes'][0]['captionChunks'][0]['startFrame'] += 1
        self.assertIn('scene 1: stale caption chunk boundaries', timeline_errors(timeline))

    def test_audio_retiming_rebases_every_word_and_rebuilds_chunks(self):
        timeline = normalize_input_to_timeline('RONDE 1: Satu.\nRONDE 2: Dua.')
        apply_scene_audio(timeline, [
            {'audioFile': 'a.wav', 'duration': .4, 'words': [{'word': 'Satu.', 'start': .05, 'end': .3}]},
            {'audioFile': 'b.wav', 'duration': .6, 'words': [{'word': 'Dua.', 'start': .1, 'end': .5}]},
        ])
        self.assertEqual(timeline['totalFrames'], 60)
        self.assertEqual(timeline['scenes'][1]['startFrame'], 24)
        self.assertEqual(timeline['scenes'][1]['wordTokens'][0]['startFrame'], 30)
        self.assertEqual(timeline_errors(timeline), [])
        timeline['scenes'][1]['captionChunks'][0]['words'][0]['endFrame'] = 999
        self.assertTrue(timeline_errors(timeline))

    def test_cut_mapping_keeps_caption_timestamps_in_edited_time(self):
        words = [{'word': 'Satu', 'start': .1, 'end': .2}, {'word': 'Dua', 'start': 2.1, 'end': 2.3}]
        mapping = [{'sourceStart': 0, 'sourceEnd': .5, 'outputStart': 0, 'outputEnd': .5},
                   {'sourceStart': 2, 'sourceEnd': 2.5, 'outputStart': .5, 'outputEnd': 1}]
        remapped = remap_caption_words(words, mapping)
        self.assertAlmostEqual(remapped[1]['start'], .6)
        timeline = normalize_input_to_timeline('RONDE 1: Satu Dua.')
        retime_estimated(timeline, [1])
        apply_video_captions(timeline, remapped)
        self.assertEqual(timeline_errors(timeline), [])
        self.assertEqual(timeline['scenes'][0]['captionTiming'], 'supplied')

    def test_caption_page_break_survives_a_cut_and_keeps_timing_provenance(self):
        words = validate_caption_words([
            {'word': 'Sebentar', 'start': .1, 'end': .3, 'captionPage': 1},
            {'word': 'Mulai', 'start': 1.2, 'end': 1.4, 'captionPage': 2,
             'timestampOrigin': 'estimated', 'timingEvidence': 'Local alignment estimate'},
            {'word': 'lagi.', 'start': 1.4, 'end': 1.6, 'captionPage': 2},
        ])
        mapping = [{'sourceStart': 0, 'sourceEnd': .5, 'outputStart': 0, 'outputEnd': .5},
                   {'sourceStart': 1, 'sourceEnd': 1.7, 'outputStart': .5, 'outputEnd': 1.2}]
        timeline = normalize_input_to_timeline('RONDE 1: Sebentar Mulai lagi.')
        retime_estimated(timeline, [1.2])
        apply_video_captions(timeline, remap_caption_words(words, mapping))
        chunks = timeline['scenes'][0]['captionChunks']
        self.assertEqual([chunk['text'] for chunk in chunks], ['Sebentar', 'Mulai lagi.'])
        self.assertEqual(chunks[1]['words'][0]['timestampOrigin'], 'estimated')
        self.assertEqual(timeline_errors(timeline), [])
        with self.assertRaisesRegex(ValueError, 'Caption page'):
            validate_caption_words([dict(words[0], captionPage=True)])

    def test_silence_complement_handles_leading_trailing_and_many_cuts(self):
        log = 'silence_start: 0\nsilence_end: 1\nsilence_start: 2\nsilence_end: 3'
        segments, count = speech_intervals(3, log, breath_pad=0)
        self.assertEqual(segments, [(1, 2)])
        self.assertEqual(count, 2)
        log = '\n'.join(f'silence_start: {i + .2}\nsilence_end: {i + .8}' for i in range(30))
        segments, _ = speech_intervals(30, log, breath_pad=0)
        self.assertEqual(len(segments), 31)
        self.assertEqual(segments[-1], (29.8, 30))

    def test_video_titles_follow_matching_caption_boundaries(self):
        timeline = normalize_input_to_timeline('RONDE 1: Satu.\nRONDE 2: Dua.')
        retime_estimated(timeline, [.5, .5])
        words = [{'word': 'Satu.', 'start': .04, 'end': .20}, {'word': 'dua', 'start': .72, 'end': .93}]
        self.assertTrue(align_video_scenes(timeline, words))
        apply_video_captions(timeline, words)
        self.assertEqual([s['startFrame'] for s in timeline['scenes']], [0, 43])
        self.assertEqual(timeline_errors(timeline), [])
        self.assertFalse(align_video_scenes(timeline, [*words[:1], dict(words[1], word='Lain')]))
        self.assertEqual(timeline['scenes'][1]['startFrame'], 43)

    def test_one_word_across_a_removed_pause_appears_once(self):
        mapping = [
            {'sourceStart': 0, 'sourceEnd': .4, 'outputStart': 0, 'outputEnd': .4},
            {'sourceStart': .6, 'sourceEnd': 1, 'outputStart': .4, 'outputEnd': .8},
        ]
        words = remap_caption_words([{'word': 'Tapi', 'start': .3, 'end': .7}], mapping)
        self.assertEqual([word['word'] for word in words], ['Tapi'])
        self.assertAlmostEqual(words[0]['start'], .3)
        self.assertAlmostEqual(words[0]['end'], .5)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class MediaProductionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='amv-priority-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_supplied_audio_all_scenes_are_audible_at_correct_offsets(self):
        tone(self.root / 'first.wav', .5, 440)
        tone(self.root / 'second.wav', .7, 880)
        manifest = self.root / 'audio.json'
        manifest.write_text(json.dumps({'scenes': [
            {'file': 'first.wav', 'words': [{'word': 'Satu.', 'start': 0, 'end': .4}]},
            {'file': 'second.wav', 'words': [{'word': 'Dua.', 'start': .1, 'end': .6}]},
        ]}))
        result = produce_project('RONDE 1: Satu.\nRONDE 2: Dua.', self.root / 'project', offline=True,
                                 audio_manifest=manifest)
        self.assertEqual(result['auditStatus'], 'PASSED')
        timeline = json.loads(Path(result['timelinePath']).read_text())
        self.assertEqual(timeline['totalFrames'], 72)
        master = Path(result['masterAudioPath'])
        import subprocess
        decoded = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(master), '-f', 's16le', '-ac', '1', '-ar', '44100', '-'])
        samples = struct.unpack(f'<{len(decoded)//2}h', decoded)
        def power(start, end, frequency):
            a, b = round(start * 44100), round(end * 44100)
            window = samples[a:b]
            return abs(sum(value * complex(math.cos(2*math.pi*frequency*i/44100), math.sin(2*math.pi*frequency*i/44100)) for i, value in enumerate(window)))
        self.assertGreater(power(.15, .4, 440), power(.15, .4, 880) * 3)
        self.assertGreater(power(.7, 1.1, 880), power(.7, 1.1, 440) * 3)
        mix = json.loads((master.parent / 'mix_manifest.json').read_text())
        self.assertEqual(len(mix['narrationTracks']), 2)
        self.assertEqual(mix['narrationTracks'][1]['offsetSeconds'], .5)

    def test_voice_provider_failure_is_not_reported_as_success(self):
        timeline = normalize_input_to_timeline('RONDE 1: Satu.\nRONDE 2: Dua.')
        with patch.dict('os.environ', {'ELEVENLABS_API_KEY': 'test-key'}), patch('elevenlabs_tts.synthesize_elevenlabs_with_timestamps', side_effect=RuntimeError('provider unavailable')):
            with self.assertRaisesRegex(RuntimeError, 'Narration failed'):
                generate_narration(timeline, self.root, 'elevenlabs')

    def test_voice_provider_every_scene_is_measured_and_aligned(self):
        timeline = normalize_input_to_timeline('RONDE 1: Satu.\nRONDE 2: Dua.')
        def provider(text, destination, *args, **kwargs):
            destination.parent.mkdir(parents=True, exist_ok=True)
            tone(destination, .5)
            return {'characters': list(text), 'character_start_times_seconds': [i*.04 for i in range(len(text))],
                    'character_end_times_seconds': [(i+1)*.04 for i in range(len(text))]}
        with patch.dict('os.environ', {'ELEVENLABS_API_KEY': 'test-key'}), patch('elevenlabs_tts.synthesize_elevenlabs_with_timestamps', side_effect=provider):
            clips = generate_narration(timeline, self.root, 'elevenlabs')
        self.assertEqual(len(clips), 2)
        apply_scene_audio(timeline, clips)
        self.assertEqual(timeline_errors(timeline), [])
        self.assertEqual(timeline['scenes'][1]['captionTiming'], 'elevenlabs')

    def test_edge_word_boundary_events_are_written_and_retimed(self):
        import types
        reference = self.root / 'edge.wav'
        tone(reference, .5)
        payload = reference.read_bytes()
        class Communicate:
            def __init__(self, text, voice, rate, boundary='WordBoundary'):
                self.text = text
            async def stream(self):
                yield {'type': 'audio', 'data': payload}
                yield {'type': 'WordBoundary', 'text': self.text, 'offset': 1_000_000, 'duration': 2_000_000}
        timeline = normalize_input_to_timeline('RONDE 1: Satu.')
        with patch.dict(sys.modules, {'edge_tts': types.SimpleNamespace(Communicate=Communicate)}):
            clips = generate_narration(timeline, self.root, 'edge')
        apply_scene_audio(timeline, clips)
        self.assertEqual(timeline['scenes'][0]['wordTokens'][0]['startFrame'], 6)
        self.assertEqual(timeline['scenes'][0]['captionTiming'], 'edge')

    def test_mcp_exposes_failure_and_production_options(self):
        import subprocess
        request = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {
            'name': 'step1_fast_produce_scene', 'arguments': {'prompt_or_script': 'Uji', 'style_preset': 'INVALID'}}}
        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'scripts/mcp_server.py')],
                                input=json.dumps(request)+'\n', text=True, capture_output=True, check=True)
        self.assertTrue(json.loads(result.stdout)['result']['isError'])
        from mcp_server import TOOLS
        properties = next(t for t in TOOLS if t['name'] == 'step1_fast_produce_scene')['inputSchema']['properties']
        self.assertTrue({'input_video', 'captions', 'audio_manifest', 'voiceover', 'offline', 'rounds'}.issubset(properties))
        references = next(t for t in TOOLS if t['name'] == 'step3_get_visual_factory_blueprint')
        names = references['inputSchema']['properties']['blueprint_name']['enum']
        self.assertTrue({'INDEX', 'talking-head-edits', 'creative-design-constitution'}.issubset(names))

    def test_editor_retains_more_than_24_actual_speech_segments(self):
        audio, video, edited = self.root / 'pulse.wav', self.root / 'input.mp4', self.root / 'edited.mp4'
        tone(audio, 27*.6, 440, pulse=(.6, .18))
        run_media(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=green:s=160x90:r=20:d=16.2',
                   '-i', str(audio), '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast', '-c:a', 'aac', '-shortest', str(video)])
        report = run_ffmpeg_silence_removal_and_loudnorm(video, edited)
        self.assertGreater(len(report['speechSegmentsKept']), 24)
        self.assertGreater(report['timeMap'][-1]['sourceEnd'], 15.6)
        self.assertAlmostEqual(probe_media(edited)['duration'], report['timeMap'][-1]['outputEnd'], delta=.13)

    def test_invalid_input_fails_without_fake_metadata(self):
        path = self.root / 'invalid.mp4'
        path.write_bytes(b'not a video')
        with self.assertRaises(RuntimeError):
            probe_media(path)

    def test_all_silent_input_is_reported_as_failure(self):
        audio, video = self.root / 'silent.wav', self.root / 'silent.mp4'
        tone(audio, .8, 0)
        run_media(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=green:s=160x90:r=20:d=0.8',
                   '-i', str(audio), '-c:v', 'libx264', '-threads', '2', '-preset', 'ultrafast', '-c:a', 'aac', str(video)])
        with self.assertRaisesRegex(ValueError, 'only silence'):
            run_ffmpeg_silence_removal_and_loudnorm(video, self.root / 'must-not-exist.mp4')

    def test_audio_manifest_requires_every_scene_and_valid_timestamps(self):
        manifest = self.root / 'audio.json'
        manifest.write_text(json.dumps({'scenes': []}))
        with self.assertRaisesRegex(ValueError, 'one entry per scene'):
            produce_project('RONDE 1: Satu.\nRONDE 2: Dua.', self.root / 'project', offline=True, audio_manifest=manifest)
        self.assertFalse((self.root / 'project').exists(), 'Failed builds must not publish a partial project')

    def test_silent_narration_is_not_hidden_by_audible_background_sfx(self):
        tone(self.root / 'silent.wav', .6, 0)
        manifest = self.root / 'silent.json'
        manifest.write_text(json.dumps({'scenes': [{'file': 'silent.wav'}]}))
        with self.assertRaisesRegex(ValueError, 'Audio is silent'):
            produce_project('RONDE 1: Satu.', self.root / 'silent-project', offline=True, audio_manifest=manifest)

    def test_html_sensitive_script_text_keeps_fidelity_and_is_escaped(self):
        result = produce_project('RONDE 1: A & B < 30%. Nilai harus aman </script>.', self.root / 'escaped', offline=True)
        html = Path(result['htmlScenePath']).read_text()
        self.assertIn('\\u003c/script\\u003e', html)
        self.assertEqual(result['auditStatus'], 'PASSED')

    def test_hlg_input_is_tone_mapped_to_bt709(self):
        filters = run_media(['ffmpeg', '-hide_banner', '-filters']).stdout
        if 'zscale' not in filters or 'tonemap ' not in filters:
            self.skipTest('This FFmpeg build does not support HDR conversion.')
        audio, video, edited = self.root / 'pulse.wav', self.root / 'hdr.mp4', self.root / 'sdr.mp4'
        tone(audio, .8, 440)
        run_media(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=tan:s=90x160:r=20:d=0.8',
                   '-i', str(audio), '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p',
                   '-bsf:v', 'h264_metadata=colour_primaries=9:transfer_characteristics=18:matrix_coefficients=9',
                   '-c:a', 'aac', '-shortest', str(video)])
        result = run_ffmpeg_silence_removal_and_loudnorm(video, edited)
        stream = probe_media(edited)['video']
        self.assertEqual(result['toneMapping'], 'zscale')
        self.assertEqual(result['toneMapReferenceNits'], 400)
        self.assertEqual((stream['color_transfer'], stream['color_space'], stream['color_primaries']),
                         ('bt709', 'bt709', 'bt709'))

    def test_build_preserves_a_nonempty_project_directory(self):
        target = self.root / 'existing'
        target.mkdir()
        original = target / 'index.html'
        original.write_text('existing scene', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'new or empty output directory'):
            produce_project('RONDE 1: Satu.', target, offline=True)
        self.assertEqual(original.read_text(encoding='utf-8'), 'existing scene')
        self.assertEqual(list(target.iterdir()), [original])

    def test_two_builds_cannot_claim_the_same_directory(self):
        target = self.root / 'result'
        with project_output(target) as (staged, _):
            (staged / 'completed.txt').write_text('ready', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'claimed'):
                with project_output(target):
                    self.fail('A second build acquired the same path')
            self.assertFalse(target.exists())
        self.assertEqual((target / 'completed.txt').read_text(encoding='utf-8'), 'ready')

    def test_publish_retries_a_transient_windows_sharing_violation(self):
        target = self.root / 'result'
        rename = Path.rename
        attempts = []

        def rename_after_transient_lock(path, destination):
            attempts.append(destination)
            if len(attempts) == 1:
                error = PermissionError('File in use')
                error.winerror = 32
                raise error
            return rename(path, destination)

        with patch.object(Path, 'rename', rename_after_transient_lock):
            with project_output(target) as (staged, _):
                (staged / 'completed.txt').write_text('ready', encoding='utf-8')
        self.assertEqual(attempts, [target, target])
        self.assertEqual((target / 'completed.txt').read_text(encoding='utf-8'), 'ready')


if __name__ == '__main__':
    unittest.main()
