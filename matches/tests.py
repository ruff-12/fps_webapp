from django.test import Client, TestCase
from django.urls import reverse

from .forms import BestOfThreeScoreForm, TournamentScheduleForm
from .tournaments import calculate_standings, generate_round_robin


class HomepageTests(TestCase):
    def test_homepage_introduces_site_and_links_to_random_doubles(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FPS Badminton")
        self.assertContains(response, "Tools for hobby-badminton players")
        self.assertContains(response, "Random Doubles")
        self.assertContains(response, "Doubles Round-Robin Tournament")
        self.assertContains(response, reverse("draw_doubles"))
        self.assertContains(response, reverse("round_robin"))

    def test_random_doubles_has_a_link_back_to_home(self):
        response = self.client.get(reverse("draw_doubles"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("home"))
        self.assertContains(response, "Back to FPS Badminton")
        self.assertContains(response, reverse("round_robin"))
        self.assertContains(response, "Doubles Round-Robin Tournament")


class PlayerSessionTests(TestCase):
    def test_roster_starts_empty_and_survives_refresh(self):
        response = self.client.get(reverse("draw_doubles"))
        self.assertEqual(response.context["players"], [])

        response = self.client.post(
            reverse("draw_doubles"),
            {"action": "add", "name": "Alex"},
        )
        self.assertRedirects(response, reverse("draw_doubles"))

        response = self.client.get(reverse("draw_doubles"))
        self.assertEqual(response.context["players"], ["Alex"])

    def test_each_browser_session_has_its_own_roster(self):
        self.client.post(
            reverse("draw_doubles"),
            {"action": "add", "name": "Alex"},
        )
        another_browser = Client()

        response = another_browser.get(reverse("draw_doubles"))

        self.assertEqual(response.context["players"], [])
        self.assertEqual(
            self.client.get(reverse("draw_doubles")).context["players"],
            ["Alex"],
        )

    def test_duplicate_names_are_rejected_case_insensitively(self):
        self.client.post(
            reverse("draw_doubles"),
            {"action": "add", "name": "Alex"},
        )

        response = self.client.post(
            reverse("draw_doubles"),
            {"action": "add", "name": "alex"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["players"], ["Alex"])
        self.assertTrue(response.context["form"].has_error("name"))

    def test_remove_deletes_player_from_this_session_roster(self):
        session = self.client.session
        session["players"] = ["Alex", "Bailey"]
        session.save()

        response = self.client.post(
            reverse("draw_doubles"),
            {"action": "remove", "player_index": "0"},
        )

        self.assertRedirects(response, reverse("draw_doubles"))
        self.assertEqual(
            self.client.get(reverse("draw_doubles")).context["players"],
            ["Bailey"],
        )

    def test_draw_matches_groups_and_keeps_remainder_waiting(self):
        session = self.client.session
        session["players"] = ["Alex", "Bailey", "Casey", "Drew", "Elliot", "Frank"]
        session.save()

        response = self.client.post(
            reverse("draw_doubles"),
            {"action": "draw"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["matches"]), 1)
        self.assertEqual(len(response.context["waiting"]), 2)
        self.assertContains(response, "Waiting to play")
        matchup_markup = response.content.decode().split(
            '<article class="match-card">',
            1,
        )[1].split("</article>", 1)[0]
        match = response.context["matches"][0]
        for team in ("team_one", "team_two"):
            for name in match[team]:
                self.assertIn(name, matchup_markup)

    def test_all_players_wait_when_there_are_fewer_than_four(self):
        session = self.client.session
        session["players"] = ["Alex", "Bailey", "Casey"]
        session.save()

        response = self.client.post(
            reverse("draw_doubles"),
            {"action": "draw"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["matches"], [])
        self.assertEqual(len(response.context["waiting"]), 3)


class TournamentLogicTests(TestCase):
    def test_schedule_pairs_every_even_team_once(self):
        rounds = generate_round_robin(4)
        pairs = [
            tuple(sorted((match["team_one"], match["team_two"])))
            for round_data in rounds
            for match in round_data["matches"]
        ]

        self.assertEqual(len(rounds), 3)
        self.assertEqual(len(pairs), 6)
        self.assertEqual(len(set(pairs)), 6)

    def test_odd_team_schedule_gives_each_team_one_bye(self):
        rounds = generate_round_robin(3)
        byes = [round_data["bye"] for round_data in rounds]
        pairs = [
            tuple(sorted((match["team_one"], match["team_two"])))
            for round_data in rounds
            for match in round_data["matches"]
        ]

        self.assertEqual(sorted(byes), [0, 1, 2])
        self.assertEqual(len(set(pairs)), 3)

    def test_schedule_assigns_matches_to_courts_without_team_conflicts(self):
        rounds = generate_round_robin(6, court_count=2)

        for round_data in rounds:
            matches_by_slot = {}
            for match in round_data["matches"]:
                matches_by_slot.setdefault(match["slot_number"], []).append(match)
                self.assertIn(match["court_number"], (1, 2))

            self.assertEqual(max(map(len, matches_by_slot.values())), 2)
            for slot_matches in matches_by_slot.values():
                teams_in_slot = [
                    team_index
                    for match in slot_matches
                    for team_index in (match["team_one"], match["team_two"])
                ]
                self.assertEqual(len(teams_in_slot), len(set(teams_in_slot)))

    def test_court_count_must_be_a_positive_integer(self):
        self.assertTrue(TournamentScheduleForm({"court_count": "2"}).is_valid())
        self.assertFalse(TournamentScheduleForm({"court_count": "0"}).is_valid())

    def test_standings_rank_by_wins_then_difference_and_share_ties(self):
        teams = [
            {"team_name": name, "player_one": name + " 1", "player_two": name + " 2"}
            for name in ("A", "B", "C", "D")
        ]
        rounds = generate_round_robin(4)
        winning_pairs = {(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)}

        for round_data in rounds:
            for match in round_data["matches"]:
                pair = (match["team_one"], match["team_two"])
                winner = next(
                    team_index
                    for team_index in pair
                    if (team_index, pair[1] if team_index == pair[0] else pair[0])
                    in winning_pairs
                )
                if winner == match["team_one"]:
                    match["scores"] = [(21, 19), (21, 19)]
                else:
                    match["scores"] = [(19, 21), (19, 21)]

        standings, completed, scheduled = calculate_standings(teams, rounds)

        self.assertEqual(completed, scheduled)
        self.assertEqual([row["team"]["team_name"] for row in standings[:2]], ["A", "B"])
        self.assertEqual([row["rank"] for row in standings[:2]], [1, 1])

    def test_best_of_three_score_form_accepts_two_and_three_game_results(self):
        straight_sets = BestOfThreeScoreForm({
            "game_1_team_one": 21,
            "game_1_team_two": 18,
            "game_2_team_one": 21,
            "game_2_team_two": 19,
        })
        deciding_game = BestOfThreeScoreForm({
            "game_1_team_one": 21,
            "game_1_team_two": 18,
            "game_2_team_one": 19,
            "game_2_team_two": 21,
            "game_3_team_one": 21,
            "game_3_team_two": 17,
        })

        self.assertTrue(straight_sets.is_valid(), straight_sets.errors)
        self.assertTrue(deciding_game.is_valid(), deciding_game.errors)
        self.assertEqual(len(straight_sets.cleaned_data["scores"]), 2)
        self.assertEqual(len(deciding_game.cleaned_data["scores"]), 3)

    def test_best_of_three_requires_deciding_game_when_split(self):
        form = BestOfThreeScoreForm({
            "game_1_team_one": 21,
            "game_1_team_two": 18,
            "game_2_team_one": 19,
            "game_2_team_two": 21,
        })

        self.assertFalse(form.is_valid())


class TournamentViewTests(TestCase):
    def setUp(self):
        self.teams = [
            {"team_name": name, "player_one": name + " 1", "player_two": name + " 2"}
            for name in ("Falcons", "Shuttles")
        ]

    def test_tournament_page_is_reachable_and_linked_from_home(self):
        response = self.client.get(reverse("round_robin"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Doubles Round-Robin Tournament")
        self.assertContains(
            self.client.get(reverse("home")),
            reverse("round_robin"),
        )

    def test_adding_teams_and_generating_schedule_uses_session(self):
        response = self.client.post(
            reverse("round_robin"),
            {
                "action": "add_team",
                "team_name": "Falcons",
                "player_one": "Alex",
                "player_two": "Bailey",
            },
        )
        self.assertRedirects(response, reverse("round_robin"))
        self.assertEqual(len(self.client.session["round_robin_teams"]), 1)

        session = self.client.session
        session["round_robin_teams"] = self.teams
        session.save()
        response = self.client.post(
            reverse("round_robin"),
            {"action": "generate", "court_count": "1"},
        )

        self.assertRedirects(response, reverse("round_robin"))
        response = self.client.get(reverse("round_robin"))
        self.assertEqual(len(response.context["rounds"]), 1)
        self.assertEqual(len(response.context["rounds"][0]["matches"]), 1)

    def test_selected_court_count_appears_in_schedule(self):
        teams = [
            {"team_name": f"Team {index}", "player_one": f"Player {index} A", "player_two": f"Player {index} B"}
            for index in range(6)
        ]
        session = self.client.session
        session["round_robin_teams"] = teams
        session.save()

        response = self.client.post(
            reverse("round_robin"),
            {"action": "generate", "court_count": "2"},
        )

        self.assertRedirects(response, reverse("round_robin"))
        response = self.client.get(reverse("round_robin"))
        self.assertEqual(response.context["court_count"], 2)
        self.assertContains(response, "Time slot 2")
        self.assertContains(response, "Court 2")

    def test_saving_best_of_three_result_updates_standings_and_winner(self):
        session = self.client.session
        session["round_robin_teams"] = self.teams
        session.save()
        self.client.post(
            reverse("round_robin"),
            {"action": "generate", "court_count": "1"},
        )

        response = self.client.post(
            reverse("round_robin"),
            {
                "action": "save_score",
                "round_index": "0",
                "match_index": "0",
                "match-0-0-game_1_team_one": "21",
                "match-0-0-game_1_team_two": "18",
                "match-0-0-game_2_team_one": "21",
                "match-0-0-game_2_team_two": "19",
            },
        )

        self.assertRedirects(response, reverse("round_robin"))
        response = self.client.get(reverse("round_robin"))
        self.assertTrue(response.context["tournament_complete"])
        self.assertEqual(
            [row["team"]["team_name"] for row in response.context["champions"]],
            ["Falcons"],
        )
        self.assertContains(response, "Tournament winner:")
