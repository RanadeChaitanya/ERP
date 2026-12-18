# Prompt work plan (budget: $0.20 of DeepSeek, written 2026-12-19)

Goal: find the prompt that makes the model behave best on multi-step and ambiguous requests, and make the replies sound human, without spending more than $0.20.

## What a call costs (measured from the panel log)
- One model call with the normal context: about 8,500 to 11,000 tokens in, about $0.0026 to $0.003 when the start of the prompt is not cached; less when it is.
- So $0.20 is about 65 calls, and I plan to use at most $0.17 of it. The other $0.03 stays as a reserve.
- Nothing is spent until you say go. Steps 1 to 6 below cost nothing.

## What the prompt can and cannot change
- Previews, "Done" messages and refusals are written by our code, not the model. Making those friendlier costs no tokens: I just rewrite the templates.
- The model writes only: clarifying questions, summaries and reports, and which tool to call with what. That is where prompt changes show up.

## To-do list

### A. Free work first (no tokens)
1. Read the current prompt end to end (guide, worked examples, speech notes, the follow-up text) and list every rule that is vague, repeated or contradicts another.
2. Count tokens per part and cut anything that never changes a decision. Fewer tokens is also a cheaper test.
3. Build the hard test set: 30 cases on paper, each with the tool(s) it should produce and the order. Mix: multi-step (note before validate, quote to order), things that must be refused, "that quote" and "it" cases, misheard names, two similar customers, a request that needs a question back, and screen navigation. The old 52 pass at 52 of 52, so they cannot show an improvement: they are the ceiling.
4. Mark which of the 30 are "hard" (my guess: the 12 where a mistake is most likely). Only those get run on the real model.
5. Add a spend guard to the eval script: it reads the cost from each reply, keeps a running total, and stops by itself at $0.17.
6. Write the three candidate prompts (below) and check them with the fake model for format only, so no run is wasted on a typo.

### B. Spending schedule (real model)
7. Baseline: the current prompt on the 12 hard cases, one run each: about $0.04.
8. Draft H (human): same rules, but model-written text told to sound like a colleague (one short sentence, no lists, name the record in plain words, say what it did and what is next). 12 cases: about $0.04.
9. Draft S (steps): adds a short rule block for multi-step requests (do only the steps asked, in the order a rule table allows, refer to made records as "that quote/order/invoice", never reuse a number, say plainly which step is screen-only). 12 cases: about $0.04.
10. Draft C (compact): the shortest version that keeps the same rules, to see if fewer tokens loses anything. 12 cases: about $0.03.
11. Pick the best by cases passed, then by tokens, then by tone. No changing the scoring after seeing results; if I must, I report both numbers.
12. Confirm the winner on the 8 cases where any draft disagreed with another: about $0.025. This is the check that it was not luck.
13. Stop. Running total should be about $0.165. The reserve covers one retry of a broken run.

### C. After the tests (free)
14. Put the winner in as the default, record the numbers in docs/prompt_drafts.md, and commit.
15. Rewrite the preview, "done" and refusal texts in plainer words (code only, with tests that the words still carry the numbers and names).
16. Pick the speech voice: try Kokoro against Piper by ear, locally, free. Needs your OK for the download (about 300 MB).
17. Beep when the whole list is done, then go back to context building.

## Expected gains (my guesses, not measured)
- Behaviour on multi-step requests: fewer wrong or extra steps. Most of the big ones are already fixed in code and in the follow-up wording; I expect a small further gain, maybe one or two of the 12 hard cases.
- Tone: replies read like a person. This is the surest gain, and most of it comes from the code templates, free.
- Cost and speed: a shorter prompt saves tokens on every call, and a stable start keeps DeepSeek's cache working. A saving of 10 to 20 percent is plausible; I will report the real figure.
- What it will not fix: mishearings (that is the speech model), the model not knowing which record is on your screen (that is context), and slowness from the model itself.

## Honest limits
- 12 hard cases with one run each is a small sample: a one-case gap is not a real difference. I will say so in the results.
- The model is not perfectly repeatable, so a case might pass or fail on another day.
