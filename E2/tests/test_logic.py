import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant.intents import Intents
from assistant.actions import Actions

class CommandSafety(unittest.TestCase):
    def test_unknown_and_low_confidence_do_not_execute(self):
        intents=Intents()
        for text,confidence in [('rm -rf /',1),('लाइट चालू करो',.2),('[unk] लाइट चालू',1),('लाइट',1)]:
            actions=Actions()
            result=actions.execute(intents.parse(text,confidence))
            self.assertFalse(result['action_executed'])
            self.assertFalse(actions.state.light)

    def test_hindi_nukta_normalization_preserves_intent(self):
        intents=Intents()
        self.assertEqual(intents.parse('आवाज़ बढ़ाओ'),'volume_up')
        self.assertEqual(intents.parse('आवाज बढाओ'),'volume_up')
        self.assertNotEqual(intents.parse('लाइट बंद करो'),intents.parse('लाइट चालू करो'))

    def test_volume_and_appliance_state_boundaries(self):
        actions=Actions()
        for _ in range(30): actions.execute('volume_up')
        self.assertEqual(actions.state.volume,1.0)
        for _ in range(30): actions.execute('volume_down')
        self.assertEqual(actions.state.volume,.1)
        actions.execute('light_on')
        actions.execute('fan_on')
        self.assertTrue(actions.state.light and actions.state.fan)
        actions.execute('light_off')
        self.assertFalse(actions.state.light)
        self.assertTrue(actions.state.fan)

    def test_unmuting_does_not_change_device_state(self):
        actions=Actions()
        actions.execute('light_on')
        actions.execute('mute')
        self.assertTrue(actions.state.muted)
        actions.execute('unmute')
        self.assertFalse(actions.state.muted)
        self.assertTrue(actions.state.light)

if __name__=='__main__':
    unittest.main()
