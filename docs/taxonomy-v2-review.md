# Taxonomy v2 and delegated review

Priyank supplied partial judgments on 14 of the 40 original cases. Codex completed
the other 26, filled missing fields, normalized JSON booleans/topic aliases and
reviewed saved v1 evidence. All 40 now have complete annotations. Original review
objects are unchanged; the original user file and field-level provenance are saved.

Current files:

- `data/analyzed/evaluation-candidates-phase3.json`: fully annotated refinement set.
- `data/analyzed/delegated-review-completion.md`: readable labels and rationale.
- `data/analyzed/phase3-annotation-provenance.json`: original/final field audit.
- `data/analyzed/evaluation-candidates-phase3.priyank-original.json`: original edits.
- `data/analyzed/themes-phase3-v2.json`: new five-topic taxonomy.
- `data/analyzed/evaluation-candidates-taxonomy-v2.json`: fresh 20-case validation set.

Feature Requests is the fifth primary theme. Performance now includes account
reliability/frozen-account issues. UX/onboarding now includes concrete service and
customer-support experience. Pricing and Payments retain separate boundaries.
The plan permits at most five primary themes; account/support are explicit subtopics
within the requested broader categories, rather than additional overlapping themes.

Non-topic outcomes use null theme IDs; emoji-only feedback is irrelevant with
unknown language. Specific titles still reach the model when bodies are generic.
The finite English generic lexicon has English language metadata. Bare subjective
slow follows the user's generic judgment; specific short complaints remain eligible.

The 40 reviews informed the taxonomy/rules, so they now have split=tuning. They are
not an independent held-out benchmark. Assistant completions remain honestly marked
as such. Cases 13 and 15 preserve the user's positive flag, but it conflicts with
the existing specific-positive-evidence rubric and is flagged for adjudication.

Old v1 predictions/counts are preserved; they cannot be presented as v2 results.
The evaluator now rejects conflicting taxonomy sidecars. No new model calls were
made for this delegated review.

Next: freeze v2 definitions, run new classifications after provider capacity is
available, use these 40 cases for refinement, then validate on the separate fresh
20-case set. The fresh sample excludes all 40 refinement references, includes
keyword-based coverage of all five topic scopes and additional script diversity,
and has no prefilled ground truth. Numerical quality claims require independent
review. After quality acceptance, proceed to Phase 4 local pulse generation.
