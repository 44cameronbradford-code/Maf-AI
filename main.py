import json
from game_engine import gameEngine
from orchestrator import orchestrator
from game_stats import record_game, get_statistics
from model_selection import get_installed_models


def main():
    models = get_installed_models()
    for i, model in enumerate(models):
        print(f"{i +1}. {model}")

    choice = int(input("Select a model (input the model number ie: 1): "))
    model = models[choice -1]


    engine = gameEngine()
    engine.init_players(model)

    storyteller = orchestrator(engine,model)

    print("Starting Mafia game...", flush = True)
    winner = storyteller.run_game()

    record_game(engine,storyteller)

    print(f"\nWinner: {winner}")

    # Display final game state
    print("\n--- Final Game State ---")
    print(json.dumps(engine.get_game_state(), indent=4))

    # Display current game metrics
    print("\n--- Current Game Metrics ---")
    metrics = engine.get_game_metrics()
    print(json.dumps(metrics, indent=4))

    # Display orchestrator token consumption
    print("\n--- Orchestrator Metrics ---")
    print(f"Input tokens: {storyteller.input_tokens}")
    print(f"Output tokens: {storyteller.output_tokens}")

    # Display statistics across all completed games
    print("\n--- Cumulative Game Statistics ---")
    print(json.dumps(get_statistics(), indent=4))


if __name__ == "__main__":
    main()