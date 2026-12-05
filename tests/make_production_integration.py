"""Private synthetic files for the cross-engine browser regression."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from author_motion import build_authored_project
from media_tools import run_media
from mcp_server import handle_call_tool

root = Path(sys.argv[1])
action_sound = "--action-sound" in sys.argv[2:]
source, broll, foley = [root / name for name in ("source.mp4", "insert.mp4", "click.wav")]
for path, color, hz, seconds in ((source,"darkred",400,3), (broll,"darkgreen",1100,1)):
    run_media(["ffmpeg","-v","error","-f","lavfi","-i",f"color={color}:s=180x320:r=30:d={seconds}",
        "-f","lavfi","-i",f"sine=f={hz}:d={seconds}","-c:v","libx264","-threads","1","-c:a","aac",str(path)])
run_media(["ffmpeg","-v","error","-f","lavfi","-i","sine=f=850:d=0.5",str(foley)])

art = root/"art"
art.mkdir()
(art/"artwork.js").write_text("""
let stage, mesh;
window.StudioArtwork = {
  async mount(context) {
    const {THREE,mountThreeStage} = await import('../src/authored_three.mjs');
    stage=mountThreeStage(context);
    mesh=new THREE.Mesh(new THREE.BoxGeometry(1,2,.4),new THREE.MeshNormalMaterial());
    stage.scene.add(mesh);
  },
  paint({frame, motion}) {
    stage.camera.position.set(motion ? motion.at('camera')[0] : 1+frame/60,.4,5);
    stage.camera.lookAt(0,0,0);
    return stage.render();
  }
};
""")
if action_sound:
    (art/"motion-plan.json").write_text(json.dumps(dict(version=1, tracks={"camera":[
        dict(frame=12,value=[1]),dict(frame=36,value=[3],ease="in"),
    ]}, sound=dict(bedDb=None, actions=[
        dict(id="camera-sweep",track="camera",segment=0,action="travel",material="air",intensity=.7,reason="Follow camera travel."),
        dict(id="glass-lock",track="camera",segment=0,action="impact",material="glass",intensity=.7,reason="Glass locks on arrival."),
    ]))))
    handle_call_tool("step1_fast_produce_scene",dict(prompt_or_script="RONDE 1: Dimensi lokal.",
        artwork=str(art),out_dir=str(root/"child"),aspect_ratio="16:9",round_seconds=1,three=True))
else:
    build_authored_project("RONDE 1: Dimensi lokal.",art,root/"child",ratio="16:9",round_seconds=1,three=True)
context=dict(topic="Dimensi klip",rights="Synthetic fixture",sourceQuote="Klip punya dimensi",reason="Fixture cutaway.")
plan = dict(version=2,broll=[
    dict(project="child",start=.5,end=1.1,offset=.2,layout="cutaway",**context),
    dict(file="insert.mp4",start=1.2,end=1.65,layout="cutaway",**context),
    dict(project="child",start=1.75,end=2.3,offset=.3,layout="cutaway",**context),
], sfx=[dict(file="click.wav",start=1,end=1.35,gain=.2)])
if not action_sound:
    plan["broll"][2].update(layout="pip", pip_corner="lower-right")
if action_sound:
    plan["broll"][0]["sound_gain"] = .4
    plan["broll"][2]["sound_gain"] = .4
words=dict(words=[dict(word=w,start=.1+i*.74,end=.65+i*.74) for i,w in enumerate(("Klip","punya","dimensi","sendiri."))])
(root/"plan.json").write_text(json.dumps(plan))
(root/"words.json").write_text(json.dumps(words))
result=handle_call_tool("step1_fast_produce_scene",dict(input_video=str(source),tracking="none",offline=True,
    captions=str(root/"words.json"),shot_plan=str(root/"plan.json"),out_dir=str(root/"project")))
print(json.dumps(result))
