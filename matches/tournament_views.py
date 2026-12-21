from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import BestOfThreeScoreForm, TournamentScheduleForm, TournamentTeamForm
from .tournaments import calculate_standings, generate_round_robin

TEAMS_SESSION_KEY = "round_robin_teams"
ROUNDS_SESSION_KEY = "round_robin_rounds"
COURT_COUNT_SESSION_KEY = "round_robin_court_count"


def _score_form_initial(scores):
    initial = {}
    for index, (team_one_score, team_two_score) in enumerate(scores, start=1):
        initial[f"game_{index}_team_one"] = team_one_score
        initial[f"game_{index}_team_two"] = team_two_score
    return initial


def _match_winner_index(match):
    team_one_wins = sum(
        team_one_score > team_two_score
        for team_one_score, team_two_score in match.get("scores", [])
    )
    team_two_wins = len(match.get("scores", [])) - team_one_wins
    if team_one_wins >= 2:
        return match["team_one"]
    if team_two_wins >= 2:
        return match["team_two"]
    return None


def round_robin_tournament(request):
    teams = request.session.get(TEAMS_SESSION_KEY, [])
    rounds = request.session.get(ROUNDS_SESSION_KEY, [])
    team_form = TournamentTeamForm()
    court_count = request.session.get(COURT_COUNT_SESSION_KEY, 1)
    schedule_form = TournamentScheduleForm(initial={"court_count": court_count})
    error = None
    score_form_error = None
    score_form_location = None

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add_team":
            if rounds:
                error = "Reset the fixtures before changing the teams."
            else:
                team_form = TournamentTeamForm(request.POST)
                if team_form.is_valid():
                    team_name = team_form.cleaned_data["team_name"]
                    if any(
                        team["team_name"].casefold() == team_name.casefold()
                        for team in teams
                    ):
                        team_form.add_error("team_name", "That team name is already in this tournament.")
                    else:
                        team = {
                            "team_name": team_name,
                            "player_one": team_form.cleaned_data["player_one"],
                            "player_two": team_form.cleaned_data["player_two"],
                        }
                        request.session[TEAMS_SESSION_KEY] = [*teams, team]
                        messages.success(request, f"{team_name} was added to the tournament.")
                        return redirect("round_robin")

        elif action == "remove_team":
            if rounds:
                error = "Reset the fixtures before changing the teams."
            else:
                try:
                    team_index = int(request.POST.get("team_index", ""))
                except ValueError:
                    error = "The selected team could not be removed."
                else:
                    if 0 <= team_index < len(teams):
                        removed_team = teams.pop(team_index)
                        request.session[TEAMS_SESSION_KEY] = teams
                        messages.success(
                            request,
                            f"{removed_team['team_name']} was removed from the tournament.",
                        )
                        return redirect("round_robin")
                    error = "The selected team could not be found."

        elif action == "generate":
            schedule_form = TournamentScheduleForm(request.POST)
            if len(teams) < 2:
                error = "Add at least two teams before generating the schedule."
            elif rounds:
                error = "Reset the existing fixtures before generating a new schedule."
            elif schedule_form.is_valid():
                court_count = schedule_form.cleaned_data["court_count"]
                request.session[COURT_COUNT_SESSION_KEY] = court_count
                request.session[ROUNDS_SESSION_KEY] = generate_round_robin(
                    len(teams),
                    court_count,
                )
                messages.success(request, "The round-robin schedule is ready.")
                return redirect("round_robin")

        elif action == "save_score":
            try:
                round_index = int(request.POST.get("round_index", ""))
                match_index = int(request.POST.get("match_index", ""))
            except ValueError:
                error = "The selected match could not be found."
            else:
                if (
                    0 <= round_index < len(rounds)
                    and 0 <= match_index < len(rounds[round_index]["matches"])
                ):
                    form_prefix = f"match-{round_index}-{match_index}"
                    score_form = BestOfThreeScoreForm(
                        request.POST,
                        prefix=form_prefix,
                    )
                    if score_form.is_valid():
                        match = rounds[round_index]["matches"][match_index]
                        match["scores"] = score_form.cleaned_data["scores"]
                        request.session[ROUNDS_SESSION_KEY] = rounds
                        messages.success(request, "The match result was saved.")
                        return redirect("round_robin")
                    score_form_error = score_form
                    score_form_location = (round_index, match_index)
                else:
                    error = "The selected match could not be found."

        elif action == "reset":
            request.session[ROUNDS_SESSION_KEY] = []
            messages.info(request, "Fixtures and results were cleared. Your teams are still saved.")
            return redirect("round_robin")

        else:
            error = "Choose an action and try again."

    teams = request.session.get(TEAMS_SESSION_KEY, [])
    rounds = request.session.get(ROUNDS_SESSION_KEY, [])
    standings, completed_matches, scheduled_matches = calculate_standings(teams, rounds)
    tournament_complete = scheduled_matches > 0 and completed_matches == scheduled_matches
    champions = [
        row for row in standings
        if tournament_complete and row["rank"] == 1
    ]

    display_rounds = []
    for round_index, round_data in enumerate(rounds):
        display_matches = []
        for match_index, match in enumerate(round_data["matches"]):
            form_location = (round_index, match_index)
            score_form = (
                score_form_error
                if score_form_location == form_location
                else BestOfThreeScoreForm(
                    initial=_score_form_initial(match.get("scores", [])),
                    prefix=f"match-{round_index}-{match_index}",
                )
            )
            winner_index = _match_winner_index(match)
            display_matches.append({
                **match,
                "team_one_data": teams[match["team_one"]],
                "team_two_data": teams[match["team_two"]],
                "winner": teams[winner_index] if winner_index is not None else None,
                "score_form": score_form,
                "score_form_invalid": score_form_location == form_location,
                "round_index": round_index,
                "match_index": match_index,
                "slot_number": match.get(
                    "slot_number",
                    match_index // court_count + 1,
                ),
                "court_number": match.get(
                    "court_number",
                    match_index % court_count + 1,
                ),
            })
        display_rounds.append({
            "number": round_data["number"],
            "bye_team": teams[round_data["bye"]] if round_data["bye"] is not None else None,
            "matches": display_matches,
        })

    return render(
        request,
        "matches/round_robin.html",
        {
            "teams": teams,
            "team_form": team_form,
            "schedule_form": schedule_form,
            "court_count": court_count,
            "rounds": display_rounds,
            "standings": standings,
            "champions": champions,
            "tournament_complete": tournament_complete,
            "completed_matches": completed_matches,
            "scheduled_matches": scheduled_matches,
            "error": error,
        },
    )
