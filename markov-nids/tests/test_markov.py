import math
import unittest

from markov.model import MarkovModel


class MarkovModelTests(unittest.TestCase):
    def test_transition_probability_uses_additive_smoothing(self):
        model = MarkovModel(alpha=1.0)
        model.fit([
            (0, 0, 0, 0),
            (0, 0, 0, 1),
            (0, 0, 0, 0),
            (0, 0, 0, 0),
        ])

        self.assertAlmostEqual(
            model.transition_probability((0, 0, 0, 0), (0, 0, 0, 0)),
            2 / 83,
        )
        self.assertAlmostEqual(
            model.transition_probability((0, 0, 0, 0), (0, 0, 0, 1)),
            2 / 83,
        )

    def test_score_transition_uses_negative_log_probability(self):
        model = MarkovModel(alpha=1.0)
        model.fit([
            (0, 0, 0, 0),
            (0, 0, 0, 0),
            (0, 0, 0, 1),
        ])

        probability = model.transition_probability((0, 0, 0, 0), (0, 0, 0, 0))
        expected = -math.log(probability)
        self.assertAlmostEqual(model.score_transition((0, 0, 0, 0), (0, 0, 0, 0)), expected)

    def test_score_sequence_returns_mean_abnormality(self):
        model = MarkovModel(alpha=1.0)
        model.fit([
            (0, 0, 0, 0),
            (0, 0, 0, 1),
            (0, 0, 0, 0),
            (0, 0, 0, 0),
        ])

        score = model.score_sequence([(0, 0, 0, 0), (0, 0, 0, 1), (0, 0, 0, 0), (0, 0, 0, 0)])
        self.assertGreater(score, 0.0)
        self.assertLess(score, 10.0)


if __name__ == "__main__":
    unittest.main()
