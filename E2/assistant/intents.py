"""Explicit allowlist: unknown text never becomes a shell command."""
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]

def normalize(text):
    # Canonically decompose nukta forms, then remove just the nukta (not the
    # vowel signs or virama that carry meaning in Devanagari).
    text = unicodedata.normalize('NFD', text).replace('\u093c', '')
    text = re.sub(r'[^\u0900-\u097F\w\s]', ' ', text.lower())
    return ' '.join(unicodedata.normalize('NFC', text).split())

class Intents:
    def __init__(self, path=None):
        self.commands = json.loads(Path(path or ROOT/'config/commands.json').read_text(encoding='utf-8'))
        self.lookup = {}
        for command in self.commands:
            for text in [command['phrase'], *command['aliases']]:
                key = normalize(text)
                if key in self.lookup and self.lookup[key] != command['id']:
                    raise ValueError('Ambiguous command phrase')
                self.lookup[key] = command['id']

    def parse(self, text, confidence=1.0):
        if confidence < 0.60 or '[unk]' in text:
            return None
        return self.lookup.get(normalize(text))

    def grammar(self):
        # Keep spellings the acoustic model can emit; no edit-distance/fuzzy
        # matching that might turn a rejected utterance into an appliance action.
        return sorted({unicodedata.normalize('NFC',c['phrase']) for c in self.commands} |
                      {unicodedata.normalize('NFC',t) for c in self.commands for t in c['aliases']}) + ['[unk]']
