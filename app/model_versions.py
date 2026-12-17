"""Stable identifiers for scanner formulas.

Bump a market's identifier whenever its scoring formula or feature definition
changes. These values are persisted with each evaluated market for auditability.
"""

MODEL_VERSIONS = {
    "BTTS": "btts-poisson-venue-v1",
    "First Half Goal": "first-half-weighted-v1",
    "Late Goal": "late-goal-live-v1",
    "Late Goal Timing": "late-goal-timing-experimental-v1",
}
