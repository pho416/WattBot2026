# Frozen cross-encoder objectives — before diagnostic outputs

C: Retrieve documents relevant to the user's question.

D: Determine whether the evidence contributes information useful for answering the original question. Consider requested facts, numerical operands, statistical quantities, definitions, measurement boundaries, qualifiers, comparison benchmarks, table headers and supporting relationships. Distinguish answer-supporting information from merely topical discussion. Evidence supporting a scientifically plausible alternative interpretation may also be useful when the question is ambiguous.

Use the model's native yes/no scoring interface; score one question and one exact evidence unit independently. Do not supply gold, question IDs, reference labels, expected answers or contrast labels. Strict positive-negative pairs and ambiguous cases must be evaluated separately. Before inference, freeze the dataset and labels. Compare Salience, Jina and both cross-encoder objectives on common scored subsets; report full available coverage separately. No generated answers or notes.
