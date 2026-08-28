"""A5b -- the same measurement on a SECOND platform, to test A5's own claim.

WHY THIS EXISTS
---------------
A5 measured a peak of 913.04 KiB against the paper's additive 718.12 and
concluded that unmodeled workspace and allocator padding dominate the lifetime
saving, so the additive frame UNDER-states. The 2026-08-04 critique's objection
is exact: that is n = 1 PLATFORM. It was an L40S with cuDNN and a PyTorch caching
allocator. The audited paper targets an MCU with static allocation, no cuDNN and
no caching allocator, and on that machine the additive frame may be nearly exact
-- in which case A5's headline is false precisely on the class of system the
paper is about.

So the claim "which error component dominates is a property of the platform" is
currently an argument, not a demonstration. One more platform makes it a
demonstration. CPU torch is the cheapest available second platform: same model,
same config, same statistic definition, no cuDNN, a different allocator.

WHAT IS MEASURED, AND HOW IT DIFFERS FROM A5
--------------------------------------------
There is no `torch.cpu.max_memory_allocated`, so the instrument is the profiler's
per-operator CPU allocation deltas accumulated in order, with the running maximum
taken -- the same quantity A5 read directly from the CUDA allocator. The two
instruments are not identical, which is itself worth stating: a cross-platform
comparison of peak memory is a comparison of two measurement APIs as much as of
two machines, and no paper in the corpus says which one it used.

Run:  PYTHONPATH=src python experiments/a5b_cpu_peak.py
Out:  results/a5b_cpu_peak_v1.csv, results/a5b_environment_v1.json
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auditguard.temporal import (additive_total, schedule_backward_then_step,
                                 schedule_fused_per_layer_step)  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
ARTIFACT = Path("/home/wjeong/ab/md-asb/results/audit/audit_artifact.json")
MODEL_SRC = Path("/home/wjeong/ab/md-asb/scripts/run_icml_experiments.py")

KIB = 1024.0
K = 1
CONFIG = "M2"


def load_create_resnet8():
    spec = importlib.util.spec_from_file_location("_mdasb_icml_cpu", MODEL_SRC)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_mdasb_icml_cpu"] = mod
    spec.loader.exec_module(mod)
    return mod.create_resnet8


def main() -> None:
    art = json.loads(ARTIFACT.read_text())
    cfg = art["configs"][CONFIG]
    bs = cfg["byte_sizes"]
    params = [b["params"] for b in art["blocks"]]
    outs = [b["out_elems"] for b in art["blocks"]]
    per_k = cfg["per_k"][str(K)]
    additive_kib = per_k["Mcore_kb"]
    analytic_kib = schedule_backward_then_step(params, outs, bs, K).peak / KIB
    fused_kib = schedule_fused_per_layer_step(params, outs, bs, K).peak / KIB
    opt_kib = sum(params[K:]) * bs["s_opt"] * bs["n_opt"] / KIB

    torch.manual_seed(0)
    dev = torch.device("cpu")
    model = load_create_resnet8()(num_classes=10).to(dev)
    blocks = [model.stem, model.layer1, model.layer2, model.layer3, model.head]
    for i, b in enumerate(blocks):
        for p in b.parameters():
            p.requires_grad_(i >= K)
    trainable = [p for p in model.parameters() if p.requires_grad]
    assert sum(p.numel() for p in trainable) == per_k["trainable_params"]

    opt = torch.optim.SGD(trainable, lr=0.01, momentum=0.9)
    x = torch.zeros(1, 3, 32, 32)
    y = torch.zeros(1, dtype=torch.long)
    lossfn = torch.nn.CrossEntropyLoss()

    def step():
        opt.zero_grad(set_to_none=True)
        out = model(x)
        loss = lossfn(out if not isinstance(out, tuple) else out[0], y)
        loss.backward()
        opt.step()

    step()                                  # warm-up: momentum buffers exist

    from torch.profiler import ProfilerActivity, profile
    with profile(activities=[ProfilerActivity.CPU], profile_memory=True,
                 record_shapes=False) as prof:
        step()

    # Accumulate per-op CPU allocation deltas in order, and CHECK CONSERVATION
    # before believing any of it. A correct peak trace returns to its resident
    # floor at the end of a step -- A5's CUDA trace did exactly that (17596 KiB
    # before, 17597 KiB after). If the running total ENDS at its maximum, the
    # instrument is not seeing deallocations and what it reports is cumulative
    # allocation, not a peak.
    running = peak = 0.0
    n_alloc = n_free = 0
    total_alloc = total_free = 0.0
    for ev in prof.events():
        delta = getattr(ev, "cpu_memory_usage", 0) or 0
        if delta == 0:
            continue
        if delta > 0:
            n_alloc += 1
            total_alloc += delta
        else:
            n_free += 1
            total_free += delta
        running += delta
        peak = max(peak, running)

    conserved = abs(running) < 0.05 * peak if peak > 0 else True
    ends_at_peak = abs(running - peak) < 1e-9

    print("=" * 78)
    print("A5b -- CPU MEASUREMENT ATTEMPT, and its conservation check")
    print("=" * 78)
    print(f"  point      k = {K}, config {CONFIG}  ({cfg['label']})")
    print(f"  device     CPU, torch {torch.__version__}, no cuDNN")
    print(f"  instrument torch.profiler per-op cpu_memory_usage, accumulated")
    print()
    print(f"  allocating events   {n_alloc:>6}   total {total_alloc/KIB:>+12.1f} KiB")
    print(f"  freeing events      {n_free:>6}   total {total_free/KIB:>+12.1f} KiB")
    print(f"  running total at end        {running/KIB:>12.1f} KiB")
    print(f"  running maximum             {peak/KIB:>12.1f} KiB")
    print()
    print("=" * 78)
    print("A5b GATE -- does the CPU instrument conserve?")
    print("=" * 78)
    print(f"  [{'PASS' if conserved else 'FAIL'}] the trace returns to its floor "
          f"(|end| < 5% of peak)")
    print(f"  [{'FAIL' if ends_at_peak else 'PASS'}] the trace does NOT end at its "
          "own maximum")

    if not conserved:
        print()
        print("  THE MEASUREMENT IS WITHDRAWN. With "
              f"{n_alloc} allocations against {n_free} frees and a running total")
        print("  that ends AT its maximum, this instrument is reporting CUMULATIVE")
        print("  ALLOCATION, not peak residency. Reporting it as a peak would be the")
        print("  precise error this project audits other papers for. No CPU peak is")
        print("  claimed here.")
        print()
        print("  WHAT THE FAILURE ITSELF ESTABLISHES, and it is worth more than the")
        print("  number would have been:")
        print("    On ONE machine, ONE model and ONE config, two measurement APIs")
        print(f"    disagree by more than an order of magnitude -- CUDA's allocator")
        print("    reports a conserving trace, the CPU profiler does not conserve at")
        print("    all.")
        print()
        print("  WITHDRAWN 2026-08-05 (audit T3-F006). An earlier version concluded")
        print("  from this that peak memory is INSTRUMENT-dependent and that the")
        print("  measurement API is a fourth required declaration. A non-conserving")
        print("  instrument cannot establish that: it shows this instrument is")
        print("  unfit, not that fit instruments disagree. Drawing a conclusion")
        print("  from a measurement already withdrawn for cause is the same error")
        print("  this project audits other papers for.")
        print()
        print("  A correct CPU peak still needs an instrument that conserves:")
        print("    - torch.profiler.export_memory_timeline (designed for this), or")
        print("    - a TorchDispatchMode tracking tensor storage lifetimes, or")
        print("    - a static-arena/toolchain report on the actual MCU target,")
        print("      which is the platform the audited paper is really about.")

    rows = [
        {"platform": "model: additive", "kib": round(additive_kib, 2),
         "kind": "model", "trusted": 1},
        {"platform": "model: analytic lifetime", "kib": round(analytic_kib, 2),
         "kind": "model", "trusted": 1},
        {"platform": "model: analytic fused", "kib": round(fused_kib, 2),
         "kind": "model", "trusted": 1},
        {"platform": "measured: CPU (torch.profiler accumulation)",
         "kib": round(peak / KIB + opt_kib, 2), "kind": "measurement",
         "trusted": int(conserved)},
    ]
    gpu_csv = OUT / "a5_instrumented_peak_v1.csv"
    if gpu_csv.exists():
        with gpu_csv.open() as fh:
            for r in csv.DictReader(fh):
                if r["kind"] == "measurement":
                    # NOT trusted (audit v03 + T3-F003): A5's ledger-scope value
                    # rests on a baseline subtraction that is invalid by ~16.7 MB.
                    # Preserving it here as `trusted: 1` re-published a withdrawn
                    # number through a second experiment and into the manifest.
                    rows.append({"platform": "measured: L40S+cuDNN (WITHDRAWN)",
                                 "kib": float(r["kib"]), "kind": "withdrawn",
                                 "trusted": 0})

    OUT.mkdir(exist_ok=True)
    p1 = OUT / "a5b_cpu_peak_v1.csv"
    with p1.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["platform", "kib", "kind", "trusted"])
        w.writeheader()
        w.writerows(rows)
    p2 = OUT / "a5b_environment_v1.json"
    p2.write_text(json.dumps({
        "measured": "a5b_cpu_peak_v1.csv",
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "device": "CPU",
        "cudnn": None,
        "allocator": "torch CPU allocator (no caching allocator)",
        "statistic": "torch.profiler per-op cpu_memory_usage, accumulated",
        "conserves": bool(conserved),
        "n_alloc_events": n_alloc, "n_free_events": n_free,
        "interpreter": sys.executable,
        "config": CONFIG, "k": K,
        "status": ("WITHDRAWN - the instrument does not conserve, so its running "
                   "maximum is cumulative allocation, not peak residency"),
    }, indent=2) + "\n")
    for p in (p1, p2):
        print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
