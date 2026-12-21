"""Narrow offline extractive backend, NOT a stand-in for the intended LLM.

Answers only a unique numeric sentence with literal query-term coverage and an
adjacent requested unit. No model, fabricated completions, learned semantics,
multi-operand inference or API calls. Useful for exercising the real pipeline.
"""
import json
import re

from wattbot.grounding.numeric import NUMBER, unit_key

STOP=set('what which is was were are the a an of in on for to according did does how much many as by and'.split())


class ExtractiveGenerator:
    def complete(self,system,prompt,images=()):
        if images:
            raise ValueError('Extractive backend cannot interpret images')
        body=prompt.split('QUESTION PLAN\n',1)[1]
        plan=json.loads(body.split('\nPREVIOUS CHECK ISSUES',1)[0])
        packets=[json.loads(line) for line in body.split('\nSOURCE EVIDENCE\n',1)[1].split('\n\n') if line.strip()]
        terms=set(re.findall(r'[a-z0-9]+',plan['question'].lower()))-STOP
        matches=[]
        if plan['answer_type']=='scalar' and len(plan['slots'])==1 and plan['relationship']=='direct':
            for p in packets:
                for sentence in re.split(r'(?<=[.!?])\s+|\n',p['text']):
                    overlap=len(terms&set(re.findall(r'[a-z0-9]+',sentence.lower())))/max(1,len(terms))
                    nums=list(re.finditer(r'(?<![\w.])'+NUMBER+r'(?![\w.])',sentence))
                    if overlap<0.7 or len(nums)!=1 or not all(s.lower() in sentence.lower() for s in plan['scope']):
                        continue
                    n=nums[0]
                    following=unit_key(sentence[n.end():].lstrip(' :'))
                    target=unit_key(plan['answer_unit'])
                    if following.startswith(target) and (len(following)==len(target) or not following[len(target)].isalnum()):
                        matches.append((p,sentence,n.group()))
        values={v for _,_,v in matches}
        raw={'status':'insufficient','reason':'unsupported_inference','missing':['Outside the narrow offline extractor contract or ambiguous evidence'],
             'explanation':'The offline extractor cannot establish a unique direct numerical answer.'}
        if len(values)==1:
            p,sentence,value=matches[0]
            raw={'status':'answer','answer_type':'scalar','facts':[{'id':'f1','slot':'s0','evidence_id':p['evidence_id'],
                  'quote':sentence,'value':value,'unit':plan['answer_unit']}], 'expression':{'fact':'f1'},
                 'slot_checks':[{'slot':'s0','facts':['f1'],'judgment':'supported'}],
                 'scope_checks':[{'requirement':s,'facts':['f1'],'evidence_id':p['evidence_id'],'quote':sentence,'judgment':'matched'} for s in plan['scope']],
                 'claims':[{'text':sentence,'facts':['f1']}],'explanation':sentence}
        return {'content':json.dumps(raw),'backend':'offline-literal-extractor-v1','usage':{'cost':0}}
