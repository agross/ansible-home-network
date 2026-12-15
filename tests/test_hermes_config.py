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
        main = yaml.safe_load(tasks.with_name('main.yml').read_text())
        config = next(task for task in main if task.get('ansible.builtin.import_tasks') == 'config.yml')
        cls.configs = trust_as_template(config['vars']['hermes_configs'])
        tasks = yaml.safe_load(tasks.read_text())
        cls.slurp = next(task for task in tasks if 'ansible.builtin.slurp' in task)
        install = next(task for task in tasks if 'ansible.builtin.template' in task)
        cls.install = install
        cls.permissions = next(task for task in tasks if 'ansible.builtin.file' in task)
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

    def test_config_paths(self):
        variables = {
            'files': [
                {'path': 'app/config.yaml.j2'},
                {'path': 'app/profiles/example/config.yaml.j2'},
                {'path': 'app/other.yaml.j2'},
            ],
            'hermes_root': '/data',
        }
        templar = Templar(loader=DataLoader(), variables=variables)
        self.assertCountEqual(templar.template(self.configs), [
            {'src': 'app/config.yaml.j2', 'dst': '/data/app/config.yaml'},
            {'src': 'app/profiles/example/config.yaml.j2', 'dst': '/data/app/profiles/example/config.yaml'},
        ])

    def test_each_config_uses_its_own_read_and_only_skipped_installs_need_permissions(self):
        configs = [{'src': f'{name}.j2', 'dst': f'/data/{name}'} for name in ('first', 'second')]
        content = base64.b64encode(yaml.safe_dump(self.settings).encode()).decode()
        variables = {
            self.slurp['register']: {'results': [
                {'hermes_config': configs[0]}, {'hermes_config': configs[1], 'content': content},
            ]},
            'hermes_config_slurp': trust_as_template(self.install['vars']['hermes_config_slurp']),
            'hermes_live_config': self.live_config,
            'hermes_rendered_config': self.settings,
        }
        results = []
        templar = Templar(loader=DataLoader(), variables=variables)
        items = templar.template(trust_as_template(self.install['loop']))
        self.assertEqual(items, configs)
        for index, config in enumerate(items):
            variables[self.install['loop_control']['index_var']] = index
            templar = Templar(loader=DataLoader(), variables=variables)
            result = {self.install['loop_control']['loop_var']: config}
            if not templar.template(self.condition):
                result['skipped'] = True
            results.append(result)
        variables[self.install['register']] = {'results': results}
        templar = Templar(loader=DataLoader(), variables=variables)
        self.assertEqual(templar.template(trust_as_template(self.permissions['loop'])), [configs[1]])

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
