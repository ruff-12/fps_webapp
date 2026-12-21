import random

from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import PlayerRegistrationForm


def home(request):
    return render(request, "matches/home.html")


def draw_doubles(request):
    players = request.session.get("players", [])
    form = PlayerRegistrationForm()
    matches = []
    waiting = []
    error = None
    draw_attempted = False

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add":
            form = PlayerRegistrationForm(request.POST)
            if form.is_valid():
                name = form.cleaned_data["name"]
                if any(player.casefold() == name.casefold() for player in players):
                    form.add_error("name", "That name is already on your roster.")
                else:
                    request.session["players"] = [*players, name]
                    messages.success(request, f"{name} was added to your roster.")
                    return redirect("draw_doubles")
        elif action == "remove":
            try:
                index = int(request.POST.get("player_index", ""))
            except ValueError:
                error = "The selected player could not be removed."
            else:
                if 0 <= index < len(players):
                    removed = players.pop(index)
                    request.session["players"] = players
                    messages.success(request, f"{removed} was removed from your roster.")
                    return redirect("draw_doubles")
                error = "The selected player could not be found."
        elif action == "draw":
            draw_attempted = True
            draw_players = list(players)
            random.shuffle(draw_players)
            players_for_matches = len(draw_players) // 4 * 4
            waiting = draw_players[players_for_matches:]
            matches = [
                {
                    "team_one": draw_players[i:i + 2],
                    "team_two": draw_players[i + 2:i + 4],
                }
                for i in range(0, players_for_matches, 4)
            ]
        else:
            error = "Choose an action and try again."

    return render(
        request,
        "matches/draw.html",
        {
            "players": request.session.get("players", []),
            "matches": matches,
            "waiting": waiting,
            "draw_attempted": draw_attempted,
            "error": error,
            "form": form,
        },
    )
