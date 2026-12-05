"""Store the editorial brief on the existing project timeline."""

BRIEF_FIELDS = (
    'audience', 'objective', 'message', 'archetype', 'artDirection', 'typography', 'color',
    'grid', 'hierarchy', 'motion', 'rhythm', 'storytelling', 'sound',
)
SCENE_FIELDS = ('understanding', 'focus', 'hero', 'support', 'motionPurpose', 'narrationLink', 'transition')


def design_record(timeline, route, authored=None):
    authored = {} if authored is None else authored
    if not isinstance(authored, dict) or authored.keys() - {'brief', 'scenes', 'overrides'}:
        raise ValueError('Design accepts brief, scenes and overrides in the existing project plan.')

    def notes(value, fields):
        if not isinstance(value, dict) or value.keys() - set(fields) or any(
                not isinstance(text, str) or not text.strip() or len(text) > 600 for text in value.values()):
            raise ValueError('Design notes must use supported fields with nonempty text up to 600 characters.')
        return value

    brief = notes(authored.get('brief', {}), BRIEF_FIELDS)
    entries = authored.get('scenes', [])
    if not isinstance(entries, list):
        raise ValueError('Design scenes must be an array of editorial notes indexed by round.')
    rounds = {scene['round'] for scene in timeline['scenes']}
    by_round = {}
    for entry in entries:
        if not isinstance(entry, dict) or type(entry.get('round')) is not int or entry['round'] not in rounds or entry['round'] in by_round:
            raise ValueError('Each design note must identify one existing round once.')
        by_round[entry['round']] = notes({k: v for k, v in entry.items() if k != 'round'}, SCENE_FIELDS)
    return {
        'version': 1, 'route': route, 'brief': brief,
        'pendingBrief': [field for field in BRIEF_FIELDS if field not in brief],
        'observed': {'style': timeline['stylePreset'], 'fontProfile': timeline.get('fontProfile'),
                     'ratio': timeline['aspectRatio'], 'audio': timeline.get('audioMode')},
        'scenes': [{'round': scene['round'], 'notes': by_round.get(scene['round'], {}),
                    'pending': [field for field in SCENE_FIELDS if field not in by_round.get(scene['round'], {})]}
                   for scene in timeline['scenes']],
        'overrides': authored.get('overrides', []),
    }
