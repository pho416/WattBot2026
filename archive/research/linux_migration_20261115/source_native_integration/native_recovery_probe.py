"""Actual pinned native recovery without any permitted LLM transport."""
import asyncio
from dataclasses import asdict
import os
from pathlib import Path

from wattbot.api_budget import ModelLimit, SharedBudget
from wattbot.contracts import Question
from wattbot.corpus import Corpus
from wattbot.evidence_selection import selection_prompt
from wattbot.kohaku_live import pipeline
from wattbot.kohaku_recovery import recover_native
from wattbot.production_run import configure_native_environment
from wattbot.scientific import native_packets
from wattbot.scientific_run import read
from wattbot.storage import save

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = Path(__file__).resolve().parent


class NoInference:
    def call(self, *args, **kwargs):
        raise RuntimeError('Offline recovery must never request paid inference')


async def run():
    configure_native_environment(ROOT)
    os.environ['OPENROUTER_API_KEY'] = 'offline-no-inference'
    corpus = Corpus.load(ROOT)
    directory = OUTPUT.parent / 'production_serialized_development'
    protocol = read(directory / 'protocol.json')
    _, native = pipeline(ROOT, Path(protocol['reference']), Path(protocol['index']),
                         NoInference(), ModelLimit(**protocol['limits']), 'offline')
    row = next(row for row in read(directory / 'inputs.json') if row['id'] == 'q243')
    question = Question.from_dict(row)
    record = read(directory / 'questions/q243.json')
    queries = record['proof_attempts'][0]['raw_proof']['recovery_queries']
    packets, trace = await recover_native(native, question, corpus, queries)
    original = native_packets(dict(record, evidence=record['native_evidence']), corpus)
    unique = list({packet.id: packet for packet in original + packets}.values())
    save(OUTPUT / 'native_recovery_offline.json', {'question': row, 'trace': trace,
        'original_packet_count': len(original), 'combined_packet_count': len(unique),
        'packets': [asdict(packet) for packet in packets],
        'selection_prompt_bytes': len(selection_prompt(ROOT, question, unique).encode()),
        'paid_api_calls': 0, 'accuracy_measured': False,
        'budget': SharedBudget.for_workspace(ROOT).receipt()})
    print('Native recovery:', len(original), '->', len(unique), 'packets;',
          trace['elapsed_seconds'], 'seconds; 0 paid calls')


if __name__ == '__main__':
    if (OUTPUT / 'native_recovery_offline.json').exists():
        raise RuntimeError('Preserve completed recovery probe')
    asyncio.run(run())
