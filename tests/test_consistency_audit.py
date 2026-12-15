import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import yaml

from importlib.util import module_from_spec, spec_from_file_location


HOST = Path(__file__).resolve().parents[1] / 'templates/hermes-agent/hermes'
SCRIPT = HOST / 'templates/app/profiles/reviewer/scripts/consistency_audit.py'


class ConsistencyAuditTests(unittest.TestCase):
    def test_schedule(self):
        task, = yaml.safe_load((HOST / 'ansible/post-config.d/cron-jobs.yml').read_text())
        item, = task['loop']
        self.assertEqual(item['profile'], 'reviewer')
        job = item['job']
        self.assertEqual(job['name'], 'rechnungen-consistency')
        self.assertEqual(job['schedule'], '0 8 * * 1-5')
        self.assertEqual(job['timezone'], 'Europe/Berlin')
        self.assertEqual(job['skills'], ['codebase-consistency-audit'])
        self.assertFalse(job['attach_to_session'])
        self.assertFalse(job['catch_up'])
        self.assertIn('GROSSWEBER/rechnungen', job['prompt'])

    def test_manage_only_named_job_and_preserve_runtime_state(self):
        task, = yaml.safe_load((HOST / 'ansible/post-config.d/cron-jobs.yml').read_text())
        source = task['ansible.builtin.command']['argv'][-1]
        desired = dict(name='summary', schedule='0 9 * * *', prompt='Summarize', deliver='local')
        api = Mock()
        api.parse_schedule.return_value = {'expr': desired['schedule']}
        other = dict(id='keep', name='unmanaged')

        def apply(jobs):
            api.list_jobs.return_value = jobs
            with patch.dict(sys.modules, {'cron.jobs': api}), \
                    patch.object(sys, 'stdin', io.StringIO(json.dumps(desired))), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                exec(source, {})
            return output.getvalue().strip()

        self.assertEqual(apply([other]), 'created')
        api.create_job.assert_called_once_with(**desired)
        existing = dict(desired, id='managed', enabled=False, schedule=api.parse_schedule.return_value)
        self.assertEqual(apply([other, existing]), '')
        api.update_job.assert_not_called()
        self.assertEqual(apply([other, dict(existing, prompt='Old')]), 'updated')
        api.update_job.assert_called_once_with('managed', {'prompt': 'Summarize'})
        with self.assertRaises(ValueError):
            apply([existing, existing])

    def test_only_success_advances_baseline_and_rotation(self):
        spec = spec_from_file_location('audit', SCRIPT)
        audit = module_from_spec(spec)
        spec.loader.exec_module(audit)
        with tempfile.TemporaryDirectory() as tmp:
            audit.WORKSPACE = Path(tmp)
            audit.ROOT = audit.WORKSPACE / 'example' / 'another-project'
            audit.STATE = audit.ROOT / 'state.json'
            audit.CHECKOUT = audit.ROOT / 'repo'
            (audit.CHECKOUT / '.git').mkdir(parents=True)
            (audit.CHECKOUT / 'AGENTS.md').touch()
            for name in ['a', 'b']:
                path = audit.CHECKOUT / 'openspec/specs' / name
                path.mkdir(parents=True)
                (path / 'spec.md').touch()

            def invoke(*args):
                output = io.StringIO()
                with patch.object(sys, 'argv', [str(SCRIPT), *args]), \
                        patch.object(sys, 'stdin', io.StringIO('Report')), \
                        contextlib.redirect_stdout(output):
                    audit.main()
                if not args:
                    return json.loads(output.getvalue())

            with patch.object(Path, 'cwd', return_value=audit.CHECKOUT), \
                    patch.object(audit.os, 'umask'), patch.object(audit.subprocess, 'run'), \
                    patch.object(audit, 'git', side_effect=lambda *a: 'abc' if a[0] == 'rev-parse' else ''):
                first = invoke()
                self.assertEqual('example/another-project', first['repository'])
                self.assertTrue(first['calibration'])
                self.assertEqual('a', first['capability'])
                with self.assertRaises(FileExistsError):
                    invoke()
                with self.assertRaises(ValueError):
                    invoke('complete', 'wrong-run')
                invoke('fail', first['run'])
                self.assertFalse(audit.STATE.exists())
                retry = invoke()
                self.assertTrue(retry['calibration'])
                invoke('complete', retry['run'])
                second = invoke()
                self.assertFalse(second['calibration'])
                self.assertEqual('abc', second['baseline'])
                self.assertEqual('b', second['capability'])
                invoke('complete', second['run'])
                self.assertEqual('a', invoke()['capability'])
