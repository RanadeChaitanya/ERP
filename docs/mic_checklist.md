# Manual microphone checklist (Chrome)

Start with `scripts/run_dev.py`, open http://localhost:8000 and sign in as a demo user. Chrome sends the audio to Google to turn it into text.

| # | Do | Expect |
|---|----|--------|
| 1 | Hold "Hold to talk", ask "which invoices are overdue", release | Listening state shows, interim text appears, one request is sent |
| 2 | Keyboard only: Tab to the button, hold Space, speak, release | Same as 1 |
| 3 | Deny the microphone permission, press the button | A clear message; typing still works |
| 4 | Press and say nothing for 8 s | "I did not hear anything", nothing sent |
| 5 | Tick Hands-free, ask two requests in a row | It listens again after each reply, and does not hear its own reply |
| 6 | Say "stop listening" | Hands-free unticks |
| 7 | Tick Mute, ask something | No sound |
| 8 | Ask a long list ("overdue invoices") | Only a short summary is read aloud |
| 9 | With a TV or second voice nearby, try 5 | Note what gets sent |

Also try: ask for a draft order and answer "yes", "no", a mumble and silence; then say "undo that".
