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

## Measured with the real DeepSeek key (deepseek-flash, 52 requests per draft, 2026-12-18)
| Draft | Passed | Miss |
|---|---|---|
| A (old guide) | 52/52 | none |
| B (A + worked examples and notes on misheard speech; the default) | 52/52 | none |
| C | 51/52 | "Which customers owe us the most this month?" used write_report instead of the expected tool |
| D | 52/52 | none |
| E | 51/52 | "Ship order SO2612-0177" proposed close_order (shipping is not a voice action) |

A, B and D are tied, and one request is not a real difference between C or E and the rest. B stays the default because it is the one written for misheard speech. Cost: about $0.02 per draft (cached prompts), $2.00 balance down to $1.82 after all five and both demos.
Demos with the real model: typed 14/14, by voice in Chrome 14/14 (Whisper heard "Pune" as "pun"; the customer was still created).
The request now carries about 21,000 tokens (was about 12,000) because there are more tools.

## Hard-case run (2026-12-19, budget $0.20; the spend guard stopped at an estimated $0.165)
12 single-call cases (5 follow-up steps, 7 ordering/refusal/navigation), one run each, real model, nothing confirmed. scripts/eval_hard.py. Drafts: B = current default, H = adds a "reply like a colleague" block, S = adds rules for multi-step requests and a stricter follow-up text, C = a compact guide.

| Draft | Passed | Tokens sent (12 cases) | Misses |
|---|---|---|---|
| B (default) | 11 of 12 | 127,616 | case 7 |
| H (human tone) | 10 of 12 | 128,420 | case 7; case 9 wrote a summary instead of a customer look-up (a fair alternative) |
| S (step rules) | 11 of 12 | 160,107 | case 7 |
| C (compact) | 10 of 12 | 117,774 | case 7; case 12 was a network error (RemoteProtocolError), not a wrong answer |

Case 7, "Validate quote X and then add a note", failed in all four: the model validates first, although validated quotes cannot take a note. Draft S says in words to do the note first and still did not change it. This needs a code check (a rule table), not more prompt text.
Nothing beat the default. S costs about 25 percent more tokens for no gain; C saves about 8 percent but the 12 cases cannot tell it apart from B. Tone (H) is not measured by these cases. One run per case, so a one-case difference is not a real difference. B stays the default.
