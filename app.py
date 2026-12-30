"""Interactive Streamlit entry point. Run: streamlit run app.py"""
import os
from model_selection import get_installed_models
import streamlit as st

from game_engine import gameEngine
from orchestrator import orchestrator
from game_stats import record_game, get_statistics
from UI import show_game

st.set_page_config(page_title="AI Mafia Simulation", page_icon="🕵️", layout="wide")

st.caption("Local LLM Mafia • Spectator dashboard (includes private roles and actions)")
models = get_installed_models()
model = st.selectbpx("Select a model", models)
st.caption("Start Ollama and pull the selected model before beginning. A game runs until a winner is decided; do not reload while it is running.")

if st.button("Start new game", type="primary"):
    if not model.strip():
        st.error("Enter an Ollama model name.")
    else:
        try:
            engine = gameEngine()
            engine.on_update = show_game
            engine.init_players(model.strip())
            storyteller = orchestrator(engine, model.strip())
            winner = storyteller.run_game()
            record_game(engine, storyteller)
            show_game(engine)
            st.success(f"Finished: {winner}. Statistics saved to game_stats.json.")
            with st.expander("Cumulative statistics"):
                st.json(get_statistics())
        except Exception as exc:
            st.error(f"Game stopped: {type(exc).__name__}: {exc}")
            raise
