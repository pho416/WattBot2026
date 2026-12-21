"""Opt-in, fail-closed relocation of post-answer-cue evidence within the user message."""
import copy

CUE = 'JSON Answer:'

def relocate_post_cue_evidence(request):
    out = copy.deepcopy(request)
    msg = out['messages'][1]['content']
    if msg.count(CUE) != 1:
        raise ValueError('Expected exactly one JSON Answer cue')
    head, tail = msg.split(CUE)
    if not tail.strip():
        return out
    # Require the suffix to consist exclusively of complete, source-tagged blocks.
    import re
    block = re.compile(r'\s*\[ref_id=([A-Za-z0-9_.-]+)(?:;[^\]\n]*)?\].*?\[/ref_id=\1\]', re.S)
    pos = 0
    while pos < len(tail):
        m = block.match(tail, pos)
        if not m:
            if tail[pos:].strip():
                raise ValueError('Unrecognized post-cue content; refusing relocation')
            break
        pos = m.end()
    out['messages'][1]['content'] = head + tail + '\n\n' + CUE
    return out
