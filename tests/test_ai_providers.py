import asyncio
import shutil
import unittest
from pathlib import Path


class AIProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path('tests/.tmp/ai-providers')
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_mock_provider_generates_contextual_reply(self):
        from src.ai.generator import AIGenerator

        async def _run():
            generator = AIGenerator({"provider": "mock", "persona": "default"})
            text = await generator.generate(post_content='test Python reply generation', post_title='Python reply', author_name='developer')
            self.assertIn('Python reply', text)
            self.assertIn('developer', text)

        asyncio.run(_run())

    def test_mock_provider_can_load_persona_profile(self):
        from src.ai.generator import AIGenerator

        persona_dir = self.temp_dir / 'personas'
        persona_dir.mkdir(parents=True, exist_ok=True)
        (persona_dir / 'warm.yaml').write_text(
            '\n'.join([
                'name: "小暖"',
                'bio: "偏温柔、鼓励式的交流风格"',
                'personality:',
                '  tone: "轻松真诚"',
                'language:',
                '  expressions:',
                '    - "嘿"',
                '    - "一起试试"',
            ]),
            encoding='utf-8',
        )

        async def _run():
            generator = AIGenerator({"provider": "mock", "persona": "warm", "persona_dir": str(persona_dir)})
            text = await generator.generate(post_content='需要一条鼓励式回复', post_title='一起进步', author_name='alice')
            status = generator.get_persona_status()
            self.assertIn('小暖', text)
            self.assertIn('嘿', text)
            self.assertEqual('warm', status['persona'])
            self.assertEqual('小暖', status['profile_name'])
            self.assertTrue(status['resolved'])

        asyncio.run(_run())

    def test_openai_provider_without_key_falls_back_to_mock(self):
        from src.ai.generator import AIGenerator

        async def _run():
            generator = AIGenerator({"provider": "openai", "model": "gpt-4o-mini"})
            text = await generator.generate(post_content='fallback test', post_title='missing key', author_name='caller')
            self.assertIn('missing key', text)

        asyncio.run(_run())

    def test_get_provider_status_reports_configuration(self):
        from src.ai.generator import AIGenerator
        status = AIGenerator({"provider": "anthropic", "model": "claude-3-5-sonnet"}).get_provider_status()
        self.assertEqual('anthropic', status['provider'])
        self.assertIn('configured', status)
        self.assertIn('available', status)

    def test_provider_error_falls_back_to_mock_reply(self):
        from src.ai.generator import AIGenerator

        async def _run():
            generator = AIGenerator({"provider": "openai", "model": "gpt-4o-mini", "openai_api_key": "test-key"})

            async def broken_generate(system_prompt, user_prompt):
                raise RuntimeError("network failed")

            generator._provider_client.generate = broken_generate
            text = await generator.generate(post_content='provider failure fallback', post_title='fallback path', author_name='tester')
            self.assertIn('fallback path', text)
            self.assertIn('tester', text)

        asyncio.run(_run())
