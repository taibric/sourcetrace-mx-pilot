# Annotation rules (pilot)

1. **Two clocks.** Every question has an as-of date and an evidence cutoff. A document is visible only if its publication date is on or before the cutoff.
2. **Publication date** is the DOF issue date when the instrument is published in the DOF. A press bulletin is a separate, non-authoritative document with its own date.
3. **"A los N días naturales siguientes a su publicación".** Day 1 is the day after publication; the instrument applies from day N. Provisional pending legal reviewer sign-off; LFDA results reported separately, not treated as adjudicated legal facts.
4. **Business days** (días hábiles) are out of pilot scope and raise an error rather than being approximated.
5. **Validity windows.** A periodic value (UMA, minimum wage) stops applying when the rule that governs it says a new value takes effect, even if the new value is not yet known. If the new value is not visible at the cutoff, the correct answer is to abstain.
6. **Abstention** is correct only when the structured fixture at the cutoff does not explicitly support any answer for the as-of date. Answering with a nearby value is wrong.
7. **Leakage.** Citing a document published after the cutoff makes the answer wrong, even when abstaining. Missing, unknown, and unsupported answer sources are rejected. Currency units and applicable announcement-only evidence status are required.
8. **Statuses:** published_not_in_force, in_force, conditionally_in_force, amended, repealed, partially_invalidated, corrected_by_errata, not_published_by_cutoff.
