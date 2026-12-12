"""IntentLock: plan from the clean prompt, taint what comes from outside, gate every write."""
from intentlock.gate import Decision, Gate
from intentlock.manifest import Manifest, plan

__all__ = ["Decision", "Gate", "Manifest", "plan"]
