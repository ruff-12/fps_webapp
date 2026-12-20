from django.test import Client, TestCase
from django.urls import reverse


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
