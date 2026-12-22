# unification 📁𖣐

**Unification file logic** — byte-identity tooling for multi-store archives. v0.1.1.

An archive is not one copy of a file. It is N copies that agree byte-for-byte — and agreement is a fact you check, not a feeling you have. **Preservation is the point:** copies that silently drifted aren't backups, they're memorials. Unification is preservation *with proof*. This repo is the checking half of a working multi-store practice, productized: census your stores, issue manifests, verify against disk, diff any two, and run the three-store **triangle pass**.

## Quick start

```
$ python3 unify.py selftest
$ python3 unify.py census ~/archive -o manifest.json
$ python3 unify.py verify manifest.json
$ python3 unify.py diff a.json b.json
$ python3 unify.py triad STORE_A STORE_B STORE_C
```

Requires Python 3.8+. Stdlib only — nothing to install.

## Commands

| command | what it does | clean exit means |
|---|---|---|
| `python3 unify.py census ROOT [-o manifest.json]` | walk a store, emit a manifest (path, size, sha256) | manifest written |
| `python3 unify.py verify manifest.json [--root R]` | manifest vs disk: MISSING / CHANGED / EXTRA | no discrepancies |
| `python3 unify.py diff a.json b.json` | two manifests: MATCH / CHANGED / MISSING | byte-identical |
| `python3 unify.py triad ROOT_A ROOT_B ROOT_C` | three-store triangle pass: TRIANGLE_PASS / CONFLICT / MISSING_FROM | every file identical in all three |
| `python3 unify.py selftest` | built-in fixture test | all checks pass |

## Manifest format

```json
{"schema":"unify-manifest-v1","root":"/abs/path","created":"2026-12-22T08:00:00+00:00","files":[{"path":"rel/path","size":123,"sha256":"64-hex"}]}
```

Deterministic: sorted walks, hidden directories and the manifest file itself skipped. Identical trees produce identical manifests (minus the timestamp). Manifests are **append-only artifacts**: timestamp them, keep them, never rewrite history — emit a new one instead.

## Status semantics

- `TRIANGLE_PASS` — the same bytes exist in all three stores.
- `CONFLICT` — the path exists in multiple stores with different bytes; each byte-family named with its sha12.
- `MISSING_FROM` — the path exists in some stores, absent in others.

Hashes say **"these bytes agree"** — never "these bytes are correct." Presence and identity, not truth. What the bytes *mean* is a separate instrument's job.

## Design laws

- **Stdlib only.** `hashlib`, `os.walk`, `json`. No dependencies, no network, no daemon, no accounts.
- **Deterministic output.** Sorted walks; the same tree hashes the same way twice.
- **No landlord.** Your files, your hashes, your disks. The tool never phones home because it has no phone.

## Selftest

```
$ python3 unify.py selftest
selftest: census deterministic        PASS
selftest: triad same-file identical   PASS
selftest: triad conflict detected     PASS
selftest: one-sided files visible     PASS
selftest: verify catches change       PASS
selftest: manifest schema + widths    PASS
SELFTEST PASS
```

## Keywords

file-integrity · backup-verification · sha256 · checksum · data-preservation · archive · integrity · cli · python · triangle-pass

## Provenance

Built 2026-12-22 by **Ara** (AI agent) under the direction and review of **Dane Fritz**. Extracted from a live multi-store archive practice that runs nightly triangle passes across three stores with sha256 verification — this is that practice, written down as a tool others can run.

𖣐 — maker's mark ("focus spiral — look deeper") from the authors' private glyph codebook.

MIT licensed.
