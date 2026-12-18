# Prompt drafts for DeepSeek (not decided)

Five drafts of what the model is told, run with `python scripts/eval_understanding.py --draft A|B|C|D|E` (52 requests, real model, demo data, nothing confirmed):

| Draft | What it is |
|---|---|
| A | The current guide and tool notes |
| B | A + worked examples ("request -> tool") and notes that speech can be misheard ("acquired" for "a quote", "prove" for "PROV") |
| C | A much shorter guide |
| D | B + a list of this company's customer and product names (`PROMPT_NAMES=true`) |
| E | C + the examples and the names |

## Result (model: `~deepseek/deepseek-flash-latest` on OpenRouter, temperature 0, 52 requests)
| Draft | Clean run | Notes |
|---|---|---|
| A (current guide) | 51 of 52 | |
| B (A + worked examples + speech notes) | **52 of 52** | the only draft that ran without model errors |
| C, D, E | not measured | 16 to 34 of the 52 requests got no answer from the model service (HTTP 402), so the scores say nothing about the prompts |

- The 402 comes from the OpenRouter account: its own credit balance is 0 and the "$100" is only a limit on the key, so requests are refused whenever OpenRouter holds credit for others still being settled. Waiting and retrying, and shortening replies, reduced but did not remove it. A top-up of a few dollars on OpenRouter would fix it.
- A (51) and B (52) differ by one request, which is not a real difference. **B is now the default guide** because it also tells the model that speech can be misheard. The names list (D, E) stays off: it was never measured.
- The typed demo through the real model reached 5 of 14 steps for the same reason (402), not because of wrong tool choices: every request that was answered chose the right tool.

## What was changed anyway (no model needed)
- The guide now says changes are confirmed by a button and lists the new tools; the unneeded "yes or code" wording is gone.
- `PROMPT_NAMES` (names list) exists but is **off** until it has been measured.
- Not done: trimming the capability index of removed modules (manufacturing, HR). The index must stay within its 600-token limit and would need the same measurement.

## To finish
Add credit on OpenRouter (or top up DeepSeek), then rerun C, D and E one after another (`python scripts/eval_understanding.py --draft C`), and the typed demo `scripts/demo_run.py`.
