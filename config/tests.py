import json
import os
from pathlib import Path
import subprocess
import sys

from django.test import SimpleTestCase


class ChannelLayerSettingsTests(SimpleTestCase):
    def load_settings(self, debug, redis_url):
        return subprocess.run(
            [sys.executable, '-c',
             'import json; from config.settings import CHANNEL_LAYERS; print(json.dumps(CHANNEL_LAYERS))'],
            cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, 'DEBUG': str(debug), 'REDIS_URL': redis_url,
                 'REDIS_CHANNEL_PREFIX': 'test-environment', 'SECRET_KEY': 'settings-test-only'},
            capture_output=True, text=True, timeout=10,
        )

    def test_local_without_redis_uses_memory(self):
        result = self.load_settings(True, '')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['default']['BACKEND'],
                         'channels.layers.InMemoryChannelLayer')

    def test_production_requires_redis(self):
        result = self.load_settings(False, '')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('REDIS_URL is required when DEBUG=False', result.stderr)

    def test_redis_is_used_in_local_and_production(self):
        for debug in (True, False):
            with self.subTest(debug=debug):
                result = self.load_settings(debug, 'redis://localhost:6379/1')
                self.assertEqual(result.returncode, 0, result.stderr)
                layer = json.loads(result.stdout)['default']
                self.assertEqual(layer['BACKEND'], 'channels_redis.core.RedisChannelLayer')
                self.assertEqual(layer['CONFIG'], {
                    'hosts': ['redis://localhost:6379/1'], 'prefix': 'test-environment',
                })
