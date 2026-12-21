def generate_round_robin(team_count, court_count=1):
    if court_count < 1:
        raise ValueError("court_count must be at least 1.")

    team_rotation = list(range(team_count))
    if len(team_rotation) % 2:
        team_rotation.append(None)

    rounds = []
    for round_number in range(1, len(team_rotation)):
        matches = []
        bye = None
        for index in range(len(team_rotation) // 2):
            team_one = team_rotation[index]
            team_two = team_rotation[-index - 1]
            if team_one is None:
                bye = team_two
            elif team_two is None:
                bye = team_one
            else:
                matches.append({
                    "team_one": team_one,
                    "team_two": team_two,
                    "scores": [],
                    "slot_number": len(matches) // court_count + 1,
                    "court_number": len(matches) % court_count + 1,
                })

        rounds.append({
            "number": round_number,
            "bye": bye,
            "matches": matches,
        })
        team_rotation = [
            team_rotation[0],
            team_rotation[-1],
            *team_rotation[1:-1],
        ]

    return rounds


def calculate_standings(teams, rounds):
    standings = [
        {
            "team": team,
            "wins": 0,
            "points_for": 0,
            "points_against": 0,
            "point_difference": 0,
        }
        for team in teams
    ]
    scheduled_matches = 0
    completed_matches = 0

    for round_data in rounds:
        for match in round_data["matches"]:
            scheduled_matches += 1
            scores = match.get("scores", [])
            if not scores:
                continue

            completed_matches += 1
            team_one_wins = 0
            team_two_wins = 0
            for team_one_score, team_two_score in scores:
                standings[match["team_one"]]["points_for"] += team_one_score
                standings[match["team_one"]]["points_against"] += team_two_score
                standings[match["team_two"]]["points_for"] += team_two_score
                standings[match["team_two"]]["points_against"] += team_one_score
                if team_one_score > team_two_score:
                    team_one_wins += 1
                else:
                    team_two_wins += 1

            if team_one_wins > team_two_wins:
                standings[match["team_one"]]["wins"] += 1
            else:
                standings[match["team_two"]]["wins"] += 1

    for row in standings:
        row["point_difference"] = row["points_for"] - row["points_against"]

    standings.sort(
        key=lambda row: (
            -row["wins"],
            -row["point_difference"],
            row["team"]["team_name"].casefold(),
        )
    )

    previous_result = None
    rank = 0
    for position, row in enumerate(standings, start=1):
        result = (row["wins"], row["point_difference"])
        if result != previous_result:
            rank = position
            previous_result = result
        row["rank"] = rank

    return standings, completed_matches, scheduled_matches
