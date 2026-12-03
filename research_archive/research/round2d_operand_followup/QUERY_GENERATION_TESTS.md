# Generic query tests, not q222-specific logic

The helper uses only the actual question and existing parsed requirements; no
question ID, gold source, answer value or saved failure trace enters generation.
An AST literal check excludes q222/Gao/Luccioni/Gemma2/BLOOM/gold operand literals
from the helper. Known diagnostic strings appear only in research observations,
not production generation rules.

| Deterministic fixture | Behavior tested |
|---|---|
| Owner + two named model operands | Preserve owner and model/version tokens; two focused queries |
| Same question, different ID | Identical query output |
| Two entities, distinct years | Each operand keeps its own period |
| One entity, training vs inference | Both scenario roles represented |
| First entity has multiple roles | Second query still represents the other entity |
| Categorical/exact request-rate question | No new operand fallback; existing rate overrides take priority |
| Direct single-entity quantity | Unsupported decomposition safely uses old plan |
| Three named entities | No silent truncation to only two entities; return no new plan |
| Oversize entity/query | Never emit a query beyond500characters |
| Existing nonempty proof queries | Preserve exact existing query list |
| Accepted first proof | No recovery callback/new native search, covered by existing scientific tests |
| Missing/failed native retrieval | No loop, no added evidence, original context unchanged |

In the fresh permitted q222 observation, the generic helper produces
`Google Gemma2` and `BLOOM training emissions`. Native Jina search returns the Gao
footnote at raw rank14. These strings are **outputs**, not hardcoded exceptions.
The parent table is not injected from a gold document locator.

Limits: existing entity extraction is heuristic, not a pretrained semantic parser.
Unrecognized aliases, lowercase names or complex>2-entity chains can fall back.
Source scenario/year/model equivalence is not established by query wording.
Accepted proof is the existing sufficiency gate; rejection for formatting can
still trigger unneeded retrieval when source evidence is already available.
No stronger semantic sufficiency detector was smuggled into this experiment.

All query and integration tests pass in the final **425-test** repository suite.
This is neither independent validation nor an answer-accuracy measurement.
