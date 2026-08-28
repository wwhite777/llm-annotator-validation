"""Peak cost as a MAXIMUM over lifetimes, not a SUM over terms.

WHY THIS MODULE EXISTS
----------------------
`ledger.py` models a cost as a sum of terms. For most resources that is right:
storage, parameter counts, energy over a fixed window. For PEAK MEMORY it is not.
Peak memory is

    max over time t of  ( bytes live at t )

and a sum of per-category totals equals that maximum only when every category
reaches its own maximum at the SAME INSTANT. In a training step they demonstrably
do not: activations are freed as backward consumes them, while parameter gradients
are produced by the same backward. One falls as the other rises, so their totals
are never simultaneously live.

Measured on the flagship configuration (A4): the additive model over-states the
traced peak by ~3.5 % under a standard schedule and ~8 % under a fused per-layer
update -- both larger than the 0.7 % discrepancy the case study was built on.

WHAT THIS IS NOT
----------------
An analytic trace, not a profiler. Allocations and frees are placed where autograd
semantics put them, from the model's own block structure. It deliberately OMITS
transient workspace (im2col buffers, algorithm scratch, allocator fragmentation),
so the traced peak is a LOWER bound on a real run, while the additive model is an
UPPER bound on an ideal schedule. The true peak lies between them -- which is the
point: the gap between the two frames is wider than the discrepancies papers
argue about, so a discrepancy is not interpretable until the frame is fixed.

CONSEQUENCE FOR THE VERDICT VOCABULARY
--------------------------------------
The direction matters and it is not symmetric. The additive model OVER-states, so
a guarantee computed that way still HOLDS -- but it holds with slack the paper
never declares, and slack is what this project's own vocabulary calls
uninformative. A bound that could not have been violated is not a guarantee; it is
a large number. So switching frames can turn a reported violation into declared
slack, on the same system, with no measurement changed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["LifetimeTrace", "SCHEDULES", "schedule_backward_then_step",
           "schedule_fused_per_layer_step", "schedule_forward_only",
           "additive_total", "trace_peak"]

KIB = 1024.0


@dataclass
class LifetimeTrace:
    """Running live-bytes total over an explicit allocate/free event sequence."""

    name: str
    live: float = 0.0
    peak: float = 0.0
    peak_at: str = "start"
    events: list[dict] = field(default_factory=list)

    @classmethod
    def with_resident(cls, name: str, resident: float, label: str) -> "LifetimeTrace":
        t = cls(name=name, live=resident, peak=resident, peak_at=f"resident: {label}")
        t._record("resident", label, resident)
        return t

    def _record(self, kind: str, what: str, delta: float) -> None:
        if self.live > self.peak:
            self.peak = self.live
            self.peak_at = f"{kind} {what}"
        self.events.append({"schedule": self.name, "event": kind, "object": what,
                            "delta_bytes": delta, "live_bytes": self.live})

    def alloc(self, what: str, nbytes: float) -> "LifetimeTrace":
        self.live += nbytes
        self._record("alloc", what, +nbytes)
        return self

    def free(self, what: str, nbytes: float) -> "LifetimeTrace":
        self.live -= nbytes
        if self.live < -1e-9:
            raise ValueError(f"{self.name}: freed more than was allocated at {what!r}")
        self._record("free", what, -nbytes)
        return self


def additive_total(params, outs, bs, k: int) -> float:
    """The paper's frame: Mact + Mgrad + Mopt, in bytes. A pure sum."""
    p_train = sum(params[k:])
    return (sum(outs[k:]) * bs["s_act"]
            + p_train * bs["s_grad"]
            + p_train * bs["s_opt"] * bs["n_opt"])


def _opt_bytes(params, bs, k: int) -> float:
    return sum(params[k:]) * bs["s_opt"] * bs["n_opt"]


def schedule_backward_then_step(params, outs, bs, k: int) -> LifetimeTrace:
    """Standard `loss.backward(); opt.step()`.

    Every parameter gradient is still live when the optimizer runs, so gradients
    do reach their full total -- but the activations were freed on the way there.
    """
    t = LifetimeTrace.with_resident("backward_then_step", _opt_bytes(params, bs, k),
                                    "optimizer state (Mopt)")
    for i in range(k, len(params)):
        t.alloc(f"act out[{i}]", outs[i] * bs["s_act"])
    for i in range(len(params) - 1, k - 1, -1):
        t.alloc(f"grad params[{i}]", params[i] * bs["s_grad"])
        t.free(f"act out[{i}]", outs[i] * bs["s_act"])
    for i in range(k, len(params)):
        t.free(f"grad params[{i}]", params[i] * bs["s_grad"])
    return t


def schedule_fused_per_layer_step(params, outs, bs, k: int) -> LifetimeTrace:
    """Fused per-layer update -- what memory-constrained on-device training does.

    Each block's parameters are updated as soon as its gradient exists, so only
    ONE block's gradient is ever live. This is a legitimate implementation of the
    same mathematics, and it has a different peak -- which is why a bound that
    does not state its schedule is under-specified.
    """
    t = LifetimeTrace.with_resident("fused_per_layer_step", _opt_bytes(params, bs, k),
                                    "optimizer state (Mopt)")
    for i in range(k, len(params)):
        t.alloc(f"act out[{i}]", outs[i] * bs["s_act"])
    for i in range(len(params) - 1, k - 1, -1):
        t.alloc(f"grad params[{i}]", params[i] * bs["s_grad"])
        t.free(f"act out[{i}]", outs[i] * bs["s_act"])
        t.free(f"grad params[{i}]", params[i] * bs["s_grad"])
    return t


def schedule_forward_only(params, outs, bs, k: int) -> LifetimeTrace:
    """Forward pass alone -- the reference floor."""
    t = LifetimeTrace.with_resident("forward_only", _opt_bytes(params, bs, k),
                                    "optimizer state (Mopt)")
    for i in range(k, len(params)):
        t.alloc(f"act out[{i}]", outs[i] * bs["s_act"])
    return t


SCHEDULES = [
    ("backward_then_step", schedule_backward_then_step,
     "standard loss.backward() then opt.step()"),
    ("fused_per_layer_step", schedule_fused_per_layer_step,
     "per-layer fused update; one gradient live at a time"),
    ("forward_only", schedule_forward_only,
     "forward pass only (reference floor)"),
]


def trace_peak(schedule_fn, params, outs, bs, k: int) -> float:
    """Peak live bytes under one schedule."""
    return schedule_fn(params, outs, bs, k).peak
