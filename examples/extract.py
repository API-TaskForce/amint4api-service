"""Gets the Datasheet of an API from another program, with an access key. It only needs Python 3.

It uses only what the contract says (specs/002-extraction-service/contracts/openapi.yaml). An extraction costs
money: who pays is the account of the access key.

    A4A_ACCESS_KEY=a4a_... python examples/extract.py "Geocodify" https://geocodify.com/pricing > geocodify.yaml
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

SERVICE = os.environ.get("A4A_URL", "http://localhost:8080") + "/api/v1"
WAIT = float(os.environ.get("A4A_WAIT", "10"))  # seconds between two questions


def call(method, path, body=None):
    request = urllib.request.Request(
        SERVICE + path,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['A4A_ACCESS_KEY']}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        problem = json.load(error)
        sys.exit(f"{problem['code']}: {problem.get('detail', '')}")


def main(name, url):
    extraction = json.loads(call("POST", "/extractions", {"name": name, "url": url}))
    while extraction["state"] in ("waiting", "running"):
        print(f"{extraction['state']} {extraction['stage'] or ''} {extraction['costUsd']:.2f} USD", file=sys.stderr)
        time.sleep(WAIT)
        extraction = json.loads(call("GET", f"/extractions/{extraction['id']}"))
    if extraction["state"] != "completed":
        sys.exit(f"{extraction['state']}: {(extraction['error'] or {}).get('message', '')}")
    version = f"/datasheets/{extraction['datasheetId']}/versions/{extraction['version']}"
    sys.stdout.buffer.write(call("GET", version + "/yaml"))


if __name__ == "__main__":
    if len(sys.argv) != 3 or "A4A_ACCESS_KEY" not in os.environ:
        sys.exit(__doc__)
    main(*sys.argv[1:])
