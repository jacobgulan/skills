# Local verification

Run `python3 -B scripts/test_worker.py` in this skill folder under Linux or WSL. The suite uses stand-in CLIs and temporary folders. It checks limits, fallback behavior, private traces, process cleanup through `guardian.py`, writer isolation, panel labels and the Astra writing exception. Keep all three Python scripts together.

Keep `roles.json` and `scripts/worker.py` together when updating. The tests cover all five review tiers, missing roles and compatibility with earlier review logs.

Run `python3 scripts/worker.py doctor` to check the installed clients. Account access, model availability and real sandbox behavior require verification in your environment. Keep run records private.
