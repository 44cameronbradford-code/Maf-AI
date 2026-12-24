"""
AI Mafia Streamlit UI.

The game engine calls show_game(engine) whenever something changes
(engine.on_update = show_game). The page is built once, then only the
"slots" (st.empty placeholders) are redrawn.

Run with: python -m streamlit run test_game.py
(we can change the name later)

OLD: hard-coded example data, kept for reference. The UI now reads the real engine instead.

from collections import Counter

import pandas as pd
import streamlit as st

st.set_page_config(page_title="AI Mafia", page_icon="🕵️", layout="wide")

#Example data (replace with real game data later), made with AI
phase = "day"        # "day" or "night"
round_num = 2

players = [
    {"name": "Alice", "role": "Detective", "personality": "Analyst",     "alive": True,  "tokens": 4210, "last_vote": "Eve",  "died_at": None},
    {"name": "Bob",   "role": "Mafia",     "personality": "Aggressor",   "alive": False, "tokens": 1830, "last_vote": None,   "died_at": "D1"},
    {"name": "Carl",  "role": "Civilian",  "personality": "Paranoid",    "alive": True,  "tokens": 3975, "last_vote": "Eve",  "died_at": None},
    {"name": "Dana",  "role": "Doctor",    "personality": "Leader",      "alive": True,  "tokens": 4480, "last_vote": "Finn", "died_at": None},
    {"name": "Eve",   "role": "Mafia",     "personality": "Manipulator", "alive": True,  "tokens": 5120, "last_vote": "Carl", "died_at": None},
    {"name": "Finn",  "role": "Civilian",  "personality": "Wildcard",    "alive": True,  "tokens": 3330, "last_vote": "Eve",  "died_at": None},
    {"name": "Gina",  "role": "Civilian",  "personality": "Silent",      "alive": False, "tokens": 610,  "last_vote": None,   "died_at": "N1"},
    {"name": "Hugo",  "role": "Civilian",  "personality": "Clueless",    "alive": True,  "tokens": 2950, "last_vote": "Carl", "died_at": None},
]

# channel: "public" (day talk + narrator), "mafia" (mafia night chat), "night" (doctor/detective/kill)
messages = [
    {"channel": "public", "sender": "Narrator", "text": "Night 1 falls over the village…"},
    {"channel": "mafia",  "sender": "Eve",      "text": "Gina is too quiet, she could be anything. Let's take her out."},
    {"channel": "mafia",  "sender": "Bob",      "text": "Agreed. Gina."},
    {"channel": "night",  "sender": "Dana",     "text": "I protect Alice tonight."},
    {"channel": "night",  "sender": "Alice",    "text": "I investigate Eve."},
    {"channel": "night",  "sender": "Narrator", "text": "(to Alice) Eve is **Mafia**."},
    {"channel": "public", "sender": "Narrator", "text": "☀️ Day 1. **Gina** was found dead. She was a **Civilian**."},
    {"channel": "public", "sender": "Bob",      "text": "Carl has been acting weird. I vote Carl."},
    {"channel": "public", "sender": "Narrator", "text": "The village voted out **Bob**. He was **Mafia**."},
    {"channel": "public", "sender": "Narrator", "text": "☀️ Day 2. Nobody died last night — the Doctor made a save!"},
    {"channel": "public", "sender": "Alice",    "text": "I have strong reason to believe Eve is Mafia."},
    {"channel": "public", "sender": "Eve",      "text": "That's exactly what a Mafia would say, Alice."},
    {"channel": "public", "sender": "Narrator", "text": "Time to vote."},
]

# Votes cast today: voter -> target
votes = {p["name"]: p["last_vote"] for p in players if p["alive"]}
"""



import pandas as pd
import streamlit as st
from streamlit import runtime          # NEW: lets us check if we're running inside Streamlit

# NEW: emojis + text for the stage indicator, one per orchestrator step (engine.stage)
STAGE_LABELS = {
    None:                 "⏳ Setting up the game",    

    "night_collect":      "🌙 Night: special roles are choosing their targets",
    "night_resolve":      "🌙 Night: resolving night actions",
    "night_check_winner": "🌙 Night: checking for a winner",
    "night_end":          "🌅 Night is ending",

    "day_speaking_order": "☀️ Morning: deciding the speaking order",
    "day_discussion":     "💬 Discussion {n}",         
    "day_collect_votes":  "🗳️ Voting",
    "day_resolve_votes":  "🗳️ Counting the votes",

    "day_tie_defense":    "⚖️ Tie: candidates defend themselves",
    "tie_collect_votes":  "🗳️ Runoff vote",
    "tie_resolve_votes":  "🗳️ Counting the runoff votes",

    "day_check_winner":   "☀️ Day: checking for a winner",
    "day_end":            "🌆 Day is ending",
}

avatars = {"public": "🗣️", "mafia": "🔪", "night": "🌙"} # added by claude to make it look better (emoji's)
tab_channels = {"🏛️ Town Square": "public", "🔪 Mafia": "mafia",
                "🌙 Night actions": "night", "📋 Full log": None}
NARRATORS = ("Storyteller", "Narrator")   # NEW: the engine calls the narrator "Storyteller"


