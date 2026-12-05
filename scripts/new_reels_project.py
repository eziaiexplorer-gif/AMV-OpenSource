#!/usr/bin/env python3
"""Prepare an ignored Reels workspace with the owner's saved defaults."""
import argparse
import copy
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def select_day(text, day):
    headings = list(re.finditer(r'^##\s+HARI\s+(\d+)\b[^\n]*', text, re.MULTILINE))
    for index, match in enumerate(headings):
        if int(match.group(1)) == day:
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            return text[match.start():end].strip() + '\n'
    raise ValueError(f'HARI {day:02} tidak ditemukan dalam naskah.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug', required=True, help='Nama proyek huruf kecil, angka, dan tanda hubung')
    parser.add_argument('--title', help='Judul; default memakai judul naskah')
    parser.add_argument('--source', type=Path, help='Naskah Markdown atau content bible lokal')
    parser.add_argument('--day', type=int, help='Ambil hanya HARI yang dipilih dari content bible')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', args.slug) or len(args.slug) > 90:
        parser.error('--slug harus berupa huruf kecil/angka yang dipisahkan tanda hubung, maksimal 90 karakter.')
    if args.day is not None and (not args.source or args.day < 1):
        parser.error('--day memerlukan --source dan angka hari positif.')
    project = REPO / '.cache' / args.slug
    manifest = project / 'src/production.json'
    if manifest.exists():
        print(json.dumps({'status': 'EXISTING', 'project': str(project), 'manifest': str(manifest),
                          'message': 'Lanjutkan proyek yang ada; tidak ada file yang ditimpa.'}, ensure_ascii=False))
        return
    if project.exists() and any(project.iterdir()):
        parser.error('Folder kerja sudah berisi file tanpa manifest; pilih slug lain atau periksa folder tersebut.')
    try:
        source = args.source.read_text(encoding='utf-8') if args.source else ''
        if args.day is not None:
            source = select_day(source, args.day)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    defaults = json.loads((REPO / 'config/reels-defaults.json').read_text(encoding='utf-8'))
    heading = next((line.lstrip('# ').strip() for line in source.splitlines() if line.startswith('#')), '')
    duration = re.search(r'\*\*Durasi:\*\*\s*(\d+)\s*detik', source)
    content_format = re.search(r'\*\*Format:\*\*\s*([^·\n]+)', source)
    accent = re.search(r'\*\*Aksen:\*\*\s*([^\n]+)', source)
    video = copy.deepcopy(defaults['video'])
    if duration:
        video['durationSeconds'] = int(duration.group(1))
    if video['durationSeconds'] <= 0:
        parser.error('Durasi naskah harus positif.')
    spec = {
        'title': args.title or heading or args.slug, 'slug': args.slug, 'status': 'DRAFT',
        'format': content_format.group(1).strip() if content_format else None,
        'platform': defaults['platform'], 'brand': defaults['brand'], 'aspectRatio': '9:16',
        **video, 'voice': copy.deepcopy(defaults['voice']),
        'visual': {**defaults['visual'], 'accent': accent.group(1).strip() if accent else 'follow_script'},
        'render': copy.deepcopy(defaults['render']), 'audio': copy.deepcopy(defaults['audio']),
        'sourceFile': 'source/script.md' if source else None,
        'segments': [], 'scriptFidelityChecklist': [],
        'dataPolicy': 'Angka hasil pengujian hanya boleh berasal dari data sampel; ilustrasi diberi penjelasan.',
        'deliveryDirectory': f'output/{args.slug}', 'deliverables': defaults['delivery'],
    }
    for folder in ['src', 'source', 'assets/audio', 'assets/fonts', 'vendor', 'qa', 'renders']:
        (project / folder).mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if source:
        (project / 'source/script.md').write_text(source, encoding='utf-8')
    progress = {'script_and_storyboard': 'pending', 'voice_and_timing': 'pending',
                'geometry_and_visual_qa': 'pending', 'render': 'pending', 'final_verification': 'pending',
                'delivery': 'pending'}
    (project / 'qa/workflow-progress.json').write_text(json.dumps(progress, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'CREATED', 'project': str(project), 'manifest': str(manifest),
                      'next': 'Isi segments dan kutipan wajib dari naskah, lalu ikuti docs/CONTENT_WORKFLOW.md.'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
