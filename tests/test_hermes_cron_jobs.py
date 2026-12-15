import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import yaml


HOST = Path(__file__).resolve().parents[1] / 'templates/hermes-agent/hermes'


class HermesCronJobTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        task, = yaml.safe_load((HOST / 'ansible/post-config.d/cron-jobs.yml').read_text())
        cls.source = task['ansible.builtin.command']['argv'][-1]

    def setUp(self):
        self.desired = dict(name='summary', schedule='15 3 * * *', prompt='Summarize')
        self.api = Mock()
        self.api.parse_schedule.return_value = {'expr': self.desired['schedule']}
        self.existing = dict(self.desired, id='managed', enabled=False,
                             schedule=self.api.parse_schedule.return_value)

    def apply(self, *jobs):
        self.api.list_jobs.return_value = jobs
        with patch.dict(sys.modules, {'cron.jobs': self.api}), \
                patch.object(sys, 'stdin', io.StringIO(json.dumps(self.desired))), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            exec(self.source, {})
        return output.getvalue().strip()

    def test_creates_missing_job_without_changing_unmanaged_jobs(self):
        self.assertEqual(self.apply(dict(id='keep', name='unmanaged')), 'created')
        self.api.create_job.assert_called_once_with(**self.desired)
        self.api.update_job.assert_not_called()

    def test_leaves_matching_paused_job_alone(self):
        self.assertEqual(self.apply(self.existing), '')
        self.api.list_jobs.assert_called_once_with(include_disabled=True)
        self.api.create_job.assert_not_called()
        self.api.update_job.assert_not_called()

    def test_updates_only_changed_fields_on_named_job(self):
        other = dict(id='keep', name='unmanaged')
        self.assertEqual(self.apply(other, dict(self.existing, prompt='Old')), 'updated')
        self.api.update_job.assert_called_once_with('managed', {'prompt': 'Summarize'})

    def test_rejects_duplicate_names_before_writing(self):
        with self.assertRaises(ValueError):
            self.apply(self.existing, dict(self.existing, id='duplicate'))
        self.api.create_job.assert_not_called()
        self.api.update_job.assert_not_called()
