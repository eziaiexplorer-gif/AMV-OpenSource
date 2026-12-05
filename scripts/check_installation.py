#!/usr/bin/env python3
"""Check the installed AMV command line, MCP and optional review samples."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]


def command(*args, **options):
    return subprocess.run(args, cwd=ROOT, check=True, text=True, **options)


def verify_mcp():
    messages = [{'jsonrpc': '2.0', 'id': index, 'method': method}
                for index, method in enumerate(('initialize', 'tools/list'), 1)]
    result = command(sys.executable, 'scripts/mcp_server.py', capture_output=True,
                     input=''.join(json.dumps(item) + '\n' for item in messages), timeout=30)
    start, listing = [json.loads(line)['result'] for line in result.stdout.splitlines()]
    if start['serverInfo']['name'] != 'auto-motion-video-editor-mcp':
        raise RuntimeError('Identitas server MCP berbeda dari AMV.')
    tool = next(item for item in listing['tools'] if item['name'] == 'step1_fast_produce_scene')
    fields = tool['inputSchema']['properties']
    if not {'input_video', 'audio_manifest', 'caption_alignment'} <= fields.keys():
        raise RuntimeError('Kontrak build MCP tidak lengkap.')
    print('MCP initialize dan tools/list siap.', flush=True)


def render_samples():
    directory = ROOT / 'work'
    directory.mkdir(exist_ok=True)
    target = Path(mkdtemp(prefix='install-check-', dir=directory))
    for orientation, ratio, artwork, extra in (
        ('portrait', '9:16', 'canvas', ()),
        ('landscape', '16:9', 'three', ('--three',)),
    ):
        scene = target / orientation
        video = target / f'{orientation}.mp4'
        command(sys.executable, 'scripts/author_motion.py', '--script-file', 'examples/release/script.txt',
                '--artwork', f'examples/release/{artwork}', '--ratio', ratio, '--round-seconds', '1',
                '--strict-native', '--out-dir', str(scene), *extra)
        command('node', 'scripts/verify_and_render.js', '--html', str(scene / 'index.html'),
                '--render', '--out', str(video))
        command('ffmpeg', '-v', 'error', '-xerror', '-i', str(video), '-f', 'null', '-')
    print(f'Sampel video: {target}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-samples', action='store_true')
    args = parser.parse_args()
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.cache/ms-playwright'))
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        parser.error('Gunakan Python 3.12 64-bit dari virtual environment AMV.')
    for tool in ('node', 'ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            parser.error(f'{tool} belum tersedia di PATH. Baca docs/INSTALLATION.md.')
    command(sys.executable, '-m', 'pip', 'check')
    command(sys.executable, 'scripts/fast_produce.py', '--help', capture_output=True)
    verify_mcp()
    command('node', 'scripts/render_runtime.js', '--webgl')
    if args.render_samples:
        render_samples()
    print('Pemeriksaan instalasi lulus.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, StopIteration, subprocess.SubprocessError) as error:
        raise SystemExit(f'Pemeriksaan AMV gagal: {error}') from error
