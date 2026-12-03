"""Question-only rate recovery through the original Kohaku hierarchy."""
import asyncio
from dataclasses import asdict
import os
from pathlib import Path
import sys

from wattbot.api_budget import ModelLimit
from wattbot.contracts import Question
from wattbot.corpus import Corpus
from wattbot.kohaku_live import pipeline
from wattbot.kohaku_recovery import recover_native, recover_source_hierarchy
from wattbot.production_run import configure_native_environment
from wattbot.scientific import native_packets
from wattbot.scientific_run import read
from wattbot.source_selection import rate_recovery_queries
from wattbot.storage import save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


class NoInference:
    def call(self, *args, **kwargs):
        raise RuntimeError('No inference permitted during offline scope recovery')


async def run(identifier, label):
    configure_native_environment(ROOT)
    os.environ['OPENROUTER_API_KEY'] = 'offline-no-inference'
    directory = OUTPUT / 'fresh_production'
    rows = read(directory / 'inputs.json')
    question = Question.from_dict(next(row for row in rows if row['id'] == identifier))
    protocol = read(directory / 'protocol.json')
    corpus = Corpus.load(ROOT)
    _, native = pipeline(ROOT, Path(protocol['reference']), Path(protocol['index']),
                         NoInference(), ModelLimit(**protocol['limits']), identifier)
    record = read(directory / 'questions' / (identifier + '.json'))
    original = native_packets(dict(record, evidence=record['native_evidence']), corpus)
    extra, trace = await recover_native(native, question, corpus, rate_recovery_queries(question))
    if label == 'hierarchy':
        selected, hierarchy = await recover_source_hierarchy(native, question, corpus,
            record['proof_attempts'][0]['raw_proof'], original)
        extra.extend(selected)
        trace['source_hierarchy_recovery'] = hierarchy
    combined = list({packet.id: packet for packet in original + extra}.values())
    target = OUTPUT / ('native_scope_' + identifier + '_' + label + '.json')
    save(target, {'question': question.__dict__, 'packets': [asdict(packet) for packet in combined],
                  'trace': trace, 'new_paid_calls': 0, 'gold_used_for_retrieval': False})
    print('Recovered', len(original), '->', len(combined), 'packets; paid calls 0')
    for packet in extra:
        if 'exorbit' in packet.text.lower():
            print(packet.id, packet.page, packet.text[:2200])


if __name__ == '__main__':
    identifier = sys.argv[1]
    label = sys.argv[2] if len(sys.argv) > 2 else 'dense'
    if (OUTPUT / ('native_scope_' + identifier + '_' + label + '.json')).exists():
        raise RuntimeError('Preserve completed recovery probe')
    asyncio.run(run(identifier, label))
