import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from creative_design import design_record
from mcp_server import handle_call_tool


class CreativeDesignTests(unittest.TestCase):
    def test_record_preserves_authored_notes_and_declares_missing_fields(self):
        timeline = dict(scenes=[{'round': 1}], stylePreset='D5', aspectRatio='9:16', audioMode='sfx')
        authored = dict(brief={'audience': 'Commuters'}, scenes=[{'round': 1, 'focus': 'Shared station'}])
        record = design_record(timeline, 'preset', authored)
        self.assertEqual(record['brief'], authored['brief'])
        self.assertIn('artDirection', record['pendingBrief'])
        self.assertEqual(record['scenes'][0]['notes'], {'focus': 'Shared station'})
        self.assertIn('motionPurpose', record['scenes'][0]['pending'])
        with self.assertRaisesRegex(ValueError, 'existing round'):
            design_record(timeline, 'preset', {'scenes': [{'round': 2, 'focus': 'Ghost cue'}]})

    def test_mcp_existing_build_tool_accepts_a_design_only_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'project'
            plan = Path(tmp) / 'plan.json'
            plan.write_text(json.dumps({'version': 1, 'design': {'brief': {'objective': 'Show one pulse'}}}), encoding='utf-8')
            result = handle_call_tool('step1_fast_produce_scene', {
                'prompt_or_script': 'RONDE 1: Sebuah pulsa tiba pada cincin.', 'style_preset': 'D5',
                'scene_plan': str(plan), 'out_dir': str(project), 'offline': True, 'round_seconds': 1,
            })
            timeline = json.loads(Path(result['timelinePath']).read_text(encoding='utf-8'))
            self.assertEqual(timeline['design']['brief']['objective'], 'Show one pulse')
            self.assertEqual(timeline['design']['route'], 'preset')
            self.assertNotIn('scenePlan', timeline)
        ref = handle_call_tool('step3_get_visual_factory_blueprint', {'blueprint_name': 'creative-design-constitution'})
        self.assertIn('STOP-SLOP', ref['content'])
