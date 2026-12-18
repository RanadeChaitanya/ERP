# Prompt drafts for DeepSeek (not decided)

Five drafts of what the model is told, run with `python scripts/eval_understanding.py --draft A|B|C|D|E` (52 requests, real model, demo data, nothing confirmed):

| Draft | What it is |
|---|---|
| A | The current guide and tool notes |
| B | A + worked examples ("request -> tool") and notes that speech can be misheard ("acquired" for "a quote", "prove" for "PROV") |
| C | A much shorter guide |
| D | B + a list of this company's customer and product names (`PROMPT_NAMES=true`) |
| E | C + the examples and the names |

## Result: no valid comparison yet
- First run (five at once): A 38, B 40, C 36, D 41, E 39 of 52. In every draft 10 to 13 requests failed because the model service stopped answering, and which ones differ per draft, so these numbers cannot be compared.
- Second run (one after another): 17 or 18 of 52 in every draft, all the rest failed the same way. The DeepSeek account answered **402 Insufficient Balance**, so nothing more can be measured until it is topped up.
- Of the requests the model did answer in the first run, nearly all picked the right tool (A 38 of 39, B 40 of 41, C 36 of 39, D 41 of 42, E 39 of 40). That is not enough to prefer any draft.

## What was changed anyway (no model needed)
- The guide now says changes are confirmed by a button and lists the new tools; the unneeded "yes or code" wording is gone.
- `PROMPT_NAMES` (names list) exists but is **off** until it has been measured.
- Not done: trimming the capability index of removed modules (manufacturing, HR). The index must stay within its 600-token limit and would need the same measurement.

## To finish
Top up the DeepSeek balance, then run the five drafts one after another (about 4 minutes each, never in parallel), pick the best on the same requests, and apply it to `app/orchestrator/guide.py`.
