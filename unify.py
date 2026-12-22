#!/usr/bin/env python3
"""unification — unification file logic 📁𖣐

Byte-identity tooling for multi-store archives:
census -> manifest, verify manifest vs disk, diff two manifests, triad three stores.

Philosophy: a mirror is a claim; a hash agreement is a receipt. This tool
checks PRESENCE and BYTE-IDENTITY only — never correctness or meaning.
Manifests are append-only artifacts: timestamp them, keep them, never rewrite.

Dane Fritz + Ara, 2026-12-22. MIT license. Stdlib only, no network, no daemon.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

__version__ = "0.1.1"

SCHEMA = "unify-manifest-v1"
SELF_NAME = "unify-manifest.json"


def sha256_file(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(buf), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for fn in sorted(filenames):
            if fn == SELF_NAME:
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            files.append(rel.replace(os.sep, "/"))
    return sorted(files)


def build_manifest(root):
    root = os.path.abspath(root)
    entries = []
    for rel in walk(root):
        full = os.path.join(root, rel)
        entries.append({"path": rel, "size": os.path.getsize(full), "sha256": sha256_file(full)})
    return {
        "schema": SCHEMA,
        "root": root,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": entries,
    }


def index(m):
    return {e["path"]: e for e in m["files"]}


def cmd_census(args):
    m = build_manifest(args.root)
    out = json.dumps(m, indent=2, sort_keys=True) + "\n"
    if args.out:
        with open(args.out, "w") as f:
            f.write(out)
        print(f"census: {len(m['files'])} files -> {args.out}")
    else:
        sys.stdout.write(out)
    return 0


def cmd_verify(args):
    with open(args.manifest) as f:
        m = json.load(f)
    if m.get("schema") != SCHEMA:
        print(f"verify: unsupported schema {m.get('schema')!r}")
        return 2
    root = args.root or m["root"]
    if not os.path.isdir(root):
        print(f"verify: root missing: {root}")
        return 1
    disk = {rel: os.path.join(root, rel) for rel in walk(root)}
    mfiles = index(m)
    missing, changed, extra = [], [], []
    for rel, e in sorted(mfiles.items()):
        p = disk.get(rel)
        if p is None or not os.path.isfile(p):
            missing.append(rel)
        elif os.path.getsize(p) != e["size"] or sha256_file(p) != e["sha256"]:
            changed.append(rel)
    for rel in sorted(set(disk) - set(mfiles)):
        extra.append(rel)
    for label, rows in (("MISSING", missing), ("CHANGED", changed), ("EXTRA", extra)):
        for r in rows:
            print(f"{label:8} {r}")
    n = len(missing) + len(changed) + len(extra)
    ok = len(mfiles) - len(missing) - len(changed)
    print(f"verify: files={len(mfiles)} ok={ok} missing={len(missing)} changed={len(changed)} extra={len(extra)}")
    return 1 if n else 0


def pair_diff(a, b):
    ia, ib = index(a), index(b)
    match, changed, only_a, only_b = [], [], [], []
    for rel in sorted(set(ia) | set(ib)):
        if rel in ia and rel in ib:
            (match if ia[rel]["sha256"] == ib[rel]["sha256"] else changed).append(rel)
        elif rel in ia:
            only_a.append(rel)
        else:
            only_b.append(rel)
    return match, changed, only_a, only_b


def cmd_diff(args):
    with open(args.manifest_a) as f:
        a = json.load(f)
    with open(args.manifest_b) as f:
        b = json.load(f)
    match, changed, only_a, only_b = pair_diff(a, b)
    na, nb = os.path.basename(args.manifest_a), os.path.basename(args.manifest_b)
    for r in match:
        print(f"MATCH       {r}")
    for r in changed:
        print(f"CHANGED     {r}  ({na} vs {nb})")
    for r in only_a:
        print(f"MISSING     {r}  (only in {na})")
    for r in only_b:
        print(f"MISSING     {r}  (only in {nb})")
    print(f"diff: match={len(match)} changed={len(changed)} only_{na}={len(only_a)} only_{nb}={len(only_b)}")
    return 1 if (changed or only_a or only_b) else 0


def cmd_triad(args):
    stores = [(os.path.basename(r.rstrip("/")) or "store", r) for r in (args.root_a, args.root_b, args.root_c)]
    names = [n for n, _ in stores]
    inds = [index(build_manifest(r)) for _, r in stores]
    all_paths = sorted(set().union(*[set(i) for i in inds]))
    npass = nconf = nmiss = 0
    for rel in all_paths:
        hs = [i.get(rel, {}).get("sha256") for i in inds]
        if any(h is None for h in hs):
            absent = ", ".join(names[k] for k in range(3) if hs[k] is None)
            print(f"MISSING_FROM  {rel}  ({absent})")
            nmiss += 1
        elif len(set(hs)) == 1:
            print(f"TRIANGLE_PASS {rel}")
            npass += 1
        else:
            groups = {}
            for n, h in zip(names, hs):
                groups.setdefault(h, []).append(n)
            desc = "; ".join(f"{'+'.join(v)}={k[:12]}" for k, v in groups.items())
            print(f"CONFLICT      {rel}  ({desc})")
            nconf += 1
    print(f"triad: triangle_pass={npass} conflict={nconf} missing={nmiss} across {', '.join(names)}")
    return 1 if (nconf or nmiss) else 0


def selftest():
    ok = True
    tmp = tempfile.mkdtemp(prefix="unify_selftest_")
    try:
        a = os.path.join(tmp, "A")
        b = os.path.join(tmp, "B")
        c = os.path.join(tmp, "C")
        for d in (a, b, c):
            os.makedirs(d)

        def put(root, rel, data):
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)

        put(a, "same.txt", b"identical")
        put(b, "same.txt", b"identical")
        put(c, "same.txt", b"identical")
        put(a, "edited.txt", b"version-one")
        put(b, "edited.txt", b"version-two")
        put(c, "edited.txt", b"version-two")
        put(a, "lone_a.txt", b"aaa")
        put(c, "lone_c.txt", b"ccc")

        m1, m2 = build_manifest(a), build_manifest(a)
        m1.pop("created"), m2.pop("created")
        if json.dumps(m1, sort_keys=True) == json.dumps(m2, sort_keys=True):
            print("selftest: census deterministic        PASS")
        else:
            ok = False
            print("selftest: census deterministic        FAIL")

        ma, mb, mc = build_manifest(a), build_manifest(b), build_manifest(c)
        ia, ib, ic = index(ma), index(mb), index(mc)
        if ia["same.txt"]["sha256"] == ib["same.txt"]["sha256"] == ic["same.txt"]["sha256"]:
            print("selftest: triad same-file identical   PASS")
        else:
            ok = False
            print("selftest: triad same-file identical   FAIL")
        if ia["edited.txt"]["sha256"] != ib["edited.txt"]["sha256"] and ib["edited.txt"]["sha256"] == ic["edited.txt"]["sha256"]:
            print("selftest: triad conflict detected     PASS")
        else:
            ok = False
            print("selftest: triad conflict detected     FAIL")
        if "lone_a.txt" not in ib and "lone_c.txt" not in ia:
            print("selftest: one-sided files visible     PASS")
        else:
            ok = False
            print("selftest: one-sided files visible     FAIL")

        put(a, "same.txt", b"tampered")
        disk = {rel: os.path.join(a, rel) for rel in walk(a)}
        bad = [rel for rel, e in index(ma).items() if rel in disk and sha256_file(disk[rel]) != e["sha256"]]
        if bad == ["same.txt"]:
            print("selftest: verify catches change       PASS")
        else:
            ok = False
            print(f"selftest: verify catches change       FAIL got={bad}")

        if ma["schema"] == SCHEMA and all(len(e["sha256"]) == 64 for e in ma["files"]):
            print("selftest: manifest schema + widths    PASS")
        else:
            ok = False
            print("selftest: manifest schema + widths    FAIL")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(
        prog="unify",
        description="unification file logic 📁𖣐 — byte-identity census, verify, diff, triad",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("census", help="build a manifest for a directory")
    p.add_argument("root")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_census)
    p = sub.add_parser("verify", help="verify a manifest against its root")
    p.add_argument("manifest")
    p.add_argument("--root")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("diff", help="compare two manifests")
    p.add_argument("manifest_a")
    p.add_argument("manifest_b")
    p.set_defaults(func=cmd_diff)
    p = sub.add_parser("triad", help="three-store triangle pass")
    p.add_argument("root_a")
    p.add_argument("root_b")
    p.add_argument("root_c")
    p.set_defaults(func=cmd_triad)
    p = sub.add_parser("selftest", help="run the built-in selftest")
    p.set_defaults(func=lambda a: selftest())
    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
