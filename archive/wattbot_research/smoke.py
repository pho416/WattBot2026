"""Real local retrieval -> literal extraction -> proof -> competition serialization.

A source-derived cloze exercises plumbing, never competition accuracy. The
extractor is deliberately narrow; it is not the approved comparison generator.
"""
from dataclasses import asdict
from pathlib import Path
import json
import re

from wattbot.storage import save
from wattbot.common import digest, write_csv
from wattbot.contracts import ContractError, Question
from wattbot.corpus.store import Corpus
from wattbot_research.extractive import ExtractiveGenerator
from wattbot.grounding.numeric import NUMBER, decimal
from wattbot.native.vertical_slice import WattBot
from wattbot.generation.planning import analyze
from wattbot.retrieval.hybrid import HybridSearch, load_budget


def offline_smoke(root:Path,out:Path):
    out.mkdir(parents=True,exist_ok=False)
    corpus=Corpus.load(root)
    chosen=None
    # No QA bank, gold citations, historical predictions or reserved questions.
    # Select a long direct prose statement with one literal quantity. Its cloze
    # question includes no numeric answer. This is intentionally an easy plumbing
    # check, not a held-out question-answering evaluation.
    for c in corpus.chunks:
        if c['content_type']!='text':continue
        for sentence in re.split(r'(?<=[.!?])\s+|\n',c['text']):
            if not 22<=len(sentence.split())<=60:continue
            nums=list(re.finditer(r'(?<![\w.])'+NUMBER+r'(?![\w.])',sentence))
            if len(nums)!=1:continue
            n=nums[0]
            u=re.match(r'\s*(kWh|MWh|TWh|MW|GW|percent|liters)\b',sentence[n.end():])
            if not u:continue
            text='What value in '+u[1]+' completes this source statement: '+sentence[:n.start()]+'[quantity]'+sentence[n.end():]
            q=Question('source_smoke',text,u[1])
            plan=analyze(q)
            if plan.relationship=='direct' and plan.answer_type=='scalar' and len(plan.slots)==1 and not plan.scope:
                chosen=(q,c,sentence,n.group());break
        if chosen:break
    if chosen is None:raise ContractError('No literal source smoke candidate available')
    q,source,sentence,value=chosen
    # Freeze this source-derived input before generating its prediction.
    save(out/'input.json',{'question':asdict(q),'derivation':'source-only cloze; no QA labels',
                           'source_chunk':source['chunk_id'],'source_sentence':sentence,'corpus':corpus.fingerprint})
    search=HybridSearch(root,'hybrid-rerank');budget=load_budget(root)
    result=WattBot(corpus,search,budget,ExtractiveGenerator(),recovery_rounds=0).answer(q)
    save(out/'result.json',result)
    if result['status']!='answer' or decimal(result['submission']['answer_value'])!=decimal(value):
        raise ContractError('Real corpus smoke did not reproduce its direct source quantity')
    write_csv(out/'submission.csv',[result['submission']])
    receipt={'passed':True,'backend':'offline-literal-extractor','real_cached_retrieval':search.fingerprint,
             'source_doc':source['doc_id'],'source_chunk':source['chunk_id'],'question_digest':digest(asdict(q)),
             'elapsed_seconds':result['elapsed_seconds'],'paid_calls':0,'llm_generations':0,
             'scope':'Source-derived cloze plumbing check only; no live/model accuracy evidence'}
    save(out/'receipt.json',receipt)
    return receipt
