"""Focused synthetic tests for the adapted-SuRe selector (order invariance, index mapping, aggregation vs official SuRe,
parser fallbacks, and the production-normalisation fix)."""
import itertools, json, sys
from pathlib import Path
import numpy as np
M = Path('/mmlab_students/storageStudents/nguyenvd/utrg-tribc/WattBot2026'); HERE = M / 'outputs/research/sure_native_20261204'
sys.path.insert(0, str(M)); sys.path.insert(1, str(HERE))
_argv = sys.argv; sys.argv = sys.argv[:1]
import adapted as A
sys.argv = _argv
from functions.get_preds import get_final_pred_sure
from functions.verification import postprocess_rank


def judge(winner_pos_first, winner_pos_second):
    return f'Passage {winner_pos_first}', f'Passage {winner_pos_second}'


def test_rank_vec_maps_order_swapped_answers_to_candidate_ids():
    # f(i,j): Passage 1 = i. f(j,i): Passage 1 = j.  Consistent preference for i: ('Passage 1', 'Passage 2').
    assert A.rank_vec('Passage 1', 'Passage 2') == [1, 0]
    assert A.rank_vec('Passage 2', 'Passage 1') == [0, 1]
    assert A.rank_vec('Passage 1', 'Passage 1') == [0.5, 0.5]       # position bias -> no preference


def test_candidate_order_invariance_k2_and_k3():
    rng = np.random.default_rng(0)
    for k in (2, 3):
        for _ in range(200):
            strength = rng.permutation(k)                               # a consistent (non-positional) judge prefers higher strength
            verd = [rng.choice(['True', 'False']) for _ in range(k)]
            def run(order):
                ranks = {}
                for a, b in itertools.combinations(range(k), 2):
                    i, j = order[a], order[b]
                    w = i if strength[i] > strength[j] else j
                    r1 = 'Passage 1' if w == i else 'Passage 2'; r2 = 'Passage 1' if w == j else 'Passage 2'
                    ranks[(a, b)] = A.rank_vec(r1, r2)
                sel, score = A.select(k, [verd[o] for o in order], ranks)
                return order[sel], sorted(score)
            base = run(list(range(k)))
            for perm in itertools.permutations(range(k)):
                got = run(list(perm))
                if len(set(np.round(base[1], 6))) == len(base[1]):   # unique maximum -> winner must not depend on candidate order
                    assert got[0] == base[0]


def test_k2_aggregation_equals_official_get_final_pred_sure():
    verdicts = ['True', 'False', 'Cannot determine', 'Unknown', 'True.', 'Answer: True']
    answers = ['Passage 1', 'Passage 2', 'N/A', 'Answer: Passage 1', '[Passage 2]']
    for v1, v2, a1, a2 in itertools.product(verdicts, verdicts, answers, answers):
        rv = A.rank_vec(a1, a2)
        ours, _ = A.select(2, [v1, v2], {(0, 1): rv})
        off, _, idx = get_final_pred_sure([['c0']], [['c1']], ['s0'], ['s1'], [v1], [v2], [np.array(rv, dtype=float)])
        assert ours == (0 if off[0] == ['c0'] else 1), (v1, v2, a1, a2)


def test_official_parser_fallbacks_documented():
    # error forms fall back to the other order; '[Passage 2]' is not an error form and becomes a tie
    assert postprocess_rank('n/a', 'passage 1') == 1          # 'n/a' is an error form; other order says Passage 1 = j -> j wins
    assert postprocess_rank('answer: passage 1', 'passage 2') == 0
    assert postprocess_rank('[passage 2]', 'passage 1') == 0.5


def test_tie_breaks_to_historical_first_candidate():
    sel, score = A.select(3, ['True'] * 3, {(0, 1): [0.5, 0.5], (0, 2): [0.5, 0.5], (1, 2): [0.5, 0.5]})
    assert sel == 0


def test_production_normalisation_merges_boolean_forms():
    from repro.stage15.stage15_runner import parse_native_answer
    q = 'True or False: most data centers use roughly comparable amounts of power.'
    norm = lambda v: str(parse_native_answer(json.dumps({'explanation': '', 'answer': v, 'answer_value': v, 'ref_id': ['x']}), q, 'is_blank', deterministic_v2=True)['answer_value'])
    assert norm('False') == '0' and norm('True') == '1'
    assert A.same(norm('False'), '0', 'is_blank')               # after the fix, 'False' and '0' are one candidate
