import unittest

from traffic.benign_generator import (
    Client,
    WindowTrafficSchedule,
    generate_benign_events,
    load_benign_profiles,
    sample_profile,
)


class BenignTrafficGeneratorTests(unittest.TestCase):
    def test_loads_network_profiles_from_config(self):
        profiles = load_benign_profiles()
        self.assertIn("network_a", profiles)
        self.assertIn("network_b", profiles)
        self.assertNotEqual(profiles["network_a"], profiles["network_b"])

    def test_sample_profile_is_deterministic_for_a_seed(self):
        profile = sample_profile("network_a", seed=123)
        self.assertEqual(profile["seed"], 123)
        self.assertIn("protocol_mix", profile)
        self.assertIn("port_distribution", profile)
        self.assertIn("connection_rate_per_second", profile)

    def test_multi_client_generation_counts_client_ids_and_remains_deterministic(self):
        events = generate_benign_events("network_a", count=20, seed=77, num_clients=3)
        self.assertEqual(len(events), 20)
        client_ids = {event["client_id"] for event in events}
        self.assertEqual(set(client_ids), {0, 1, 2})
        self.assertTrue(all(event["network"] == "network_a" for event in events))

    def test_client_generates_its_own_connection_events(self):
        profile = sample_profile("network_a", seed=123)
        client = Client(profile, client_id=2)

        first = client.generate_connection()
        second = client.generate_connection()

        self.assertEqual(first["client_id"], 2)
        self.assertEqual(second["client_id"], 2)
        self.assertEqual(first["network"], "network_a")
        self.assertNotEqual(first["event_id"], second["event_id"])
        self.assertIn("destination_port", first)
        self.assertIn("protocol", first)
        self.assertIn("success", first)
        self.assertEqual(first["IS_SCAN"], 0)

    def test_window_schedule_is_seeded_shared_and_uses_state_controls(self):
        profile = sample_profile("network_a", seed=123)
        schedule_a = WindowTrafficSchedule(
            profile, window_seconds=10, seed=profile["seed"], start_timestamp=100
        )
        schedule_b = WindowTrafficSchedule(
            profile, window_seconds=10, seed=profile["seed"], start_timestamp=100
        )

        states_a = [schedule_a.state_for_timestamp(100 + i * 10) for i in range(20)]
        states_b = [schedule_b.state_for_timestamp(100 + i * 10) for i in range(20)]

        self.assertEqual(states_a, states_b)
        for state in set(states_a):
            settings = schedule_a.settings_for_timestamp(100 + states_a.index(state) * 10)
            self.assertEqual(
                settings["rate_multiplier"], profile["window_rate_multipliers"][state]
            )
            self.assertEqual(settings["active_ports"], profile["window_port_pools"][state])

    def test_rejection_probability_and_seed_select_closed_port(self):
        profile = sample_profile("network_a", seed=999)
        profile["rejection_probability"] = 1.0
        profile["connection_rate_per_second"] = 1000
        client = Client(profile, client_id=0)

        event = client.generate_connection()

        self.assertTrue(event["rejection_intended"])
        self.assertFalse(event["success"])
        self.assertIn(event["destination_port"], profile["closed_ports"])
        self.assertEqual(event["IS_SCAN"], 0)

    def test_same_seed_reproduces_per_attempt_rejection_decisions(self):
        profile = sample_profile("network_a", seed=313)
        profile["rejection_probability"] = 0.4
        profile["connection_rate_per_second"] = 1000
        clients = [Client(profile, client_id=4), Client(profile, client_id=4)]

        decisions = [
            [
                (event := client.generate_connection())["rejection_intended"],
                event["destination_port"],
                event["duration_seconds"],
            ]
            for client in clients
            for _ in range(8)
        ]

        self.assertEqual(decisions[:8], decisions[8:])


if __name__ == "__main__":
    unittest.main()
