# A/B Test Plan — Iowa City Healthy Eats

Written and committed 30 November 2026, before any trials were run. (The course deadline for this plan was 9 November; it is late, and that is logged in the report.)

## Page and element
- **Page:** the home page.
- **Element:** the tagline that sits directly above the H1 (the "punch" line). Nothing else changes: same H1, same paragraph, same layout, same images, same footer.
- **Version A (current, `/`):** "Takeout, minus the regret."
- **Version B (`/home-b/`):** "20 healthy Iowa City spots, each with the order, price, and protein."
- Version B has a `noindex` tag and a canonical tag pointing to Version A, and it is not in `sitemap.xml`, so it does not compete with Version A in search.

## Hypothesis
Visitors shown Version B will say yes to using the guide more often than visitors shown Version A.

**Reasoning:** the tagline is the first line a visitor reads. Version A is a clever line that does not say what the site offers. Version B states the concrete value (how many spots, and what information each one has) right away, which should make the site's usefulness clearer to someone deciding where to eat.

**How this could be wrong:** the paragraph under the H1 already explains the value, so the tagline may make no difference.

## Method
- **Visitor:** an AI model (Anthropic API, model `claude-sonnet-5-5`), temperature 1.0, max 200 output tokens. Same model and settings for every trial.
- **Fresh conversation:** each trial is a separate API call with no memory of any earlier trial.
- **Page shown:** the full visible text of the page, extracted from the HTML (`ab-test/page-a.txt` and `ab-test/page-b.txt`). The two files differ in one line only, the tagline.
- **Assignment:** before any trials, Python's random number generator (seed 20261130) shuffled a list of 50 A's and 50 B's. The order is saved in `ab-test/assignments.csv` and trials run in that order.
- **Prompt (word for word in every trial; only the page text changes):**

  > You are a University of Iowa student who eats out most days and wants healthier options near campus. Read this web page. Would you click into one of this site's guides to decide where to eat? Answer yes or no, then give one sentence of reasoning.
  >
  > \<page\>[full page text]\</page\>

- **Script:** `ab-test/run_trials.py` runs every trial and saves every output.

## Primary outcome
The yes or no answer to the question in the prompt, read from the first word of the reply. Measured as the share of "yes" answers in each version. Replies that do not start with yes or no are recorded as "unclear," kept in the data, and counted as not-yes.

## Sample size and timing
100 trials in total (50 per version). All 100 will be run; no stopping early. Expected to finish 30 November 2026.

## Comparison
Compare the yes rate in A with the yes rate in B using a two-proportion z-test, with Fisher's exact test as a check (it handles yes rates near 0% or 100%).

**Counts as support for the hypothesis:** B's yes rate is higher than A's and p < 0.05. Any other result counts as no support and will be reported that way.
