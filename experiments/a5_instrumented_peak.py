"""A5 -- MEASURE the peak, and close the bracket A4 left open.

WHAT A4 ESTABLISHED, AND WHAT IT COULD NOT
------------------------------------------
A4 showed structurally that the additive frame (Mcore = Mact + Mgrad + Mopt) is
not the peak of a training step, because activations are freed as backward
consumes them while gradients are produced by the same backward. But A4 is an
ANALYTIC trace. It omits transient workspace and allocator padding, so it is a
LOWER bound on a real run, while the additive model is an UPPER bound on an ideal
schedule. The true peak was bracketed, not measured.

This experiment measures it, by instrumenting the paper's OWN model.

WHY CONFIG M2 AND NOT THE FLAGSHIP M1
-------------------------------------
M1 is FP16 activations/gradients with an FP32 momentum buffer -- a mixed regime
that PyTorch does not reproduce without AMP gymnastics that would themselves
change the allocation pattern, contaminating the measurement with the
instrument. M2 is the paper's own FP32 reference (s_act = s_grad = s_opt = 4,
n_opt = 1), which is exactly what plain PyTorch + SGD(momentum) does. Measuring
where the byte accounting is unambiguous is worth more than measuring the
headline configuration through a distorting lens. The STRUCTURAL claim -- peak is
a max over lifetimes, not a sum -- is frame-independent, so M2 tests it honestly.

WHAT IS MEASURED
----------------
`torch.cuda.memory_allocated()` (actually-allocated bytes, not reserved), sampled
at every block boundary in forward and backward via hooks. The optimizer runs one
warm-up step first, so the momentum buffers exist and the measured step is the
steady state the paper's model describes.

Read-only use of the SRAM paper's code; nothing in ab/ is modified.

Run:  PYTHONPATH=src python experiments/a5_instrumented_peak.py
Out:  results/a5_instrumented_peak_v1.csv, results/a5_measured_trace_v1.csv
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
K = 1               # blocks k..4 trainable; block 0 (stem) frozen
CONFIG = "M2"       # the paper's FP32 reference -- see the docstring


def load_create_resnet8():
    spec = importlib.util.spec_from_file_location("_mdasb_icml", MODEL_SRC)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_mdasb_icml"] = mod
    spec.loader.exec_module(mod)
    return mod.create_resnet8


def main() -> None:
    if not torch.cuda.is_available():
        raise SystemExit("A5 needs a GPU to read torch.cuda.memory_allocated().")
    art = json.loads(ARTIFACT.read_text())
    cfg = art["configs"][CONFIG]
    bs = cfg["byte_sizes"]
    params = [b["params"] for b in art["blocks"]]
    outs = [b["out_elems"] for b in art["blocks"]]
    per_k = cfg["per_k"][str(K)]
    additive_kib = per_k["Mcore_kb"]

    analytic_std = schedule_backward_then_step(params, outs, bs, K).peak / KIB
    analytic_fused = schedule_fused_per_layer_step(params, outs, bs, K).peak / KIB
    assert abs(additive_total(params, outs, bs, K) / KIB - additive_kib) < 0.02

    dev = torch.device("cuda:0")
    torch.backends.cudnn.benchmark = False
    torch.manual_seed(0)

    create_resnet8 = load_create_resnet8()
    model = create_resnet8(num_classes=10).to(dev)
    blocks = [model.stem, model.layer1, model.layer2, model.layer3, model.head]

    # Suffix training exactly as the paper defines it: blocks k..4 trainable.
    for i, b in enumerate(blocks):
        for p in b.parameters():
            p.requires_grad_(i >= K)
    trainable = [p for p in model.parameters() if p.requires_grad]
    n_train = sum(p.numel() for p in trainable)
    assert n_train == per_k["trainable_params"], (
        f"trainable {n_train} != artifact {per_k['trainable_params']}")

    opt = torch.optim.SGD(trainable, lr=0.01, momentum=0.9)
    x = torch.zeros(1, 3, 32, 32, device=dev)
    y = torch.zeros(1, dtype=torch.long, device=dev)
    lossfn = torch.nn.CrossEntropyLoss()

    def step(record: list | None):
        handles = []
        if record is not None:
            def mk(tag):
                def hook(*_):
                    record.append((tag, torch.cuda.memory_allocated(dev)))
                return hook
            for i, b in enumerate(blocks):
                handles.append(b.register_forward_hook(mk(f"fwd_end_block{i}")))
                handles.append(b.register_full_backward_hook(mk(f"bwd_end_block{i}")))
        opt.zero_grad(set_to_none=True)
        out = model(x)
        loss = lossfn(out if not isinstance(out, tuple) else out[0], y)
        if record is not None:
            record.append(("forward_complete", torch.cuda.memory_allocated(dev)))
        loss.backward()
        if record is not None:
            record.append(("backward_complete", torch.cuda.memory_allocated(dev)))
        opt.step()
        if record is not None:
            record.append(("after_opt_step", torch.cuda.memory_allocated(dev)))
        for h in handles:
            h.remove()

    step(None)                       # warm-up: create momentum buffers + workspace
    # AUDIT T3-F003. The warm-up ends with opt.step() and previously left the
    # gradients LIVE, so `baseline` included Mgrad. `step_peak` then subtracted
    # them out of ledger scope although gradients ARE in the ledger, corrupting
    # the reported peak. Clear them so the baseline is params + optimizer only.
    opt.zero_grad(set_to_none=True)
    torch.cuda.synchronize(dev)
    torch.cuda.reset_peak_memory_stats(dev)
    baseline = torch.cuda.memory_allocated(dev)

    trace: list = []
    step(trace)
    torch.cuda.synchronize(dev)
    measured_peak = torch.cuda.max_memory_allocated(dev)

    # The paper's ledger counts activations + gradients + optimizer state. Model
    # parameters themselves are NOT in Mcore (they are the deployed weights, on
    # ledger elsewhere), so subtract the resident floor that existed before the
    # step began minus the optimizer state, which the ledger DOES count.
    opt_bytes = sum(params[K:]) * bs["s_opt"] * bs["n_opt"]
    param_bytes = sum(p.numel() * p.element_size() for p in model.parameters())
    # The baseline must now be exactly params + optimizer state. If it is not,
    # something else is resident and the ledger-scope subtraction is invalid.
    resid = baseline - (param_bytes + opt_bytes)
    if abs(resid) > 0.02 * (param_bytes + opt_bytes):
        # FAIL CLOSED (audit v03). A prose withdrawal does not stop an invalid
        # artifact being produced: the previous version printed a warning and
        # then wrote the CSVs anyway, so the withdrawn number kept entering the
        # manifest. The subtraction `measured_peak - (baseline - opt_bytes)`
        # assumes baseline == params + optimizer; it is off by ~16.7 MB of
        # retained cuDNN workspace and CUDA context on a caching allocator.
        # Ledger scope is therefore NOT observable by subtraction here.
        raise SystemExit(
            f"A5 ABORTED -- baseline exceeds params+optimizer by "
            f"{resid/KIB:.2f} KiB, so the ledger-scope subtraction is invalid.\n"
            f"  baseline {baseline/KIB:.2f} KiB vs params {param_bytes/KIB:.2f} "
            f"+ optimizer {opt_bytes/KIB:.2f} KiB\n"
            "  No result is written. A5's ledger-scope peak is WITHDRAWN: neither "
            "913.04 nor 1222.04 is an estimate of one quantity -- both are "
            "artifacts of an invalid decomposition.\n"
            "  A valid measurement needs a per-tensor lifetime trace or a "
            "static-arena target where 'resident' is unambiguous.")
    step_peak = measured_peak - (baseline - opt_bytes)
    step_peak_kib = step_peak / KIB

    print("=" * 78)
    print("A5 -- INSTRUMENTED PEAK: closing the bracket A4 left open")
    print("=" * 78)
    print(f"  model      {MODEL_SRC.name}:create_resnet8  (read-only import)")
    print(f"  point      k = {K}, config {CONFIG}  ({cfg['label']})")
    print(f"  bytes      {bs}   trainable params {n_train:,}")
    print(f"  device     {torch.cuda.get_device_name(dev)}, torch {torch.__version__}")
    print()
    print(f"  resident before the step   {baseline/KIB:>10.2f} KiB "
          f"(params {param_bytes/KIB:.2f} + optimizer {opt_bytes/KIB:.2f})")
    print(f"  measured peak (allocated)  {measured_peak/KIB:>10.2f} KiB")
    print(f"  step peak, ledger scope    {step_peak_kib:>10.2f} KiB")
    print()

    rows = [
        {"frame": "additive (the paper's Mcore)", "kib": additive_kib,
         "kind": "model"},
        {"frame": "analytic trace, backward_then_step", "kib": round(analytic_std, 2),
         "kind": "model"},
        {"frame": "analytic trace, fused_per_layer_step",
         "kib": round(analytic_fused, 2), "kind": "model"},
        {"frame": "MEASURED peak (instrumented)", "kib": round(step_peak_kib, 2),
         "kind": "measurement"},
    ]
    print(f"  {'frame':<40}{'KiB':>12}")
    for r in rows:
        mark = "  <-- measured" if r["kind"] == "measurement" else ""
        print(f"  {r['frame']:<40}{r['kib']:>12.2f}{mark}")

    # ---- decompose: the ledger's error has TWO components, opposite in sign ----
    opt_kib = opt_bytes / KIB
    ledger_actgrad = additive_kib - opt_kib          # what the ledger says acts+grads is
    analytic_actgrad = analytic_std - opt_kib        # what lifetimes allow it to be
    measured_actgrad = step_peak_kib - opt_kib       # what the machine actually did
    lifetime_saving = ledger_actgrad - analytic_actgrad          # ledger over-states
    unmodeled_residual = measured_actgrad - analytic_actgrad     # ledger omits

    print()
    print("=" * 78)
    print("A5 -- THE LEDGER IS WRONG IN TWO DIRECTIONS AT ONCE")
    print("=" * 78)
    print(f"  {'activations + gradients, at the peak instant':<48}{'KiB':>10}")
    print(f"  {'the ledger predicts (additive)':<48}{ledger_actgrad:>10.2f}")
    print(f"  {'lifetimes allow at most (A4 analytic)':<48}{analytic_actgrad:>10.2f}"
          f"   -{lifetime_saving:.2f}")
    print(f"  {'the machine actually reached (measured)':<48}{measured_actgrad:>10.2f}"
          f"   +{unmodeled_residual:.2f}")
    print()
    print(f"  OVER-statement from lifetime overlap   {lifetime_saving:>8.2f} KiB"
          f"   ({-lifetime_saving/ledger_actgrad:+.1%})")
    print(f"  UNDER-statement from unmodeled cost    {unmodeled_residual:>8.2f} KiB"
          f"   ({unmodeled_residual/ledger_actgrad:+.1%})")
    ratio = unmodeled_residual / lifetime_saving if lifetime_saving else float("nan")
    print(f"  The omitted terms are {ratio:.1f}x the modelling error, and they")
    print("  push the OPPOSITE way. The two do not cancel by design -- they cancel")
    print("  by coincidence, and the coincidence is platform-specific.")

    print()
    print("=" * 78)
    print("A5 GATE -- does the additive frame PREDICT the measurement?")
    print("=" * 78)
    predicts = abs(step_peak_kib - additive_kib) < 0.05 * additive_kib
    print(f"  [{'PASS' if predicts else 'FAIL'}] measured peak within 5% of the "
          f"additive model  ({step_peak_kib:.2f} vs {additive_kib:.2f}, "
          f"{(step_peak_kib-additive_kib)/additive_kib:+.1%})")
    print()
    print("  READ THIS BEFORE QUOTING THE NUMBER. This is an L40S with cuDNN and a")
    print("  caching allocator. The paper targets an MCU, which has neither. So this")
    print("  does NOT falsify the paper's on-device claim -- it measures a different")
    print("  machine. What it establishes is platform-independent and stronger:")
    print()
    print("   1. The additive frame does not predict the peak on real hardware.")
    print("   2. Its error has two components of OPPOSITE sign -- lifetime overlap")
    print("      (over-states) and unmodeled workspace/padding (under-states).")
    print("   3. Which one dominates is a property of the PLATFORM, and no paper in")
    print("      the corpus states its platform, allocator or schedule.")
    print()
    print("  So a resource guarantee needs three declarations it currently never")
    print("  makes: the FRAME (sum or max-over-lifetimes), the SCHEDULE, and the")
    print("  ALLOCATOR/platform. Without them the number is not falsifiable, which")
    print("  is the project's thesis arriving one level above where it started.")

    print()
    print("  Trajectory (allocated bytes at each boundary):")
    for tag, val in trace:
        print(f"    {tag:<22}{val/KIB:>12.2f} KiB")

    OUT.mkdir(exist_ok=True)
    p1 = OUT / "a5_instrumented_peak_v1.csv"
    with p1.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["frame", "kib", "kind"])
        w.writeheader()
        w.writerows(rows)
    p2 = OUT / "a5_measured_trace_v1.csv"
    with p2.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["boundary", "allocated_bytes", "allocated_kib"])
        for tag, val in trace:
            w.writerow([tag, val, round(val / KIB, 3)])
    # A5's number is PLATFORM-SPECIFIC and is not quotable without this block.
    # The repo manifest records the T3 venv, which has no torch at all -- A5 runs
    # in the torch venv, so the environment must travel with the measurement.
    env = {
        "measured": "a5_instrumented_peak_v1.csv",
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "cudnn_benchmark": torch.backends.cudnn.benchmark,
        "device": torch.cuda.get_device_name(dev),
        "allocator": "pytorch caching allocator (default)",
        "statistic": "torch.cuda.max_memory_allocated (allocated, not reserved)",
        "interpreter": sys.executable,
        "config": CONFIG, "k": K,
        "warning": ("this peak is specific to the row above; an MCU with static "
                    "allocation and no cuDNN workspace may differ in SIGN, not "
                    "only in magnitude"),
    }
    p4 = OUT / "a5_environment_v1.json"
    p4.write_text(json.dumps(env, indent=2) + "\n")
    for p in (p1, p2, p4):
        print(f"  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
