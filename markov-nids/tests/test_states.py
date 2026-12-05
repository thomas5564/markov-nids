import unittest

from features.state_encoder import decode_state, discretize_value, encode_state


class StateEncoderTests(unittest.TestCase):
    def test_discretize_value_maps_zero_one_and_multiple(self):
        self.assertEqual(discretize_value(0), 0)
        self.assertEqual(discretize_value(1), 1)
        self.assertEqual(discretize_value(2), 2)
        self.assertEqual(discretize_value(7), 2)

    def test_encode_state_is_deterministic_and_reversible(self):
        state = (0, 1, 2, 0)
        encoded = encode_state(state)
        self.assertEqual(encoded, 0 * 27 + 1 * 9 + 2 * 3 + 0)
        self.assertEqual(decode_state(encoded), state)

    def test_decode_state_round_trips_all_major_levels(self):
        for state in [
            (0, 0, 0, 0),
            (1, 1, 1, 1),
            (2, 2, 2, 2),
            (0, 2, 1, 0),
            (2, 0, 1, 2),
        ]:
            self.assertEqual(decode_state(encode_state(state)), state)

    def test_invalid_state_length_raises(self):
        with self.assertRaises(ValueError):
            encode_state((1, 2, 3))


if __name__ == "__main__":
    unittest.main()
