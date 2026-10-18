# Evidence-grounded review

Historical reference only: factory's manual flow does not launch separate Code-grounder or
Historian roles, require confidence-score thresholds or run a second review engine. The
single independent reviewer uses references/reviewer-role.md and engineering:ponytail-review.

Useful adversarial questions remain part of that one review: do cited file:line witnesses
exist at the exact target, do assertions prove the claimed behavior, do connected error/
concurrency/security paths hold, and does relevant local history reveal a known regression?
Read approved criteria and raw code before adopting the preparer's narrative. Unavailable
facts are limits to report, not proof of safety or permission for extra live operations.

No nested reviewers, fixes, publication or lifecycle control. Missing evidence is
insufficient_data. Root's common deterministic engine validates the independent report,
real runner and required criteria; subjective confidence is not an acceptance substitute.
