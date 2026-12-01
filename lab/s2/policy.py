"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """TODO (section 2, stage 6): scale on the work that is waiting, not on CPU.

    Things a good answer thinks about (no formula given on purpose):
      * how much work one worker clears per decision interval
      * workers that are still starting will help soon, but not now
      * a burst that lasts less than one cold start
      * scaling down too eagerly, then paying the cold start again
    """
    current = obs.ready + obs.starting
    # Estimate recent incoming work from the queue change and service completed.
    previous = mem.get("previous")
    if previous is None:
        rate = obs.running
    else:
        elapsed = max(1.0, obs.t - previous[0])
        rate = max(0.0, (obs.waiting - previous[1]) / elapsed
                   + obs.ready * obs.capacity * min(1.0, obs.cpu / 0.15))
    mem["previous"] = (obs.t, obs.waiting)
    capacity = max(obs.capacity, 0.001)
    desired = math.ceil((rate + obs.waiting / max(DECIDE_EVERY, obs.cold_s)) / capacity)
    desired = max(MIN_WORKERS, min(MAX_WORKERS, desired))
    history = mem.setdefault("queue_recs", [])
    history.append((obs.t, desired))
    mem["queue_recs"] = history = [(t, d) for t, d in history if obs.t - t <= 30]
    if desired < current:
        desired = max(d for _, d in history)
    return desired


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
