# Follow-up A/B Test Plan (Test 2) — Iowa City Healthy Eats

Written and committed 30 November 2026, after Test 1 finished and before any Test 2 trials were run.

## Why there is a second test
Test 1 (see `ab-test-plan.md` and `ab-test/`) is the official, pre-planned test and its result stands: 50 of 50 visitors said yes in Version A and 50 of 50 said yes in Version B (Fisher's exact test p = 1.00). Every visitor gave the same answer, so the yes/no outcome hit a ceiling and could not detect any difference between the versions.

Test 2 changes the **measurement**, not the pages: it asks for a 1-to-7 rating, which can show smaller differences, and uses a less pre-sold persona (a student looking for food near campus, not specifically healthy food) who has other options open. Test 2 is reported as a follow-up, separately from Test 1.

## Page and element (same as Test 1)
- **Page:** the home page. **Element:** the tagline directly above the H1. Nothing else differs.
- **Version A (`/`):** "Takeout, minus the regret."
- **Version B (`/home-b/`):** "20 healthy Iowa City spots, each with the order, price, and protein."

## Hypothesis
Visitors shown Version B will give a higher average rating than visitors shown Version A, because B states the site's concrete value in its first line while A does not. This could be wrong: the paragraph under the H1 already explains the value, so the tagline may make no difference.

## Method
- **Visitor:** Anthropic API, model `claude-sonnet-5-5`, temperature 1.0, max 200 output tokens. Same for every trial.
- **Fresh conversation:** each trial is a separate API call with no memory of earlier trials.
- **Page shown:** the same page text files as Test 1 (`ab-test-2/page-a.txt`, `ab-test-2/page-b.txt`), which differ in the tagline only.
- **Assignment:** a new random order of 50 A's and 50 B's from Python's random number generator (seed 202611302), saved in `ab-test-2/assignments.csv` before any trials. Trials run in that order.
- **Prompt (word for word in every trial; only the page text changes):**

  > You are a University of Iowa student looking for somewhere to eat near campus. You found this page in a Google search, and you have other options open in other tabs. Read this web page. On a scale of 1 to 7, how likely are you to click into one of this site's guides to decide where to eat? 1 = definitely not, 4 = unsure, 7 = definitely. Be realistic. Reply with the number first, then one sentence of reasoning.
  >
  > \<page\>[full page text]\</page\>

- **Script:** `ab-test-2/run_trials_2.py`.

## Primary outcome
The 1-to-7 rating, read as the first digit from 1 to 7 in the reply. Replies with no rating are recorded as "unclear," kept in the data, and left out of the averages.

## Sample size and timing
100 trials (50 per version). All 100 will be run; no stopping early. Expected to finish 30 November 2026.

## Comparison
Compare the average rating in B with the average in A using Welch's t-test (primary), with a Mann-Whitney U test as a check, since ratings are ordered categories.

**Counts as support for the hypothesis:** B's average is higher than A's and Welch's t-test gives p < 0.05. Any other result counts as no support and will be reported that way.
