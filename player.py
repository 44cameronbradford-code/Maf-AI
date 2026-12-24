import os
from ollama import Client
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent

personalitydict = {'analyst' : (BASE_DIR / "personalities" / "Analyst.md").read_text('utf-8'),
                    'aggressor' : (BASE_DIR / "personalities" / "Aggressor.md").read_text('utf-8'),
                      'manipulator': (BASE_DIR / "personalities" / "Manipulator.md").read_text('utf-8'),
                        'paranoid': (BASE_DIR / "personalities" / "Paranoid.md").read_text('utf-8'),
                          'silent': (BASE_DIR / "personalities" / "Silent_Observer.md").read_text('utf-8'),
                            'leader':(BASE_DIR / "personalities" / "Leader.md").read_text('utf-8'),
                              'wildcard': (BASE_DIR / "personalities" / "Wildcard.md").read_text('utf-8'),
                                'clueless' : (BASE_DIR / "personalities" / "Clueless.md").read_text('utf-8'),
                                  'rulebreaker': (BASE_DIR / "personalities" / "Rulebreaker.md").read_text('utf-8'),
                                    'loyal': (BASE_DIR / "personalities" / "Loyal.md").read_text('utf-8')}
PLAYER_RULES = (BASE_DIR / "rules" / "player_rules.md").read_text('utf-8')
client = Client(host="http://localhost:11434")


class player:

    def __init__(self, name, role, personality, LLM):

        self.name = name
        self.rules = PLAYER_RULES
        self._personalitydict = personalitydict

        self.role_name = role.lower()
        self.role = f"You are the {self.role_name}"          
        self.personality_name = personality.lower()               
        self.personality = self._personalitydict[self.personality_name]           
        self.model = LLM

        self.alive = True
        self.died_at = None
        self.messages = [{"role":"system", "content":self.build_system_prompt()}]
        self.vote_history = []
        self.night_action_history = []

        self.input_tokens = 0
        self.output_tokens = 0

    def build_system_prompt(self):
        prompt = f""" 

        Game Rules:
        {self.rules}

        Identity:
        Your name is {self.name}

        Assigned Role:
        {self.role}

        Personality:
        {self.personality}

        Instructions:
        Prioritize your faction's win condition
        Maintain your assigned personality
        Follow the game rules
        """
        return prompt

    def isAlive(self):
        return self.alive 

    def eliminate(self, round = None):
        self.alive = False
        self.died_at = round

    def receive_message(self, sender, message, channel):
        self.messages.append({"role": "user", "content": f"[({channel}) {sender}: {message}]"})     ## Role user is from the storyteller and other AI agents. System is for ruleset, personality and assigned roles

    def respond(self, prompt, sender = "Storyteller", channel = "private", response_format = None):

        if self.isAlive() == False:
            return None

        self.receive_message(sender, prompt, channel)

        response = client.chat(model = self.model, messages = self.messages, format = response_format, keep_alive = "10m", think = True, options = {"num_ctx": 16384, "temperature": 0.5})
        content = response.message.content 

        self.messages.append({'role': 'assistant', "content": content})

        self.input_tokens += response.prompt_eval_count or 0         
        self.output_tokens += response.eval_count or 0
        return content 


    def request_decision(self, prompt, field, eligible_targets):

        if not eligible_targets:
            return None
            
        schema = {
            "type": "object",
            "properties":{
                field: {
                    "enum": eligible_targets},
                "reason": {
                    "type": "string"}
                },
            "required": [field, "reason"],
            "additionalProperties": False}
        prompt += f"\nFollow this JSON schema: {json.dumps(schema)}"
    
        for attempt in range(2):

            response = self.respond(prompt, response_format = schema)

            try:
                result = json.loads(response)
                
                if not isinstance(result, dict):
                    raise ValueError("Invalid JSON structure")
                    
                if result[field] not in eligible_targets:
                    raise ValueError("Invalid target")
                    
                if not isinstance(result["reason"], str):
                    raise ValueError("Invalid reason")
                return result 
                
            except (ValueError, KeyError, TypeError) as error:

                print(f"{self.name}: Attempt {attempt +1} failed")
                print(f"Error: {error}", flush = True)

                prompt += f"""
                Your previous response was invalid.
                Error: {error}
                Valid targets: {eligible_targets}
                Return only the required JSON object.
                """
        return None
    
    def vote(self, eligible_players):

        if not self.isAlive() or not eligible_players:
            return None
            
        prompt = f"""
         It is time to vote.
         You may abstain from voting by returning null
         for the vote field in your JSON response.
         You may vote for yourself.
         Eligible players: {eligible_players}
         Based on your role, personality, memory, and previous discussions, select a player to eliminate
         Return your response in the following JSON format:
         {{
            "vote": "player_name",
            "reason": "Brief explanation for your decision"
         }}
        """

        
        result = self.request_decision(prompt, "vote", eligible_players + [None])
                                 
        if result is None:
              print(f"{self.name} failed to vote. Abstaining.", flush=True)
              return None

        self.vote_history.append(result)

        return result["vote"]
       
    def night_action(self, eligible_targets):

        if self.isAlive() == False:
            return None

        if self.role_name == "civilian":
            return None

        if self.role_name == "doctor":
              valid_targets = eligible_targets[1]
        else:
              valid_targets = eligible_targets[0]
            
        if not valid_targets:
            return None
            
        if self.role_name == "mafia":
                    action = "kill"

        elif self.role_name == "detective":
                            action = "investigate"

        elif self.role_name == "doctor":
                            action = "protect"

        else:
              return None

              
        prompt = f"""
        It is currently night.

        Your role: {self.role_name}
        Your action: {action}
        Eligible players: {valid_targets}
        
        Based on your role, personality, memory, and previous discussions, select a player to {action}

        Return your response in the following JSON format:
        {{
        "target": "player_name",
        "reason": "Brief explanation for your decision"
        }}

        """
        result = self.request_decision(prompt, "target", valid_targets)

        if result is None:
            print(f"{self.name} failed their night action.", flush=True)
            return None 

        self.night_action_history.append({"action": action, "target": result["target"], "reason": result["reason"]})

        return result["target"]

    def get_memory(self):
        return self.messages

    def get_metrics(self):
        return (self.input_tokens, self.output_tokens)
        