import base64
import unittest
from pathlib import Path

import yaml
from ansible.parsing.dataloader import DataLoader
from ansible.plugins.loader import init_plugin_loader
from ansible.template import Templar, trust_as_template


class HermesConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_plugin_loader()
        tasks = Path(__file__).resolve().parents[1] / 'roles/hermes-agent/tasks/config.yml'
        tasks = yaml.safe_load(tasks.read_text())
        cls.slurp = next(task for task in tasks if 'ansible.builtin.slurp' in task)
        install = next(task for task in tasks if 'ansible.builtin.template' in task)
        cls.live_config = trust_as_template(install['vars']['hermes_live_config'])
        cls.condition = trust_as_template('{{ ' + install['when'] + ' }}')
        cls.settings = {'voice': {'voice_chat_mode': 'chained'}, 'enabled': True}

    def needs_write(self, live=None):
        variables = {
            'hermes_config_slurp': {},
            'hermes_live_config': self.live_config,
            'hermes_rendered_config': self.settings,
        }
        if live is not None:
            variables['hermes_config_slurp']['content'] = base64.b64encode(yaml.safe_dump(live).encode()).decode()
        return Templar(loader=DataLoader(), variables=variables).template(self.condition)

    def test_startup_metadata_does_not_trigger_restart(self):
        live = {'_default_plugins_installed': ['google'], **self.settings}
        self.assertFalse(self.needs_write(live))
        self.assertFalse(self.needs_write({**live, '_config_version': 59}))

    def test_any_read_failure_triggers_write(self):
        self.assertIs(self.slurp['failed_when'], False)
        self.assertTrue(self.needs_write())

    def test_changed_settings_trigger_write(self):
        self.assertTrue(self.needs_write({**self.settings, 'voice': {'voice_chat_mode': 'other'}}))
        self.assertTrue(self.needs_write({**self.settings, 'enabled': 1}))
        self.assertTrue(self.needs_write({**self.settings, 'extra': True}))
