import unittest


class PersonaExamplesTests(unittest.TestCase):
    def test_builtin_persona_examples_can_be_loaded(self):
        from src.config.personas import load_persona_profile

        for persona_name in ['default', 'expert', 'warm', 'concise']:
            with self.subTest(persona=persona_name):
                profile = load_persona_profile(persona_name)
                self.assertTrue(profile.get('_resolved'))
                self.assertTrue(profile.get('name'))
                self.assertIsInstance((profile.get('language') or {}).get('expressions', []), list)
