import unittest
from league_v8 import LeagueV8


class LeagueTests(unittest.TestCase):
    def setUp(self):
        self.league = LeagueV8()
        self.league.player = "Player#TAG"
        self.league.team = "ORDER"
        self.league.teams = {"player": "ORDER", "ally": "ORDER", "enemy": "CHAOS"}

    def reaction(self, *events):
        return [key for key, _ in self.league.classify(events)]

    def test_personal_kill(self):
        self.assertEqual(self.reaction({"EventName": "ChampionKill", "KillerName": "Player", "VictimName": "Enemy"}), ["lol_kill"])

    def test_first_tower_priority(self):
        self.assertEqual(self.reaction({"EventName": "TurretKilled", "TurretKilled": "Turret_TChaos_01"}, {"EventName": "FirstBrick", "KillerName": "Ally"}), ["lol_first_tower"])

    def test_unknown_objective_attribution(self):
        self.assertEqual(self.reaction({"EventName": "DragonKill", "KillerName": "Unknown"}), [])

    def test_multikill_priority(self):
        self.assertEqual(self.reaction({"EventName": "ChampionKill", "KillerName": "Player", "VictimName": "Enemy"}, {"EventName": "Multikill", "KillerName": "Player", "KillStreak": 2, "EventTime": 10}), ["lol_multi2"])

    def test_defeat(self):
        self.assertEqual(self.reaction({"EventName": "GameEnd", "Result": "Lose"}), ["lol_defeat"])


if __name__ == "__main__":
    unittest.main()
