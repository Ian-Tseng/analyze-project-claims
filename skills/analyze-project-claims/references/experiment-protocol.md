# Run comparisons and tuning loops

Use this when a claim will rest on comparing variants (a model, a feature set,
a prompt, a pipeline change) or on a tuning loop that tries one change after
another. It sets what to fix before running, how to read the numbers, and when
to stop. Freeze the success condition as a [claim gate](claim-gates.md).

Adapted from the Eval and Hillclimb playbooks and the Explain the Number and
Attack the Premise principles of pstack (MIT, cursor/plugins commit
`65f7ce6`, read 2026-12-16).

## 1. Fix the design before the first run

Write these down and freeze them before any result is seen:

- the variants, and an unchanged baseline run on the same tasks, data split,
  seeds and settings;
- the checks that decide the result and the threshold that counts as better;
- the exclusion rule (which runs or samples may be dropped, and why);
- a negative-control case when the change could hurt work it should not touch;
- for a change with several parts, an ablation (leave one part out, or the
  smallest subset) so a part that does nothing is not kept.

Run the baseline once first. If it is already at the ceiling or the floor, the
comparison cannot show a difference; fix the task before scaling up.

## 2. Run enough to beat the noise

- Run each variant at least twice (different seeds or trials) when random
  variation could change the verdict. Report the spread, not only the mean.
- A gap inside the spread is **inconclusive**, not a win.
- Report totals over every assigned run first, failed and dropped runs
  included. Report a filtered subset only after that, and label it.

## 3. Judge with checks first

- Decide the result with fixed, automatic checks whenever they can decide it.
- Use a model or person as judge only for qualities no check can measure. Give
  the judge outputs under neutral labels, never the variant or model name.
  For pairwise judging, run both orders and count an order flip as a tie.
  Check whether the winner is simply longer.
- Read a sample of the outputs yourself and compare with the scores. A
  disagreement means the judge is biased or the rubric is unclear.

## 4. Explain the number before you trust it

Before reporting or acting on a measured number:

- name what limits it (data size, a slow stage, a saturated metric);
- rule out that it measured something else: the wrong subject or file, a
  stale cache, leaked test data, a baseline run under different settings.

A result that improves for a reason nobody can name is a hypothesis, not a
finding.

## 5. Tuning loops: one change, one measurement

1. Build the measurement script, then prove it is sensitive: it must separate a
   known easy case from a known hard case. Then freeze it. Use the median of
   several runs where single runs are noisy.
2. Record the baseline and a passing run of the regression checks before any
   change.
3. Set the stop rule before starting: a target plus a minimum number of
   attempts, so one lucky early result cannot end the run. Never loosen it to
   declare success.
4. Each attempt makes one change tied to a named mechanism, measures it with
   the frozen script, and runs the regression checks. Keep it only if the
   metric moves past the noise and the checks pass. Otherwise revert it fully.
5. Log every attempt, kept or reverted, in a `decision.tsv` outside the tracked
   tree: `id, hypothesis, change, before, after, delta, checks, verdict, note`.
   Read it before the next attempt.
6. Correctness and simplicity outrank the number. Revert a gain that breaks
   behaviour.

## 6. Attack the premise

When two fixes built on the same assumption fail the same check, stop fixing.
Write the assumption down and test it directly before trying a third fix.

## Report

State the variants and baseline, the frozen checks and threshold, runs per
variant with spread, totals over all assigned runs, the verdict (better, worse
or inconclusive), and the `decision.tsv` path for a tuning loop.
