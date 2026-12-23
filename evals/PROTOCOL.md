# Evaluation protocol

The first commit contains the questions, expected PDF pages, case-sensitive evidence strings, file digests, scorer and targets. The author read the source pages to write both sets before implementing search. Split by source report, with the same four broad topics in both sets. All reports are searchable. Only development outcomes informed retrieval changes. The held-out set is visible for audit, so future tuning needs a fresh test set.

Each split has 24 positive cases with a single designated reference and 10 negatives. Negatives mix unrelated facts with unsupported attributes of real hardware. They were checked against the extracted corpus. No independent annotator validated the labels. Some questions reuse technical vocabulary from their source. The sample is small and purposive.

## Scoring

- Recall@5 counts positive questions whose designated NTRS ID and physical PDF page appear among the first five distinct pages, even after a refusal.
- Citation validity divides passing citations by all answers, including any answers to negative questions. A pass requires a quote on the designated page, its exact page URL, a top-five position and the labeled substring inside the quote. A different page with equivalent evidence fails. This checks text containment, not semantic entailment. No answers scores zero.
- Correct abstentions count negative cases with neither quote nor citation. Supported answer rate divides valid answers by all positives. Track this separately so excessive abstention stays visible.
- The required thresholds are 0.85, 0.95 and 8 of 10. Compare before rounding. Query times include embedding through decision, excluding index load, verification and HTTP.

## Development decisions

The [initial run](../results/baseline.json) used a zero cross-encoder cutoff and split after periods before numbers. It lost the comparison in dev-07 at “vs.” and answered four unsupported questions. Protecting abbreviations restored the missing page. The highest revised negative score was 4.08. A cutoff of 5 and a cutoff of 6 both retained 22 positive answers. Use 6 for a wider buffer because related passages can mention a speed without establishing a maximum. These scores are raw logits, not probabilities. Averaging a second title-prefixed pass did not improve the development totals, so the final pipeline uses a single pass.

The [selected run](../results/dev.json) kept 21 strict matches. The other answer (dev-13) gives the parachute count from another report. Leave the reference and scoring rule unchanged. Freeze the retrieval code, threshold and manifest before the explicit held-out run. Archive every prediction, including refusals. Never use held-out errors to adjust this release.
