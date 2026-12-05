# Professional sound design

Lock the picture and mark the moments that change what the viewer should notice. Use the end of a motion path for a contact and the movement interval for a sweep. Mark quiet passages before picking sounds. A short hand gesture under a sentence generally needs much less level than the same action in a wordless scene. [Demo gallery](../examples/showcase/README.md) · [Demo gallery](../examples/showcase/README.md)

## Production

- Use `--audio-profile professional-sfx` for effects without music. Available treatments also include `cinematic`, `premium-ui`, `luxury-glass`, `character-foley` and `dialogue-first`. `silent` suppresses effects and generated beds while preserving existing dialogue. Use `procedural` to explicitly select legacy synthesis. Existing `auto`, `studio`, `minimal` and `rhythmic` settings retain their legacy route.
- Provide `--sound-library` and, if needed, `--sound-events` to `fast_produce.py` or `author_motion.py`. MCP production takes the same `audio_profile`, `sound_library` and `sound_events` fields. A profile also accepts authored motion events or a compiled talking-head shot plan with cutaways and verified gesture bindings. The director does not infer frame contacts from raw video.
- The event sheet uses the final picture frame clock. A compact example follows. `pan`, `gainDb`, `highpassHz`, `reverse` and `sourceOffsetMs` are optional editorial controls. In a voiced scene, set `dialogue` when using a manually authored event. For layered sound, author separate cue IDs and offset their frames as needed. Use `music.asset` and optional `music.gainDb` to select a verified, picture-length score from the library in a profile that allows music.
- The director reports which recording it selected and why it left a moment quiet. Use `"asset": "mute"` to override a cue to silence. Including `"fallback": true` explicitly permits legacy synthesis if matching sources run out. Leave it off for recorded-only work. Imported asset types distinguish `local-recorded`, `recorded` and `earshot-generated`.

```json
{
  "version": 1,
  "quiet": [[90, 120]],
  "events": [
    {
      "id": "latch",
      "role": "press",
      "action": "The latch seats",
      "frame": 28,
      "contactFrame": 32,
      "durationFrames": 14,
      "material": "wood",
      "asset": "wood-tap-dry",
      "pan": 0.18
    }
  ]
}
```

```sh
python scripts/fast_produce.py --prompt 'Detail produk' --round-seconds 2 --offline \
  --audio-profile premium-ui --sound-library work/sfx-library.json \
  --sound-events events.json --out-dir /tmp/amv-audio-example
```

## Discover and verify

```sh
python scripts/sound_library.py search 'glass tap' --category sound_effect --license cc0 --seconds 5
python scripts/sound_library.py verify work/sfx-library.json
python scripts/sound_library.py cache /private/reviewed-library.json
```

Discovery returns ranked, unapproved candidates. Visit the provider's original asset page and check its license and creator. Enter the evidence URL, original URL, license, title, creator, attribution, source type, and separate permissions for commercial use, modification, raw redistribution and library redistribution. For an approved download, record its expected SHA‑256, WAV media details and relative cache path. An OAuth bearer token can be supplied as `OPENVERSE_TOKEN` for discovery. Discovery sends search terms to Openverse. Mixing reads local files. A network access denial or rate limit returns an error without retries. Verify cached bytes before rendering and keep restricted assets outside the repository. Under CC BY 4.0, carry the author, source, license and any edits into delivery credits.

A local library can hold original or authorized recordings with explicit permission. Preview gain makes quiet source masters audible while their original WAVs and SHA‑256 remain intact. A metal scrape or a recorded instrument can serve as a Foley proxy after editorial selection. The manifest records the actual instrument. [Demo gallery](../examples/showcase/README.md) · [Demo gallery](../examples/showcase/README.md)

## Mix and verify a locked picture

```sh
python scripts/sound_remux.py picture.mp4 /tmp/mix-review.mp4 --work /tmp/amv-private-stems \
  --profile dialogue-first --library work/sfx-library.json --events events.json \
  --base-audio /private/dialogue-only.wav --sfx-off /tmp/mix-dialogue-only.mp4
```

Supply a clean dialogue stem at the picture's start time. If the old master has effects already mixed in, recover the dialogue or music stem from the original build. Adding new sound to the baked mix can double those effects. Reuse a separate licensed score with `--music` and optional `--music-gain-db` on the locked-picture command. Long or short stems must be cut to the picture clock before mixing. Record the license for the score with the delivery.

The mixer uses equal-power stereo positioning, fades, a per-cue high-pass, speech-envelope ducking and a shared mastering envelope. It writes frame-clock-aligned 48 kHz stems for dialogue, SFX, dry mix and bed, plus grouped Foley or ambience or retained music where present. The audio-only export copies encoded video packets, checks PTS/DTS and runs a full decode and AAC peak check. Always audition a short window before publishing a full-length review. Treat meter readings as technical evidence. Listen for intelligibility, distracting repeats, material fit and timing at normal speed. [Demo gallery](../examples/showcase/README.md)

## Rank sound against visual evidence

Authored motion events can include a named normalized position track, or explicit `velocity`, `weight`, `distance` and `sceneEnergy` on a zero-to-one scale. Attach the frame of visible contact to `contactFrame` and optionally set `pan`. If the motion signal is unconfirmed, use `"evidence": "proposed"` and review the direction report before assigning sound. Verified talking-head gesture bindings use their compiled trigger clock. Unknown actions and low-confidence proposals stay quiet.

The director recognizes common Indonesian and English action and material terms, prefers appropriate recordings over declared proxies, and considers distance, repetition and intended duration. Use explicit `water` or `cairan` for liquid cues. The English material tag `air` means air movement. An optional `layerRole` requests a quieter secondary effect in permissive profiles. Quiet windows also bound effect tails. The `mix_manifest.json` direction list keeps the top five candidates, material/profile/motion matches and the reason for any silent event. [Demo gallery](../examples/showcase/README.md)

Use `python scripts/sound_library.py audit work/sfx-library.json` to verify cached WAV digests, decode, signal bounds, measured media metadata and exact normalized-signal duplicates. The asset manifest separates `recorded` from `earshot-generated`. Archive receipts quote the creator, original listing, and exact downloaded archive blob. `EARSHOT-OUTPUT` identifies the pinned upstream grant and requires the generator version, revision, design and seed. Earshot reproducibility is optional for users of the cached library. [Demo gallery](../examples/showcase/README.md) · [Demo gallery](../examples/showcase/README.md)
