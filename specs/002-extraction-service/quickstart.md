# Quickstart: how to check this feature

From the root of the repository, in PowerShell, with Docker Desktop open.

1. **Tests**, free and without network:

   ```powershell
   docker compose up -d db
   uv run --project backend pytest backend/tests
   ```

2. **Start the service**: `docker compose up --build`. Then open `http://localhost:8080/docs`, which has the contract
   and lets you try it.

3. **Catalogue, without cost**: register, upload a Datasheet, add it to a collection, make both public and open
   `/api/v1/datasheets` in a private window, without logging in. Make it private and check that it disappears.

4. **Extraction with recorded answers**: the tests of `backend/tests/integration` do it from start to end.

5. **Real extraction (it costs money, needs approval)**: save a key in the settings, extract Geocodify and restart the
   service while it waits and when it ends.

6. **Another program**: create an access key and use `examples/extract.py`. It also extracts, so it costs the same.
