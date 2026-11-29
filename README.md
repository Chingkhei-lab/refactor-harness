# Recorded-run demo

Static, read-only rendering of the 20 committed evaluation records. It has no
backend, no database connection, no model call, and no endpoint that applies a patch
or runs code. The compose service serves this directory with Python's
`http.server`.

Regenerate `data.js` after changing the committed JSONL:

```sh
python scripts/build_demo.py
```

The page uses a strict Content-Security-Policy, local CSS/JS only, and DOM
`textContent` for every row. It is a demo of the record, not a live review screen;
the real approval UI is `src/engine/review_ui.py` and is loopback-only.
