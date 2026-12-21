"""Execute only hash-pinned, dependency-free helpers from audited MIT sources.

This reuses TAGOP span grouping and FinQA row rendering, not their learned
taggers, retrievers, operator classifiers or trained financial models.
"""
import ast
from functools import lru_cache
from pathlib import Path

from wattbot.common import file_hash
from wattbot.contracts import ContractError


PINS = {
    'TAT-QA': ('870accc41953dcde885aabeb963d94aabdc0fbc3',
               'tag_op/tagop/modeling_tagop.py',
               '5d336836f3dd60b4753f205bed67d18b5900e7431748315787dcdda2e26a0c9a',
               ('get_continuous_tag_slots',)),
    'FinQA': ('0f16e2867befa6840783e58be38c9efb9229d742',
              'code/utils/general_utils.py',
              '98bac4efec9f4b56e11fc50564ebdf1a067cdce565232a10430f3e5343c5f4cc',
              ('remove_space', 'table_row_to_text')),
}


@lru_cache(maxsize=8)
def _extract(path, names):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    selected = [node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in selected} != set(names):
        raise ContractError('Pinned upstream pure helper is unavailable')
    namespace = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return {name: namespace[name] for name in names}


def helpers(root, name):
    commit, relative, sha, names = PINS[name]
    path = Path(root).parent / 'research_upstream' / name / relative
    if not path.is_file() or file_hash(path) != sha:
        raise ContractError(f'Upstream helper source changed or absent: {name}@{commit}')
    return _extract(path, names)
