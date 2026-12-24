from pathlib import Path
import json
from player import client

BASE_DIR = Path(__file__).resolve().parent
ORCHESTRATOR_RULES = (BASE_DIR / "rules" / "orchestrator_rules.md").read_text("utf-8")

class orchestrator:
    def __init__(self, engine, model):
        self.engine = engine
        self.model = model
        self.rules = ORCHESTRATOR_RULES

        self.messages = [{"role": "system", "content": self.build_system_prompt()}]
        self.tools = self.build_tools()
        self.input_tokens = 0
        self.output_tokens = 0

    def build_system_prompt(self):
        return self.rules

    def build_tools(self):

        tools = []
        tool_descriptions = {

        "get_game_state": "Retrieve the current public game state.",
        "collect_night_actions": "Collect decisions from eligible nighttime players.",
        "resolve_night_actions": "Resolve collected nighttime actions.",
        "randomize_speaking_order": "Randomize the speaking order at the beginning of the day.",
        "collect_discussion": "Conduct one round of public discussion.",
        "collect_votes": "Collect votes from all living players.",
        "resolve_votes": "Resolve collected votes and determine elimination or a tie.",
        "collect_defense": "Allow tied runoff candidates to defend themselves.",
        "check_winner": "Check win conditions after resolving night or day actions.",
        "change_phase": "Transition to the next phase after completing all required actions.",
        "get_game_metrics": "Retrieve game performance and token consumption statistics."

        }

        for name, description in tool_descriptions.items():
            properties = {}
            required = []

            if name in ["collect_votes", "resolve_votes"]:
                properties["runoff"] = {
                    "type": "boolean", "description": "True for runoff voting, False for regular voting"

                }
                required = ["runoff"]
            tools.append({
            "type": "function", 
            "function": {"name": name, "description": description, 
                         "parameters": {"type": "object", "properties": properties, "required": required }
                         }
            })
        return tools

    def run_tool(self,name,arguments):

        valid_tools = [tool["function"]["name"] for tool in self.tools]

        if name not in valid_tools:
            return {"error": "Invalid tool name"}
        
        if not isinstance(arguments, dict):
            return {"error": "Invalid arguments"}

        if name in ["collect_votes", "resolve_votes"]:
            if set(arguments) != {"runoff"}:
                return {"error": "Expected runoff argument"}

            if not isinstance(arguments["runoff"], bool):
                return {"error": "Runoff must be a boolean"}

        elif arguments:
            return {"error": "Unexpected arguments"}

        if self.engine.game_over:
            if name not in ["get_game_state", "get_game_metrics"]:
                return {"error": "Game is already over"}

        if name not in ["get_game_state", "get_game_metrics"]:
            expected_name, expected_arguments = self.expected_tool()

            if name != expected_name or arguments != expected_arguments:
                return{
                       "error": "Incorrect tool or arguments for current stage", 
                       "expected_tool": expected_name, 
                       "expected_arguments": expected_arguments
                       }

        result = getattr(self.engine, name)(**arguments)

        self.announce_result(name, result)

        if name not in ["get_game_state", "get_game_metrics"]:
            self.advance_stage()

        if name == "collect_night_actions":
            return {"success": True, "message": "Night actions collected"}

        if name == "collect_votes":
                    return {"success": True, "message": "Votes collected"}

        return {"success": True, "result": result}

    def respond(self, prompt):

        self.messages.append({"role": "user", "content": prompt})

        response = client.chat( model = self.model, messages = self.messages, tools = self.tools, keep_alive = "10m", 
                               think = False,
                               options = {
                                   "num_ctx": 16384, "temperature": 0.0
                               })

        self.input_tokens += response.prompt_eval_count or 0
        self.output_tokens += response.eval_count or 0

        self.messages.append(response.message)
        calls = response.message.tool_calls or []
        results = []

        for call in calls:
            name = call.function.name
            arguments = call.function.arguments

            print(f"Tool requested: {name}", flush = True)
            print(f"Arguments: {arguments}", flush = True)

            if len(calls) > 1:
                result = {'error': "Request only one tool at a time"}

            else:
                result = self.run_tool(name, arguments)

            self.messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})

            results.append(result)

        return results

    def expected_tool(self):
        if self.engine.game_over:
            return None

        stages = {                                                   #Current Stage : tool name , parameters
            "night_collect": ("collect_night_actions", {}),    
            "night_resolve": ("resolve_night_actions", {}),
            "night_check_winner": ("check_winner", {}),
            "night_end": ("change_phase", {}),

            "day_speaking_order": ("randomize_speaking_order", {}),
            "day_discussion": ("collect_discussion", {}),
            "day_collect_votes": ("collect_votes", {'runoff': False}),
            "day_resolve_votes": ("resolve_votes", {"runoff": False}),

            "day_tie_defense": ("collect_defense", {}),
            "tie_collect_votes": ("collect_votes", {'runoff': True}),
            "tie_resolve_votes": ("resolve_votes", {"runoff": True}),

            "day_check_winner": ("check_winner", {}),
            "day_end": ("change_phase", {}),

        }

        return stages[self.engine.stage]

    def advance_stage(self):
        stage = self.engine.stage

        if self.engine.game_over:
            self.engine.stage = "Game Finished"

        elif stage == "night_collect":
            self.engine.stage = "night_resolve"

        elif stage == "night_resolve":
            self.engine.stage = "night_check_winner"

        elif stage == "night_check_winner":
            self.engine.stage = "night_end"

        elif stage == "night_end":
            self.engine.stage = "day_speaking_order"

        elif stage == "day_speaking_order":
            self.engine.stage = "day_discussion"

        elif stage == "day_discussion":
            if self.engine.discussion_round >= 2:
                self.engine.stage = "day_collect_votes"

        elif stage == "day_collect_votes":
            self.engine.stage = "day_resolve_votes"

        elif stage == "day_resolve_votes":
            if self.engine.runoff_candidates:
                self.engine.stage = "day_tie_defense"
            else:
                self.engine.stage = "day_check_winner"

        elif stage == "day_tie_defense":
            self.engine.stage = "tie_collect_votes"

        elif stage == "tie_collect_votes":
            self.engine.stage = "tie_resolve_votes"

        elif stage == "tie_resolve_votes":
            self.engine.stage = "day_check_winner"

        elif stage == "day_check_winner":
            self.engine.stage = "day_end"

        elif stage == "day_end":
            self.engine.stage = "night_collect"

        self.engine._notify()  # Refresh stage indicator after every transition.

    def run_game(self):

        players = [player.name for player in self.engine.get_alive_players()]

        self.engine.broadcast_message("Storyteller", f"Welcome to the game of Mafia. Players: {players}. Night 1 has begun")

        while not self.engine.game_over:
            name, arguments = self.expected_tool()

            previous_stage = self.engine.stage
            previous_discussion = self.engine.discussion_round

            prompt = f"""
            Current game state: {self.engine.get_game_state()}
            Current stage: {self.engine.stage}

            Execute exactly one tool.

            Expected tool: {name}
            Required arguments: {arguments}
            """

            self.respond(prompt)

            #Check for progression
            if (self.engine.stage == previous_stage and self.engine.discussion_round == previous_discussion):

                print(f"Orchestrator failed. Executing {name} directly.", flush = True)
                result = self.run_tool(name, arguments)

                if "error" in result:
                    raise RuntimeError(result["error"])
            

        return self.engine.winner

    def announce_result(self,name,result):

        if name == "resolve_night_actions":

            if result:
                message = f"{result} was eliminated last night"

            else:
                message = "Nobody was eliminated last night"

            self.engine.broadcast_message("Storyteller", message)

        elif name == "resolve_votes":
            self.engine.broadcast_message("Storyteller", f"Voting results: {self.engine.votes}")

            if self.engine.runoff_candidates:
                message = f"There is a tie between: {self.engine.runoff_candidates}."
            elif result:
                message = f"{result} was eliminated by voting."

            else:
                message = "nobody was eliminated by voting."

            self.engine.broadcast_message("Storyteller", message)


        elif name == "change_phase":

            message = f"Round {self.engine.round}: The {self.engine.phase} phase has begun"
            self.engine.broadcast_message("Storyteller", message)

        elif name == "check_winner":

            if self.engine.game_over:
                message = f"Game over! Result: {self.engine.winner}"

                self.engine.broadcast_message("Storyteller", message)
