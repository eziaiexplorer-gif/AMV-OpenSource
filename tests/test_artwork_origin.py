import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from author_motion import build_authored_project

class ArtworkOriginTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.art=self.home/"art"; self.art.mkdir()
        self.js=self.art/"artwork.js"; self.js.write_text("window.StudioArtwork = {};")
        self.row=dict(origin="authored", creator="test", method="editable JS", rights="review", upstream="original",
                      sha256=hashlib.sha256(self.js.read_bytes()).hexdigest())
    def declare(self,mode="NATIVE_AGENT_AUTHORED",**changes):
        spec=dict(version=1,mode=mode,files={"artwork.js":dict(self.row,**changes)})
        (self.art/"provenance.json").write_text(json.dumps(spec))
    def build(self):
        output=Path(tempfile.mkdtemp(dir=self.home))
        build_authored_project("RONDE 1: Coba.",self.art,output,round_seconds=.5)
        return json.loads((output/"src/timeline.json").read_text())["authoredMotion"]["provenance"]
    def test_native_verified_declaration(self):
        self.declare()
        self.assertEqual(self.build(),{"mode":"NATIVE_AGENT_AUTHORED","status":"declaration-checked"})
    def test_missing_declaration_remains_unverified(self):
        self.assertEqual(self.build()["status"],"unverified")
    def test_native_rejects_import_generated_and_unknown(self):
        for origin in ("imported","generated","unknown"):
            self.declare(origin=origin)
            with self.subTest(origin=origin), self.assertRaisesRegex(ValueError,"origin"):
                self.build()
    def test_rejects_stale_hash_and_incomplete_inventory(self):
        self.declare(sha256="0"*64)
        with self.assertRaisesRegex(ValueError,"hash"):self.build()
        self.declare()
        (self.art/"assets").mkdir()
        (self.art/"assets/part.svg").write_text("<svg/>")
        with self.assertRaisesRegex(ValueError,"inventory"):self.build()
    def test_import_is_explicit(self):
        self.declare("ASSET_ASSISTED",origin="imported")
        self.assertEqual(self.build()["mode"],"ASSET_ASSISTED")

    def test_known_assisted_digest_overrides_native_label(self):
        from unittest.mock import patch
        quarantine=self.home/"known.json"
        quarantine.write_text(json.dumps({self.row["sha256"]:"fixture/import.svg"}))
        self.declare("NATIVE_PROCEDURAL")
        with patch("artwork_provenance.QUARANTINE",quarantine),self.assertRaisesRegex(ValueError,"origin"):
            self.build()

    def test_invalid_creator_or_version_is_rejected(self):
        self.declare(creator=["unknown"])
        with self.assertRaisesRegex(ValueError,"Incomplete"):self.build()
        self.declare()
        file=self.art/"provenance.json"
        spec=json.loads(file.read_text())
        spec["version"]=True
        file.write_text(json.dumps(spec))
        with self.assertRaisesRegex(ValueError,"version"):self.build()

    def strict(self, **options):
        output = self.home / "strict"
        build_authored_project("RONDE 1: Coba.", self.art, output, round_seconds=.5,
                               strict_native=True, **options)
        return json.loads((output / "src/timeline.json").read_text())["authoredMotion"]["provenance"]

    def test_strict_accepts_native(self):
        self.declare("NATIVE_PROCEDURAL")
        self.assertEqual(self.strict()["policy"], "strict-native")

    def test_strict_requires_native_declaration(self):
        with self.assertRaisesRegex(ValueError, "declaration"):
            self.strict()
        self.declare("ASSET_ASSISTED")
        with self.assertRaisesRegex(ValueError, "ASSET_ASSISTED"):
            self.strict()

    def test_strict_disallows_uninventoried_sound_plan_override(self):
        self.declare()
        external = self.home / "other.json"
        external.write_text("{}")
        with self.assertRaisesRegex(ValueError, "sound-plan.json"):
            self.strict(sound_plan=external)

    def test_strict_rejects_linked_metadata(self):
        self.declare()
        (self.art / "sound-plan.json").symlink_to(self.js)
        with self.assertRaisesRegex(ValueError, "regular"):
            self.strict()

    def test_strict_requires_inventory_for_transitive_cues(self):
        self.declare()
        plan = self.art / "sound-plan.json"
        plan.write_text(json.dumps({"events":[{"file":"outside.wav"}]}))
        file = self.art / "provenance.json"
        data = json.loads(file.read_text())
        data["files"][plan.name] = dict(self.row, sha256=hashlib.sha256(plan.read_bytes()).hexdigest())
        file.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "inventoried"):
            self.strict()
