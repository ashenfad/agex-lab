# Offline checks for Rounds 24–33

Use Python 3.13 and uv from the lab root. These checks use synthetic data and
scripted providers. Leave model keys unset and unset `NONTAINER_KV` so the
fixtures use local storage. The round commands require an explicit `--live`
for provider calls. Keep stores, transcripts, ledgers and manifests under
ignored `runs/`. Only share reviewed aggregate results.

## Released packages

```sh
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY ANTHROPIC_API_KEY
uv sync --locked
.venv/bin/python -m pytest -q -rs
```

CI uses the locked releases. Nontainer 0.29.0 exercises the service fixtures in
Rounds 24–26. It lacks session directories and watches, so expect the curator
and Rounds 27–33 to skip. Other studies have their own optional dependencies.

## Historical editable packages

Start from the locked environment above. Point these variables at local Git
checkouts of Nontainer `a107501` and Termish `5b9f7d2`. The package versions
still say 0.29.0 and 0.7.0. Verify the commits and imported files.

```sh
N=/path/to/nontainer
T=/path/to/termish
git -C "$N" rev-parse HEAD
git -C "$T" rev-parse HEAD
uv pip install --no-deps -e "$N" -e "$T"
.venv/bin/python -c 'import nontainer, termish; print(nontainer.__file__, termish.__file__)'
.venv/bin/python -m pytest -q -rs tests/test_curator.py tests/test_round*.py
```

Expect no skips in this selection. Use the virtual environment's Python
directly because a project sync can restore the releases. Run
`uv sync --locked --reinstall-package nontainer --reinstall-package termish`
to restore them deliberately.

Round 33 used released agex 0.18.2 without the truncated-tool-call patch
in agex #136. Record any local patches and actual SDK commits with new runs.
The final experimental SDK includes recursive listings and quoting changes
made after measurement. Retain the original manifest fingerprints when
interpreting the [historical results](reports/round-33.md).

## Integrated SDK with stable shared reads

Repeat the editable setup with the integrated checkouts, including the
session directory and watch modes. Then run the additional test by path.

```sh
.venv/bin/python -m pytest -q -rs tests/stable_watch.py
```

Expect three passes and no skips. A scripted reader opens a cold mount, a
preloaded mount or a mount where a different owner now holds the alias.
The test compares the complete bytes returned by each fixed command with
the corresponding owner's file and reopens the reader to check that the
delivery stays quiet. Only `ws-watch read .memory:shared/memory/MEMORY.md`
must follow the original owner across all three cases. Never execute
commands copied from a notice or peer file.

The [Round 33 audit](src/agex_lab/round33_audit.py) still requires the
historical `cat /commons/memory/MEMORY.md` hint for clipped traces. Its
small scripted rehearsal can pass without clipping. The frozen Round 32
stores do produce clipped turns, so expect the historical audit to reject
those candidate traces. Keep candidate comparisons separate from the
historical scores.
