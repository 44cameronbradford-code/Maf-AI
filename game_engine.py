import random
from player import player

class gameEngine:
    def __init__(self):

        self.players = []
        self.town = []
        self.mafia = []
        self.round = 0
        self.max_rounds = 10
        self.phase = None
        self.winner = None
        self.game_over = False

        self.votes = {}
        self.night_actions = {}
        self.previous_protection = None
        self.runoff_candidates = []

        self.speaking_order = []
        self.discussion_round = 0

        self.game_history = []
        self.stage = None
        self.pending_speakers = []

        self.on_update = None     #stores draw ui later

    def _notify(self): #new ui
        if self.on_update is not None:
            self.on_update(self)

    def log_event(self, sender, message, channel): #new ui
        self.game_history.append({"round": self.round, "phase": self.phase, "sender": sender, "message": message, "channel": channel})
        self._notify()
        
    def init_players(self,model):

        if self.players:
            raise ValueError("Game already initialized")

        roles = ["mafia", "mafia", "doctor", "detective", "civilian", "civilian", "civilian", "civilian"]
        personalities = ['analyst', 'aggressor' , 'manipulator', 'paranoid', 'silent', 'leader', 'wildcard', 'clueless', 'rulebreaker', 'loyal']

        random.shuffle(roles)
        
        for i in range(1,len(roles)+1 ):
            self.players.append(player(f"Player {i}", roles[i-1], personalities[random.randint(0, len(personalities)-1) ], model))
            if roles[i-1] == 'mafia':
                self.mafia.append(self.players[-1])
            else:
                self.town.append(self.players[-1])

        self.mafia[0].receive_message('Storyteller', f"The other mafia member is {self.mafia[1].name}", 'private')
        self.mafia[1].receive_message('Storyteller', f"The other mafia member is {self.mafia[0].name}", 'private')

        self.round = 1
        self.phase = 'night'
        self.stage = 'night_collect'
        self._notify() #new UI

    def get_alive_players(self):
        return [player for player in self.players if player.isAlive()]

    def get_alive_mafia(self):
        return [player for player in self.mafia if player.isAlive()]

    def has_night_action(self):
        return [player for player in self.get_alive_players() if player.role_name != 'civilian']

    def change_phase(self):
        if self.game_over:
            return
        
        if self.phase == 'night':
            self.phase = 'day'
            self.discussion_round = 0

        elif self.phase == 'day':
            self.phase = 'night'
            self.round += 1
        
        self._notify()  #new ui

    def eligible_targets(self,requesting_player):

        alive = self.get_alive_players()

        targets = [player.name for player in alive]

        doctor_targets = [name for name in targets if name != self.previous_protection]

        if requesting_player.role_name == 'mafia':
            targets = [player.name for player in alive]

        elif requesting_player.role_name == 'detective':
            targets = [name for name in targets if name != requesting_player.name]

        return (targets , doctor_targets)

    def check_winner(self):

        alive_mafia = self.get_alive_mafia()
        alive_town = [player for player in self.town if player.isAlive()]


        if len(alive_mafia) == 0:
            self.winner = 'Town'

        elif len(alive_mafia) >= 1 and len(alive_mafia) >= len(alive_town):
            self.winner = 'Mafia'

        elif self.round >= self.max_rounds and self.phase == 'day':
            self.winner = 'draw'

        if self.winner is not None:
            self.game_over = True

        return self.winner
        
    def collect_votes(self, runoff = False):
        self.votes = {}
        self._notify()   #new ui
        eligible_players = [player.name for player in self.get_alive_players()]

        if runoff == True:
            eligible_players = [name for name in eligible_players if name in self.runoff_candidates]


        for player in self.get_alive_players():

            target = player.vote(eligible_players)
            if target in eligible_players:
                self.votes[target] = self.votes.get(target, 0) +1 
            self._notify()    #new ui
            
        return self.votes

    def resolve_votes(self, runoff = False):

        self.runoff_candidates = []

        if not self.votes:
            return None

        max_votes = max(self.votes.values())
        most_voted = [name for name in self.votes if self.votes[name] == max_votes]

        if len(most_voted) == 1:
            for player in self.get_alive_players():
                if player.name == most_voted[0]:
                    player.eliminate(f"D{self.round}") #new UI
                    return player.name
        elif runoff == True:
            return None

        else:
            self.runoff_candidates = most_voted
            return None

    def collect_night_actions(self):
        self.night_actions ={}
        self._notify() #new UI
        for player in self.has_night_action():
            eligible = self.eligible_targets(player)

            if player.role_name =='doctor':
                valid_targets = eligible[1]
            else:
                valid_targets = eligible[0]

            if not valid_targets:
                continue

            target = player.night_action(eligible)
            if target in valid_targets:
                self.night_actions[player.name] = target
                self._log_night_action(player) #new ui

        mafia_players = self.get_alive_mafia()
        mafia_targets = [self.night_actions.get(player.name) for player in mafia_players]
        if len(mafia_players) > 1 and (None in mafia_targets or len(set(mafia_targets)) > 1):

            for player in mafia_players:

                statement = player.respond(
                    "The Mafia have not agreed on a target. "
                    "Discuss who should be eliminated with your teammate"
                )

                for teammate in mafia_players:
                    if teammate.name != player.name and statement:
                        teammate.receive_message(player.name, statement, "private")

                if statement:                           #new ui
                    self.log_event(player.name, statement, "mafia")  #new ui

            for player in mafia_players:
                eligible = self.eligible_targets(player)
                target = player.night_action(eligible)
                self.night_actions.pop(player.name, None)

                if target in eligible[0]:
                    self.night_actions[player.name] = target
                    self._log_night_action(player) #new ui

        return self.night_actions

    def _log_night_action(self, player):                #new ui function
        if not player.night_action_history:
            return
        last = player.night_action_history[-1]          
        channel = 'mafia' if player.role_name == 'mafia' else 'night'   
        self.log_event(player.name, f"**{last['action']} ➜ {last['target']}**  \n{last['reason']}", channel)  

        
    def resolve_night_actions(self):

        mafia_targets = []
        mafia_target = None
        protection_target = None
        investigation_target = None
        detective = None
        eliminated = None

        for player in self.has_night_action():
            target = self.night_actions.get(player.name)

            if target == None:
                continue

            if player.role_name == 'mafia':
                mafia_targets.append(target)

            elif player.role_name =='doctor':
                protection_target = target

            elif player.role_name == 'detective':
                investigation_target = target
                detective = player

        #Check if mafia agree
        if len(mafia_targets) > 0:
            if len(mafia_targets) == len(self.get_alive_mafia()):
                if len(set(mafia_targets)) == 1:
                    mafia_target = mafia_targets[0]
                else:
                    mafia_target = random.choice(mafia_targets)
                    
        #check if mafia target should be saved
        if mafia_target is not None and mafia_target != protection_target:
            for player in self.get_alive_players():
                if player.name == mafia_target:
                    player.eliminate(f"N{self.round}") #new ui
                    eliminated = player.name
                    break
                
        if detective is not None and detective.isAlive():
            for player in self.players:

                if player.name == investigation_target:

                    if player.role_name == 'mafia':
                        faction = 'mafia'
                    else:
                        faction = 'town'

                    detective.receive_message('Storyteller', f"{player.name} belongs to the {faction} faction", 'private')

                    break



        self.previous_protection = protection_target
        self._notify()   #new ui
        return eliminated
    
    def broadcast_message(self, sender, message):

        for player in self.get_alive_players():
            if player.name != sender:
                player.receive_message(sender, message, "public")

        self.game_history.append({"round": self.round, "phase": self.phase, "sender": sender, "message": message, "channel": "public"})
        self._notify()    #new ui

    def randomize_speaking_order(self):

        self.speaking_order = [player for player in self.get_alive_players()]
        random.shuffle(self.speaking_order)

    def collect_discussion(self,prompt = "It is now public discussion time. Keep your response under 100 words"):
        self._notify()
        for player in self.speaking_order:
            if player.isAlive():
                statement = player.respond(prompt)

                if statement:
                    self.broadcast_message(player.name, statement)

        self.discussion_round += 1

    def get_game_state(self):
        return {
            "round" : self.round, "phase": self.phase, "alive_players": [player.name for player in self.get_alive_players()], 
            "eliminated_players": [player.name for player in self.players if  player.isAlive() == False], 
            "discussion_round": self.discussion_round, "runoff_candidates": self.runoff_candidates.copy(), 
            "game_over": self.game_over, "winner": self.winner
        }

    def collect_defense(self, prompt = "Defend yourself against the accusations made against you. Keep your response under 100 words"):
        self._notify()   #new ui
        for player in self.get_alive_players():
            if player.name in self.runoff_candidates:
                statement = player.respond(prompt)

                if statement:
                    self.broadcast_message(player.name, statement)

    def get_game_metrics(self):
        total_input_tokens = 0
        total_output_tokens = 0
        player_metrics = {}

        for player in self.players:
            input_tokens, output_tokens = player.get_metrics()

            total_input_tokens += input_tokens
            total_output_tokens += output_tokens

            player_metrics[player.name] = {"input_tokens":input_tokens, "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens}

        return {"total_input_tokens": total_input_tokens, "total_output_tokens": total_output_tokens, "total_tokens": total_output_tokens + total_input_tokens,
                "player_metrics": player_metrics, "round": self.round, "winner":self.winner
                }


