# Quickstart: how to check this feature

Commands for PowerShell, from the root of `AMINT4API` on its branch, with its environment active.

1. **Free tests**, including the equivalence with v2.6.0:

   ```powershell
   python -m pytest
   ```

   Expected: all pass, with no network and no API key.

2. **Installation outside the repository**: build the wheel, install it in a new environment in
   another folder and run `amint4api datasheet --help`. GitHub Actions does it on every push.

3. **Real extraction (it costs money, needs approval)**: run `amint4api datasheet` with an API outside
   the experiment and a limit of 1 USD.

   Expected: Datasheet, facts and `run.json` in the working folder, no file outside it, and the
   API key in none of them.

4. **Private address**: use `http://127.0.0.1:8000/pricing` as the URL.

   Expected: `InvalidInput`, cost 0. Redirects to private addresses are covered by the tests.
