"""Local queries, actual reply-volume control, and simulated lamp/fan state."""
from dataclasses import asdict, dataclass
from datetime import datetime

@dataclass
class State:
    light: bool = False
    fan: bool = False
    volume: float = 0.7
    muted: bool = False
    running: bool = True

class Actions:
    def __init__(self):
        self.state = State()

    def execute(self, intent):
        now = datetime.now()
        s = self.state
        if intent == 'hello':
            reply = 'नमस्ते। मैं आपकी मदद के लिए तैयार हूँ।'
        elif intent == 'time':
            reply = f'अभी समय {now.hour} बजकर {now.minute} मिनट है।'
        elif intent == 'date':
            reply = f'आज की तारीख {now.day}, {now.month}, {now.year} है।'
        elif intent == 'volume_up':
            s.volume = round(min(1.0, s.volume + 0.1), 2)
            reply = 'आवाज बढ़ा दी गई है।'
        elif intent == 'volume_down':
            s.volume = round(max(0.1, s.volume - 0.1), 2)
            reply = 'आवाज कम कर दी गई है।'
        elif intent == 'mute':
            s.muted = True
            reply = 'आवाज बंद कर दी गई है।'
        elif intent == 'unmute':
            s.muted = False
            reply = 'आवाज चालू कर दी गई है।'
        elif intent in {'light_on','light_off'}:
            s.light = intent == 'light_on'
            reply = 'लाइट चालू है।' if s.light else 'लाइट बंद है।'
        elif intent in {'fan_on','fan_off'}:
            s.fan = intent == 'fan_on'
            reply = 'पंखा चालू है।' if s.fan else 'पंखा बंद है।'
        elif intent == 'status':
            reply = f'लाइट {"चालू" if s.light else "बंद"} है। पंखा {"चालू" if s.fan else "बंद"} है।'
        elif intent == 'help':
            reply = 'समय बताओ, तारीख बताओ, लाइट चालू करो, या पंखा बंद करो कहिए।'
        elif intent == 'exit':
            s.running = False
            reply = 'धन्यवाद। अब मैं बंद हो रही हूँ।'
        else:
            reply = 'माफ कीजिए। कृपया मदद करो कहिए।'
        return {'reply': reply, 'state': asdict(s), 'simulated_appliances': True,
                'action_executed': intent is not None}
