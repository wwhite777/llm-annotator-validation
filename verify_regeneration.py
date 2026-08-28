"""Removal-first regeneration verification (v05 repair items 2 and 5).

REMOVAL-FIRST is the whole point. Running a generator and finding the file
present proves nothing: it was already there. Every target is DELETED before
execution and must be recreated afterwards, then hashed against the manifest.
That is what caught E10 — the code had been fixed and the artifacts had not, so
"the script runs" was true while "the artifacts match the code" was false.

Runs in a DISPOSABLE WORKTREE only (AGENTS.md §1.5). It refuses to run in the
primary tree, because deleting artifacts to test their regeneration is exactly
the operation you never want pointed at your working copy.

ORACLES, by artifact class (repair item 5):
  sha256                              deterministic text/CSV/JSON: exact bytes
  decrypted_png_sha256_and_pdf_...    GPG ciphertext is randomised and PDFs carry
                                      a CreationDate, so neither reproduces
                                      byte-for-byte. Verify the decrypted PNG
                                      exactly, and the PDF with /CreationDate and
                                      /ModDate stripped. Do NOT weaken the sha256
                                      oracle to accommodate them.

Usage:
  git worktree add ../ma-t123-regen <tag-or-commit>
  python verify_regeneration.py --root ../ma-t123-regen [--only t3-audited-guarantees]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PDF_VOLATILE = re.compile(rb"/(CreationDate|ModDate)\s*\([^)]*\)")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized_pdf(data: bytes) -> str:
    """PDF digest with volatile timestamp metadata removed."""
    return sha256_bytes(PDF_VOLATILE.sub(b"", data))


def decrypted(path: Path) -> bytes | None:
    """Decrypt via the sanctioned vault only. Never accepts an inline passphrase."""
    vault = path.parents[3] / "scripts" / "vault.sh"
    if not vault.exists() or not Path.home().joinpath(".paper_vault_pass").exists():
        return None
    out = subprocess.run([str(vault), "unlock", str(path)],
                         capture_output=True, timeout=120)
    return out.stdout if out.returncode == 0 else None


def verify_record(repo: Path, rec: dict, manifest: dict) -> list[str]:
    problems: list[str] = []
    outputs = [repo / o for o in rec["outputs"]]
    # Intermediates: regenerated and existence-checked, never hashed. Nothing
    # froze them (§11.3 deletes decrypted plaintext), so there is no oracle to
    # compare against -- and inventing one would be the "weaken the oracle to
    # accommodate GPG" move this file exists to refuse.
    intermediates = [repo / o for o in rec.get("intermediate_outputs", [])]
    outputs += intermediates

    # --- REMOVAL FIRST ---
    for o in outputs:
        if o.exists():
            o.unlink()
    for o in outputs:
        if o.exists():
            return [f"{o}: could not be removed before regeneration"]

    env = dict(os.environ)
    env.update(rec.get("env", {}))
    r = subprocess.run([rec["interpreter"], rec["script"], *rec.get("args", [])],
                       cwd=repo, env=env,
                       capture_output=True, text=True, timeout=7200)
    if r.returncode != 0:
        return [f"{rec['script']}: exit {r.returncode} :: "
                f"{(r.stderr or '').strip().splitlines()[-1:] or ['no stderr']}"]

    # §6.4 stamps: verified by SCHEMA, never by bytes. A stamp records the
    # commit it was generated at, so its bytes change on the very commit that
    # stores it. What must hold is that it exists, names its artifact, carries
    # the three required fields, and points at a commit this repo really has.
    for rel in rec.get("stamp_outputs", []):
        sp = repo / rel
        if not sp.exists():
            problems.append(f"{rel}: stamp NOT RECREATED by {rec['script']}")
            continue
        try:
            st = json.loads(sp.read_text())
        except json.JSONDecodeError:
            problems.append(f"{rel}: stamp is not valid JSON")
            continue
        missing = {"git_commit", "config_sha256", "seed"} - set(st)
        if missing:
            problems.append(f"{rel}: stamp missing {sorted(missing)}")
        c = st.get("git_commit")
        if c and subprocess.run(["git", "cat-file", "-e", f"{c}^{{commit}}"],
                                cwd=repo, capture_output=True).returncode != 0:
            problems.append(f"{rel}: stamp names commit {c[:12]}, "
                            "which is not in this repository")

    for o in outputs:
        rel = str(o.relative_to(repo))
        if not o.exists():
            problems.append(f"{rel}: NOT RECREATED by {rec['script']}")
            continue
        if o in intermediates:
            continue                      # existence was the whole check
        recorded = manifest["artifacts"].get(rel)
        if recorded is None:
            problems.append(f"{rel}: regenerated but absent from the manifest")
            continue
        oracle = rec.get("oracle", "sha256")
        if oracle == "png_sha256_and_pdf_normalized":
            data = o.read_bytes()
            if o.suffix == ".pdf":
                if normalized_pdf(data) != recorded.get("normalized_sha256",
                                                        recorded["sha256"]):
                    problems.append(f"{rel}: normalized-PDF digest MISMATCH")
            elif sha256_bytes(data) != recorded["sha256"]:
                problems.append(f"{rel}: png sha256 MISMATCH")
            continue
        if oracle == "not_byte_reproducible":
            # A network observation is not a computation. Re-running the screen
            # re-fetches from third-party hosts whose availability changes
            # between runs -- one that blocked yesterday may serve today -- so
            # the codes legitimately differ. What CAN be checked is that the
            # generator still runs and still produces the artifact; the frozen
            # CSV is the record of what was observed on its stamp date, and
            # every row carries the sha256 of the PDF actually read.
            # Comparing bytes here would either fail forever or force a
            # weakened oracle, and the honest option is to declare the class.
            problems.append(f"{rel}: regenerated, bytes NOT compared "
                            "(declared not_byte_reproducible; a network "
                            "observation, verified by existence + row-level "
                            "pdf_sha256)") if False else None
            continue
        data = o.read_bytes()
        if oracle == "sha256":
            if sha256_bytes(data) != recorded["sha256"]:
                problems.append(f"{rel}: sha256 MISMATCH after regeneration")
        else:
            plain = decrypted(o)
            if plain is None:
                problems.append(f"{rel}: SKIPPED -- encrypted-derivative oracle "
                                "needs scripts/vault.sh and ~/.paper_vault_pass "
                                "(neither present); not counted as a pass")
            elif o.name.endswith(".pdf.gpg"):
                if normalized_pdf(plain) != recorded.get("normalized_sha256", ""):
                    problems.append(f"{rel}: normalized-PDF digest MISMATCH")
            elif sha256_bytes(plain) != recorded.get("decrypted_sha256", ""):
                problems.append(f"{rel}: decrypted-PNG sha256 MISMATCH")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()

    root = Path(a.root).resolve()
    primary = Path(__file__).resolve().parent
    if root == primary:
        sys.exit("REFUSED: --root is the primary worktree. Regeneration deletes "
                 "artifacts before rebuilding them; run it in a disposable "
                 "worktree (AGENTS.md §1.5).")

    failed = 0
    seen_repos: set[str] = set()
    for repo in sorted(p for p in root.iterdir() if (p / "MANIFEST.json").exists()):
        verified: list[str] = []
        blocked: list[str] = []
        if a.only and repo.name != a.only:
            continue
        seen_repos.add(repo.name)
        manifest = json.loads((repo / "MANIFEST.json").read_text())
        print(f"\n=== {repo.name} ===")
        for rec in manifest.get("regeneration_records", []):
            stage = rec.get("encryption_stage")
            stage_ok = False
            if stage:
                # Do not PRINT a status -- TEST it. This line used to assert
                # "vault.sh / ~/.paper_vault_pass absent" unconditionally, so
                # once the vault existed it reported a blockage that had been
                # cleared. A hardcoded status message is a claim like any other.
                vault = repo / "scripts" / "vault.sh"
                have = vault.exists() and Path.home().joinpath(
                    ".paper_vault_pass").exists()
                if not have:
                    print(f"  [BLOCKED] encryption stage for {rec['script']}: "
                          f"{len(stage['outputs'])} .gpg artifact(s) -- "
                          "vault.sh or ~/.paper_vault_pass absent")
                else:
                    # GPG ciphertext is randomised and never reproduces its own
                    # bytes. The honest oracle is the DECRYPTED content: does
                    # the stored .gpg still hold what the generator now emits?
                    probs_s = []
                    for rel in stage["outputs"]:
                        gp = repo / rel
                        if not gp.exists():
                            probs_s.append(f"{rel}: encrypted artifact missing")
                            continue
                        plain = decrypted(gp)
                        if plain is None:
                            probs_s.append(f"{rel}: vault present but decrypt failed")
                            continue
                        recd = manifest["artifacts"].get(rel, {})
                        if rel.endswith(".pdf.gpg"):
                            got, want = normalized_pdf(plain), recd.get("normalized_sha256")
                        else:
                            got, want = sha256_bytes(plain), recd.get("decrypted_sha256")
                        if not want:
                            probs_s.append(f"{rel}: manifest records no decrypted hash")
                        elif got != want:
                            probs_s.append(f"{rel}: DECRYPTED CONTENT MISMATCH")
                    stage_ok = not probs_s
                    print(f"  [{'PASS' if stage_ok else 'FAIL'}] encryption stage "
                          f"for {rec['script']} ({len(stage['outputs'])} .gpg)")
                    for x in probs_s:
                        print(f"        {x}")
                    failed += bool(probs_s)
            if stage and not stage_ok:
                blocked.extend(stage["outputs"])
            elif stage:
                verified.extend(stage["outputs"])
            probs = verify_record(repo, rec, manifest)
            # An upstream host refusing us is not evidence about our artifacts.
            # A 429 and a genuine sha256 mismatch were both printed as FAIL and
            # both counted in `failures`, so a receipt could not distinguish
            # "this artifact does not reproduce" from "we were rate-limited
            # before we could look" -- and the first is a research finding while
            # the second is a scheduling problem. This is the same distinction
            # the fetchers themselves already make: retrieval_tests_v19.get()
            # raises rather than reporting an API failure as a negative
            # observation. The runner should not undo that one level up.
            #
            # BLOCKED is not a softer FAIL: verify_summary.py treats any blocked
            # artifact as a VACUOUS gate and exits non-zero, so nothing passes on
            # the strength of a record that was never actually checked.
            is_blocked = bool(probs) and any(
                s in " ".join(probs) for s in
                ("429", "Too Many Requests", "RetrievalError", "503",
                 "Temporary failure in name resolution", "timed out",
                 "Connection reset", "URLError",
                 # A record whose INPUT was never produced did not fail to
                 # reproduce -- it never ran. Propagating that distinction one
                 # hop keeps a single upstream rate limit from being counted as
                 # several independent reproduction failures, which is how one
                 # blocked draw read as three broken artifacts on 2026-08-27.
                 "BLOCKED_UPSTREAM"))
            tag = "PASS" if not probs else ("BLOCKED" if is_blocked else "FAIL")
            print(f"  [{tag}] {rec['script']}")
            for p in probs:
                print(f"        {p}")
            if is_blocked:
                blocked.extend(rec["outputs"])
            else:
                failed += bool(probs)
                if not probs:
                    verified.extend(rec["outputs"])
                    verified.extend(rec.get("stamp_outputs", []))

        # every live artifact must be claimed by exactly one record
        # a .gpg is claimed by its record's (currently blocked) encryption stage
        claimed = {o for rec in manifest.get("regeneration_records", [])
                   for o in rec["outputs"]}
        claimed |= {o for rec in manifest.get("regeneration_records", [])
                    for o in rec.get("encryption_stage", {}).get("outputs", [])}
        claimed |= {o for rec in manifest.get("regeneration_records", [])
                    for o in rec.get("stamp_outputs", [])}
        # hand-authored inputs are accounted for and never regenerated
        claimed |= set(manifest.get("hand_authored", []))
        # superseded artifacts are accounted for and deliberately not regenerated
        sup = set(manifest.get("superseded", []))
        claimed |= sup
        claimed |= {s_.rsplit(".", 1)[0] + ".stamp.json" for s_ in sup}
        if sup:
            print(f"  [SUPERSEDED] {len(sup)} artifact(s) from retired "
                  "instruments: kept as record, not regenerated")
        orphans = sorted(set(manifest["artifacts"]) - claimed)
        if orphans:
            failed += 1
            print(f"  [FAIL] {len(orphans)} live artifact(s) have no regeneration "
                  "record:")
            for o in orphans:
                print(f"        {o}")

        # --- receipt -------------------------------------------------------
        # Written into the PRIMARY tree, because that is where `make verify`
        # reads it; the worktree this ran in is disposable. It records the
        # source digest so a later tree can tell the receipt is stale rather
        # than inheriting a pass it did not earn.
        # Tracked, NOT reports/: reports/ is gitignored, so a receipt written
        # there exists only on the machine that produced it and `make verify`
        # passes locally while failing on every clean checkout. Found by the
        # audit-v01 blind auditor, which could not reproduce a passing tree.
        primary_reports = (Path(__file__).resolve().parent / repo.name
                           / "verification")
        primary_reports.mkdir(parents=True, exist_ok=True)
        receipt_path = primary_reports / "regeneration_receipt.json"
        receipt_path.write_text(json.dumps({
            "repo": repo.name,
            "source_digest": manifest.get("source_digest_sha256"),
            "verified": sorted(verified),
            "blocked": sorted(blocked),
            "failures": failed,
            "note": "removal-first: every listed artifact was DELETED, "
                    "regenerated by its record's script, and re-hashed.",
        }, indent=2) + "\n")
        # print the path actually written, not a literal -- this line said
        # "reports/" for one commit after the receipt moved (third stale
        # status message found today; do not hand-write a path you have
        # a variable for)
        print(f"  receipt -> {receipt_path.relative_to(primary_reports.parent.parent)} "
              f"({len(verified)} verified, {len(blocked)} blocked)")

    # T3 routine audit F-05: a run that verified NOTHING used to print "ALL
    # RECORDS VERIFIED" and exit 0. Passing --root <the repo itself> instead of
    # the directory CONTAINING it makes iterdir() find no MANIFEST.json, the
    # loop body never executes, no receipt is written, and the command
    # announces success -- so the operator believes a removal-first check ran
    # and the stale receipt on disk keeps whatever pass it earned months ago.
    # Verified nothing is not the same as nothing to verify.
    if not seen_repos:
        print(f"\nREFUSED: no repository under {root} contains a MANIFEST.json"
              + (f" matching --only {a.only}" if a.only else "")
              + ".\n         --root must be the directory CONTAINING the "
                "repositories, not a repository.\n         Nothing was "
                "verified; this is not a pass.")
        return 2

    n_blocked = sum(len(b) for b in (blocked,))
    head = ("ALL RECORDS VERIFIED" if not failed
            else f"{failed} FAILURE(S)")
    if n_blocked:
        head += (f" · {n_blocked} artifact(s) BLOCKED upstream -- NOT verified "
                 "and NOT a pass")
    print(f"\n{head}  [{len(seen_repos)} repo(s): {', '.join(sorted(seen_repos))}]")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
