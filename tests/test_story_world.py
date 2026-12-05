import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from story_world import load_story_world
from author_motion import build_authored_project


class StoryWorldTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "artwork"
        self.folder.mkdir()
        self.shot = dict(location="room", actors=["person"], camera=[1, 1.2], focus=[.6, .4])
        self.world = dict(version=1, locations={"room": {"desk": "wood"}},
                          characters={"person": {"coat": "amber"}}, shots=[self.shot])

    def save(self, world):
        (self.folder / "world.json").write_text(json.dumps(world), "utf8")

    def test_legacy_and_world_after_retiming(self):
        self.assertIsNone(load_story_world(self.folder, [{}]))
        self.save(self.world)
        self.assertEqual(load_story_world(self.folder, [{}]), self.world)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            load_story_world(self.folder, [{}, {}])

    def test_bad_shots(self):
        for change in [dict(location="missing"), dict(actors=["other"]), dict(actors=["person", "person"]),
                       dict(camera=[0, 2]), dict(focus=[.2, 1.2]), dict(camera=[True, 1]),
                       dict(transition="unknown"), dict(camera=[1, float("nan")])]:
            with self.subTest(change):
                world = copy.deepcopy(self.world)
                world["shots"][0].update(change)
                self.save(world)
                with self.assertRaises(ValueError):
                    load_story_world(self.folder, [{}])

    def test_world_requires_score_and_accepts_explicit_silence(self):
        self.save(self.world)
        (self.folder / "artwork.js").write_text("window.StudioArtwork = {paint() {}};")
        output = self.folder.parent / "build"
        def build():
            return build_authored_project("RONDE 1: Seorang pekerja pulang.", self.folder,
                                          output, round_seconds=.5)
        with self.assertRaisesRegex(ValueError, "sound-plan.json"):
            build()
        self.assertFalse(output.exists())
        (self.folder / "sound-plan.json").write_text(json.dumps(dict(version=1, mode="silent", bedDb=None, events=[])))
        build()
        tl = json.loads((output / "src/timeline.json").read_text("utf8"))
        self.assertEqual(tl["authoredMotion"]["world"], self.world)
        self.assertEqual(tl["soundPlan"]["mode"], "silent")
        rebuilt = self.folder.parent / "rebuilt"
        build_authored_project("RONDE 1: Seorang pekerja pulang.", output / "artwork", rebuilt, round_seconds=.5)
        self.assertEqual((output / "src/timeline.json").read_bytes(), (rebuilt / "src/timeline.json").read_bytes())
