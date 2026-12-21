from django import forms


class PlayerRegistrationForm(forms.Form):
    name = forms.CharField(max_length=100)


class TournamentTeamForm(forms.Form):
    team_name = forms.CharField(max_length=80, label="Team name")
    player_one = forms.CharField(max_length=100, label="Player 1")
    player_two = forms.CharField(max_length=100, label="Player 2")

    def clean(self):
        cleaned_data = super().clean()
        player_one = cleaned_data.get("player_one")
        player_two = cleaned_data.get("player_two")
        if player_one and player_two and player_one.casefold() == player_two.casefold():
            self.add_error("player_two", "Enter two different players.")
        return cleaned_data


class TournamentScheduleForm(forms.Form):
    court_count = forms.IntegerField(
        label="Available courts",
        min_value=1,
        initial=1,
    )


class BestOfThreeScoreForm(forms.Form):
    game_1_team_one = forms.IntegerField(
        label="Game 1 - Team A",
        min_value=0,
        required=False,
    )
    game_1_team_two = forms.IntegerField(
        label="Game 1 - Team B",
        min_value=0,
        required=False,
    )
    game_2_team_one = forms.IntegerField(
        label="Game 2 - Team A",
        min_value=0,
        required=False,
    )
    game_2_team_two = forms.IntegerField(
        label="Game 2 - Team B",
        min_value=0,
        required=False,
    )
    game_3_team_one = forms.IntegerField(
        label="Game 3 - Team A",
        min_value=0,
        required=False,
    )
    game_3_team_two = forms.IntegerField(
        label="Game 3 - Team B",
        min_value=0,
        required=False,
    )

    def clean(self):
        cleaned_data = super().clean()
        game_fields = [
            ("game_1_team_one", "game_1_team_two"),
            ("game_2_team_one", "game_2_team_two"),
            ("game_3_team_one", "game_3_team_two"),
        ]
        games = []
        found_empty_game = False

        for team_one_field, team_two_field in game_fields:
            team_one_score = cleaned_data.get(team_one_field)
            team_two_score = cleaned_data.get(team_two_field)

            if team_one_score is None and team_two_score is None:
                found_empty_game = True
                continue
            if team_one_score is None:
                self.add_error(team_one_field, "Enter both scores for this game.")
                continue
            if team_two_score is None:
                self.add_error(team_two_field, "Enter both scores for this game.")
                continue
            if found_empty_game:
                self.add_error(None, "Enter game scores in order without gaps.")
                continue
            if team_one_score == team_two_score:
                self.add_error(None, "A game cannot end in a tie.")
                continue

            games.append((team_one_score, team_two_score))

        if self.errors:
            return cleaned_data
        if not games:
            cleaned_data["scores"] = []
            return cleaned_data
        if len(games) < 2:
            self.add_error(None, "Enter at least two game scores.")
            return cleaned_data

        first_two_winners = [
            1 if team_one_score > team_two_score else 2
            for team_one_score, team_two_score in games[:2]
        ]
        if first_two_winners[0] == first_two_winners[1] and len(games) == 3:
            self.add_error(None, "Do not enter Game 3 when a team wins the first two games.")
        elif first_two_winners[0] != first_two_winners[1] and len(games) != 3:
            self.add_error(None, "Enter Game 3 when each team wins one of the first two games.")
        else:
            cleaned_data["scores"] = games

        return cleaned_data