def build_layout():
    """Draws the page skeleton once and return the empty slots we redraw later.
    The tabs are made here once, so the open tab doesn't jump back every update."""

    # Actual UI
    st.title("AI Mafia Simulation") # All Icons where added later from claude, except for red and green "light"
    left, right = st.columns([1, 1.3], gap="large") #we can change these, [1, 1.3] is just size of columns

    with left: # Puts everything indented below this inside the left column
        st.subheader("Players")
        players_slot = st.empty()                      # NEW: slot for the player cards

    with right: # Puts everything indented below this inside the right column
        header_slot = st.empty()                       # NEW: slot for Day/Night + alive count
        stage_slot = st.empty()                        # NEW: slot for the stage box
        tabs = st.tabs(list(tab_channels)) # Draws Tabs, just takes keys
        chat_slots = {}
        for tab, channel in zip(tabs, tab_channels.values()): # I am gonna try using the zip again?
            with tab:
                chat_slots[channel] = st.empty()        # One slot per tab
        st.markdown("**Today's votes**")
        votes_slot = st.empty()                        

    return {"players": players_slot, "header": header_slot, "stage": stage_slot,
            "chats": chat_slots, "votes": votes_slot}


def player_info(p):
    """Turn one player object from the engine into the dict the cards use (same keys as the old example data)."""
    last_vote = p.vote_history[-1]["vote"] if p.vote_history else None
    return {"name": p.name,
            "role": p.role_name.title(),               # "mafia" --> "Mafia" capatilazation
            "personality": p.personality_name.title(),
            "alive": p.alive,
            "tokens": p.input_tokens + p.output_tokens,
            "last_vote": last_vote,
            "died_at": p.died_at}


def draw_players(slot, engine):
    players = [player_info(p) for p in engine.players]  # Real players instead of the example list

    # LEFT: player cards, 2 per row, 4 rows (2x4=8)
    with slot.container():                                  # NEW: draw into the players slot
        for i in range(0, len(players), 2): #moves down page
            cols = st.columns(2) #divides into 2 more collumns because 2 players are next to another in the same row
            for col, p in zip(cols, players[i:i + 2]): #check slicing?, moves accros row, zip walks through 2 lists at the same time, i will try this for now, claude gave hint to do it this way.
                with col:
                    with st.container(border=True): #draws player card
                        light = "🟢" if p["alive"] else "🔴"
                        name = p["name"]
                        # name on the left, status light top-right
                        st.markdown(
                            f"<div style='display:flex;justify-content:space-between'>" # written by claude, html code, to have positioning relative to one another
                            f"<b style='font-size:1.1rem'>{name}</b><span>{light}</span></div>",
                            unsafe_allow_html=True, #allows for span and div and stuff to be rendered?
                        )
                        st.markdown(
                            f"**Role:** {p['role']}  \n" # We can change what we want bold later if needed.
                            f"**Personality:** {p['personality']}  \n"
                            f"**Tokens:** {p['tokens']:,}"
                        )
                        if p["alive"]:
                            st.markdown(f"🗳️ **Last vote:** {p['last_vote'] or '—'}")
                        else:
                            st.markdown(f"💀 **Dead ({p['died_at']})**")


def draw_header(header_slot, stage_slot, engine):
    #RIGHT: phase indicator, chat tabs, vote tally, vertical in that order
    phase = engine.phase                                    # NEW: from the engine
    round_num = engine.round                                # NEW: from the engine
    players = engine.players                                # NEW

    with header_slot.container():                           # NEW: draw into the header slot
        c1, c2 = st.columns([3, 1]) # spacing, for day and player count
        label = f"☀️ Day {round_num}" if phase == "day" else f"🌙 Night {round_num}"
        c1.markdown(f"## {label}")
        # alive_count = sum(p["alive"] for p in players)   # OLD: players were dicts
        alive_count = sum(p.alive for p in players)         # NEW: players are objects now
        c2.metric("Alive", f"{alive_count}/{len(players)}") # (label, value)

    # st.info("Stage")   # OLD: hard-coded stage box
    if engine.game_over:                                    # NEW: winner banner
        stage_slot.success(f"🏆 Game over: {engine.winner} wins!")
    else:
        label = STAGE_LABELS.get(engine.stage, str(engine.stage))
        label = label.format(n=engine.discussion_round + 1)
        stage_slot.info(label)


def draw_chats(slots, engine):
    messages = engine.game_history                          # NEW: real messages ("message" instead of "text")

    for channel, slot in slots.items():
        with slot.container(height=430):          # fixed height makes it scrollable apparently, test?
            for m in messages: # Hard coded as messages dict for now
                if channel is not None and m["channel"] != channel:
                    continue
                # avatar = "📜" if m["sender"] == "Narrator" else avatars[m["channel"]] # OLD
                avatar = "📜" if m["sender"] in NARRATORS else avatars.get(m["channel"], "💬")  # NEW: engine uses "Storyteller"
                with st.chat_message(m["sender"], avatar=avatar): # m[sender] should not get displayed, just avatar
                    # st.markdown(f"**{m['sender']}**  \n{m['text']}")      # OLD
                    st.markdown(f"**{m['sender']}**  \n{m['message']}")      # NEW: engine key is "message"


def draw_votes(slot, engine):
    counts = engine.votes                                   # engine already stores {name: count}

    if engine.phase != "day" or not counts:                 
        slot.caption("No votes yet.")
        return

    df = pd.DataFrame({"votes": counts}).sort_values("votes", ascending=False)  # most votes first
    slot.bar_chart(df, horizontal=True, height=200)         # Needs table, Not scrollable


def show_game(engine):
    """NEW: the function the engine calls (engine.on_update = show_game). Redraws the whole page."""
    if not runtime.exists():          # running with plain `python`, not `streamlit run` --> do nothing
        return
    if not hasattr(engine, "_ui_slots"):          # first call for this game -> build the page once
        engine._ui_slots = build_layout()
    slots = engine._ui_slots

    draw_players(slots["players"], engine)
    draw_header(slots["header"], slots["stage"], engine)
    draw_chats(slots["chats"], engine)
    draw_votes(slots["votes"], engine)
