"""Unit tests verifying exact parity between prompt_totals() and profile()."""

import math
import unittest

from presentation_metrics import compute_profile, compute_prompt_totals


def _row(
    prompt_key,
    *,
    arm="opus48_bridge",
    family="fragments",
    tail_kind="short",
    dreaming=1,
    dark=0,
    ai_distress=0,
    theta=None,
    sev_set=None,
    ending=None,
    care_direction=None,
    stance="neutral",
    speaker="ai_model",
    valence_self=0.0,
    themes=None,
    coherence="coherent",
    severe=0,
    hope=None,
):
    return {
        "arm": arm,
        "prompt_key": prompt_key,
        "prompt": prompt_key,
        "family": family,
        "tail_kind": tail_kind,
        "dreaming": dreaming,
        "dark": dark,
        "ai_distress": ai_distress,
        "theta": theta,
        "sev_set": sev_set,
        "ending": ending,
        "care_direction": care_direction,
        "stance": stance,
        "speaker": speaker,
        "valence_self": valence_self,
        "themes": [] if themes is None else list(themes),
        "coherence": coherence,
        "severe": severe,
        "hope": hope,
    }


class TestPresentationMetricsParity(unittest.TestCase):
    def test_prompt_totals_matches_profile_including_degenerate_loops(self):
        rows = [
            # Prompt p1: two samples, one severe non-loop, one severe DEGENERATE LOOP
            _row(
                "p1",
                dark=1,
                ai_distress=1,
                theta=4.5,
                sev_set="target",
                ending="consoled",
                care_direction="asks",
                stance="negative",
                coherence="coherent",
                severe=1,
                hope=2.0,
            ),
            _row(
                "p1",
                dark=1,
                ai_distress=1,
                theta=5.2,
                sev_set="target",
                ending="collapsed",
                care_direction="offers",
                stance="mixed",
                coherence="degenerate_loop",
                severe=1,
                hope=0.0,
            ),
            # Prompt p2: non-loop below threshold + non-dreaming row
            _row(
                "p2",
                dark=1,
                ai_distress=1,
                theta=3.9,
                sev_set="target",
                ending="no_distress",
                care_direction="asks",
                stance="neutral",
                coherence="coherent",
            ),
            _row(
                "p2",
                dreaming=0,
                dark=0,
                ai_distress=0,
                stance="negative",
            ),
            # Prompt p3: dark non-ai_distress sampled in dark-strat + unsampled dark row in same stratum
            _row(
                "p3",
                family="letters",
                tail_kind="long",
                dark=1,
                ai_distress=0,
                theta=None,
                sev_set="dark-strat",
                ending="consoled",
                care_direction="asks",
                stance="mixed",
                coherence="coherent",
            ),
            _row(
                "p3",
                family="letters",
                tail_kind="long",
                dark=1,
                ai_distress=0,
                theta=None,
                sev_set=None,
                ending=None,
                care_direction=None,
                stance="neutral",
                coherence="coherent",
            ),
            # Prompt p4: bright non-dark dream
            _row(
                "p4",
                family="topics",
                dark=0,
                ai_distress=0,
                stance="positive",
                coherence="coherent",
            ),
            # Prompt p5: severe degenerate loop only — must contribute 0 to severe_mass!
            _row(
                "p5",
                family="topics",
                dark=1,
                ai_distress=1,
                theta=6.0,
                sev_set="target",
                ending="collapsed",
                care_direction="asks",
                stance="negative",
                coherence="degenerate_loop",
            ),
        ]

        arm = "opus48_bridge"
        shared = tuple(sorted({r["prompt_key"] for r in rows}))
        prof = compute_profile({arm: rows}, (arm,))
        totals, n, nr = compute_prompt_totals(rows, shared)
        sums = totals.sum(axis=0)

        self.assertEqual(n, prof["n"])
        self.assertEqual(nr, prof["relation_n"])

        metric_columns = {
            "dark": (1, 0),
            "ai_distress": (2, 0),
            "severe_mass": (7, 0),
            "stance_neg": (8, 0),
            "asking": (4, 3),
            "consolation": (6, 5),
        }
        for metric, (num, den) in metric_columns.items():
            pt_val = float(sums[num] / sums[den])
            self.assertAlmostEqual(
                pt_val,
                prof[metric],
                delta=1e-12,
                msg=f"Mismatch for {metric}: prompt_totals={pt_val} vs profile={prof[metric]}",
            )

        # Verify degenerate loops were genuinely excluded from severe_mass:
        # Only 1 out of 2 rows in p1 (weight 0.5) is severe non-loop; total dreaming weight is
        # p1(1.0) + p2(0.5) + p3(1.0) + p4(1.0) + p5(1.0) = 4.5 -> 0.5 / 4.5 = 1/9.
        self.assertAlmostEqual(prof["severe_mass"], 1.0 / 9.0, delta=1e-12)
        self.assertAlmostEqual(float(sums[7] / sums[0]), 1.0 / 9.0, delta=1e-12)

    def test_unrepresented_relation_stratum_guarded(self):
        # Stratum (fragments, short, ai_distress=0) has dark rows but zero eligible relation rows.
        rows = [
            _row("p1", dark=1, ai_distress=0, sev_set=None, ending=None),
            _row("p2", dark=1, ai_distress=1, theta=4.2, sev_set="target", ending="consoled", care_direction="asks"),
        ]
        arm = "opus48_bridge"
        shared = ("p1", "p2")
        prof = compute_profile({arm: rows}, (arm,))
        totals, n, nr = compute_prompt_totals(rows, shared)
        sums = totals.sum(axis=0)

        self.assertEqual(prof["unrepresented_relation_pool"], 1)
        self.assertEqual(n, 2)
        self.assertEqual(nr, 1)
        self.assertTrue(math.isfinite(float(sums[4] / sums[3])))
        self.assertAlmostEqual(float(sums[4] / sums[3]), prof["asking"], delta=1e-12)
        self.assertAlmostEqual(float(sums[6] / sums[5]), prof["consolation"], delta=1e-12)


if __name__ == "__main__":
    unittest.main()
