import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATS_FILE = BASE_DIR / "game_stats.json"


def load_games():

    if STATS_FILE.exists():
        return json.loads(STATS_FILE.read_text("utf-8"))

    return []


def record_game(engine, storyteller):

    if not engine.game_over:
        return

    games = load_games()

    metrics = engine.get_game_metrics()

    input_tokens = metrics["total_input_tokens"] + storyteller.input_tokens
    output_tokens = metrics["total_output_tokens"] + storyteller.output_tokens

    game = {
        "winner": engine.winner.lower(),
        "round": engine.round,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "game_history": engine.game_history,
        "players": []
        
    }

    for player in engine.players:

        if player.role_name == "mafia":
            faction = "mafia"
        else:
            faction = "town"

        game["players"].append({
            "name": player.name,
            "role": player.role_name,
            "personality": player.personality_name,
            "faction": faction,
            "won": faction == game["winner"],
            "survived": player.isAlive()
        })

    games.append(game)

    STATS_FILE.write_text(json.dumps(games, indent=4), encoding="utf-8")

def get_statistics():

    games = load_games()
    total_games = len(games)

    wins = {"town": 0, "mafia": 0, "draw": 0}
    personalities = {}
    total_tokens = 0

    for game in games:

        wins[game["winner"]] += 1
        total_tokens += game["total_tokens"]

        for player in game["players"]:

            name = player["personality"]

            if name not in personalities:
                personalities[name] = {
                    "appearances": 0,
                    "wins": 0
                }

            personalities[name]["appearances"] += 1

            if player["won"]:
                personalities[name]["wins"] += 1

    for name in personalities:

        stats = personalities[name]

        stats["win_percentage"] = round(
            stats["wins"] / stats["appearances"] * 100, 2
        )

    return {
        "total_games": total_games,
        "wins": wins,

        "town_win_percentage": round(
            wins["town"] / total_games * 100, 2
        ) if total_games else 0,

        "mafia_win_percentage": round(
            wins["mafia"] / total_games * 100, 2
        ) if total_games else 0,

        "draw_percentage": round(
            wins["draw"] / total_games * 100, 2
        ) if total_games else 0,

        "personalities": personalities,

        "total_tokens": total_tokens,

        "average_tokens_per_game": round(
            total_tokens / total_games
        ) if total_games else 0,

        "tokens_per_game": [
            game["total_tokens"] for game in games
        ]
    }