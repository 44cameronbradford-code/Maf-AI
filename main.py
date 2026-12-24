import json
from game_engine import gameEngine
from orchestrator import orchestrator
from game_stats import record_game, get_statistics


def main():
    model = "qwen3.6:35b-a3b-q4_K_M"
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