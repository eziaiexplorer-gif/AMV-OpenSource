"""Production contracts for reusable talking-head treatments."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from media_tools import run_media
from mcp_server import handle_call_tool


class TalkingHeadStyleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.source = cls.root / 'portrait.mp4'
        run_media(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=gray:s=180x320:r=24:d=3',
                   '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-c:v', 'libx264',
                   '-threads', '1', '-c:a', 'aac', str(cls.source)])

    def cli(self, name, *args):
        project = self.root / name
        subprocess.run([sys.executable, str(ROOT / 'scripts/fast_produce.py'), '--input-video', str(self.source),
                        '--out-dir', str(project), '--offline', '--tracking', 'none', *args],
                       capture_output=True, text=True, check=True)
        return json.loads((project / 'src/timeline.json').read_text())

    def test_depth_style_falls_back_to_safe_speaker_without_mask(self):
        timeline = self.cli('depth', '--style', 'TH-02', '--prompt', 'Kenapa cahaya bisa berubah?')
        self.assertEqual(timeline['styleDecision']['talkingHeadStyle']['selectedStyle'], 'TH-02')
        self.assertEqual(timeline['safeZones']['width'], 1080)
        self.assertEqual(timeline['safeZones']['height'], 1920)
        plan = timeline['talkingHead']['shotPlan']
        shot = plan['treatments'][0]
        self.assertEqual((shot['requestedMode'], shot['effectiveMode']), ('smart-roto-hook', 'speaker'))
        self.assertTrue(shot['unmetPrerequisites'])
        self.assertEqual(shot['captionReveal'], 'phrase')

    def test_mcp_uses_same_style_compiler_with_contextual_cue(self):
        cues = self.root / 'cues.json'
        cues.write_text(json.dumps(dict(
            version=2,
            broll=[dict(start=1, end=2, file=self.source.name, layout='cutaway', topic='sensor',
                        sourceQuote='Dari sensor ke layar', reason='Illustrate the transfer.', rights='Fixture use')],
            treatments=[dict(id='demo', start=1, end=2, mode='paper-kinetic-whip',
                             sourceQuote='Dari sensor ke layar', reason='Explain the example.')],
        )))
        result = handle_call_tool('step1_fast_produce_scene', dict(prompt_or_script='Dari sensor ke layar.',
            input_video=str(self.source), offline=True, tracking='none', talking_head_style='TH-05',
            talking_head_cues=str(cues), out_dir=str(self.root / 'explainer')))
        timeline = json.loads(Path(result['timelinePath']).read_text())
        head = timeline['talkingHead']['shotPlan']
        self.assertEqual(head['productionStyle'], 'TH-05')
        self.assertEqual(head['broll'][0]['layout'], 'cutaway')
        self.assertEqual(head['broll'][0]['sourceQuote'], 'Dari sensor ke layar')
        self.assertEqual([(item['startFrame'], item['endFrame'], item['effectiveMode']) for item in head['treatments']],
                         [(0, 60, 'speaker'), (60, 120, 'paper-kinetic-whip'), (120, 180, 'speaker')])
        self.assertTrue((self.root / 'explainer' / head['broll'][0]['file']).is_file())
        self.assertEqual(timeline['audioMode'], 'original')

    def test_unmeasured_word_timing_preserves_phrase_level_captions(self):
        words = self.root / 'words.json'
        words.write_text(json.dumps([dict(word='First.', start=.25, end=.85, timestampOrigin='estimated'),
                                     dict(word='Second.', start=1, end=1.8, timestampOrigin='asr'),
                                     dict(word='Third.', start=1.95, end=2.65, timestampOrigin='supplied')]))
        timeline = self.cli('words', '--talking-head-style', 'TH-05', '--captions', str(words),
                            '--prompt', 'First. Second. Third.')
        shots = timeline['talkingHead']['shotPlan']['treatments']
        self.assertEqual([shot['captionReveal'] for shot in shots], ['phrase', 'phrase', 'word'])
        self.assertEqual(timeline['scenes'][0]['wordTokens'][0]['timestampOrigin'], 'estimated')

    def test_auto_clean_style_illustrates_only_a_spoken_relation(self):
        timeline = self.cli('auto', '--talking-head-style', 'auto', '--prompt', 'Dari sensor ke layar.')
        head = timeline['talkingHead']['shotPlan']
        self.assertEqual(head['productionStyle'], 'TH-03')
        self.assertEqual(head['treatments'][0]['effectiveMode'], 'notebook-pip')
        self.assertEqual(head['assets']['spoken-relation']['steps'], ['sensor', 'layar'])
