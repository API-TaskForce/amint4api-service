# Research: Standalone Pipeline

Checked on 2026-12-30 on a temporary copy of tag `v2.6.0`. Its 88 tests pass on Linux.

## R1. Files outside the package

- **Finding**: the installed package does not work. It looks for the prompts in
  `<python>/lib/python3.13/prompts` and fails with `FileNotFoundError`.
- **Decision**: move `prompts/` and `schemas/` into `src/amint4api/` with `git mv` and declare them as
  package data. A test compares their hashes with those of `v2.6.0`.
- **Alternative**: keep them in the root and copy them when building. Rejected: the code would need
  two search paths, and the tests would only use one.

## R2. Wrong Git commit in the record

- **Finding**: installed inside another repository, the pipeline records the commit of that other
  repository as its own.
- **Decision**: record Git data only when the code runs from its own source checkout. Always record
  the package version and the base version (`2.6.0`).

## R3. Stopping an extraction

- **Finding**: the stages catch every `Exception` of a call and go on. A limit raised as a normal
  exception is swallowed: the page is kept as unclassified and the extraction continues.
- **Decision**: the internal stop signal derives from `BaseException`, so the stages do not catch it.
  `extract_datasheet()` turns it into a normal error (`LimitReached`, `Cancelled`).
- **Consequence**: up to 24 requests can be in progress in stage S4 (3 extractors with 8 threads).
  They finish and their cost is recorded, so the real cost can pass the limit.
- **Alternative**: check only between stages. Rejected: one stage can make tens of calls.

## R4. Failed calls

- **Finding**: if a call fails in S1, S3 or S4, v2.6.0 goes on without that page. The Datasheet can be
  valid and incomplete, and nothing in it says so. With an invalid key, every call fails this way.
- **Decision**: do not change the behaviour. The result lists the failed calls and is marked
  `incomplete`. Before starting, a free request to the provider checks the key and the model.
- A page that answers 404 or 410 is listed, but does not make the result `incomplete`: it does not
  exist. In the recording of Geocodify, the discovery found one.

## R5. API key per extraction

- **Finding**: the key is read from an environment variable, shared by the whole process.
- **Decision**: the key is a parameter, with the variable as default. It lives only in `control` and
  is never written.
- **Changed during the implementation**: `control` travels next to the model settings, outside the
  recorded fields. The five modules that call the model do not change, and the tests of v2.6.0 neither.

## R6. Equivalence with v2.6.0

- **Decision**: a test tool replaces, from outside, the model client, the page download and the
  browser. It records them once with the unmodified v2.6.0 and replays them on any version.
- Each response is stored under the hash of the complete request and its order among identical
  requests. Identical requests exist: the three discovery passes and the three candidates. Both run
  one after another, so their order is fixed.
- A request that is not in the recording makes the test fail. This proves "the same requests".
- The date is fixed. Files are compared except times, durations and the order of the call list.
- **Cases**: one synthetic case, free, that covers repairs, corrections and failed calls, and one real
  case, Geocodify, the cheapest API of the evaluation (0.24 USD with discovery).
- **Alternative**: reuse the existing runs. Rejected: they keep token counts and parsed results, not
  the complete responses.

## R7. Private addresses

- **Finding**: v2.6.0 visits the URL given, the sitemaps named in `robots.txt` (on any host), every
  redirect and every resource loaded by the browser.
- **Decision**: a small proxy inside the process, used by the download and by the browser. It resolves
  the name, refuses any address that is not public and connects to the address it checked.
  Chromium skips proxies for `localhost` by default, so that exception is disabled.
- **Found during the implementation**: a `robots.txt` could also name a sitemap in `file://` or `ftp://`,
  and the download of v2.6.0 would open it. Only http and https are accepted now.
- The proxy is on in `extract_datasheet()` and off in the commands of the experiment.
- **Alternative**: rules in the Docker network. Useful as a second barrier, but it would not protect
  someone who uses the package alone.

## R8. Official domain

- **Decision**: `tldextract` with its bundled list, without network access and with private suffixes.
- **Checked**: it gives the experiment's domain for the 17 development APIs, `myapi.github.io` for
  GitHub Pages and `example.co.uk` for that suffix. For the 4 evaluation APIs, added after the tag,
  the domain is the same by a simpler comparison; the test will cover the 21.
- IP addresses, `localhost` and bare suffixes give no domain and are invalid input.

## R9. Dependency versions

- **Finding**: v2.6.0 only sets minimum versions. A new version of the HTML cleaner can change the
  text that the model reads.
- **Decision**: `constraints.txt` with the versions of the development environment: anthropic 2.18.0,
  beautifulsoup4 4.15.0, soupsieve 4.1.4, markdownify 1.2.4, playwright 1.66.0, jsonschema 4.26.0,
  pyyaml 6.0.4 and python-dotenv 1.2.4. Playwright also fixes the Chromium version.

## R10. Version number

- **Decision**: `2.6.1`, with `base_version = "2.6.0"`. Versions 2.7.0 and 2.8.0.dev0 are other
  branches with changes in behaviour.
