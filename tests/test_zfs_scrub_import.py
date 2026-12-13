"""Exercise the scrub throttle when a pool is imported after reboot."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from jinja2 import Environment


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "roles/proxmox/templates/zed/all-scrub-throttle.j2"


class ScrubImportTests(unittest.TestCase):
    def run_event(self, status, *, event="pool_import", hot=True, status_exit=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hwmon = root / "hwmon" / "hwmon0"
            hwmon.mkdir(parents=True)
            (hwmon / "name").write_text("nvme\n")
            (hwmon / "temp2_input").write_text("70000\n" if hot else "40000\n")
            (hwmon / "temp3_input").write_text("80000\n" if hot else "50000\n")
            (root / "status").write_text(status)
            (root / "zed-functions.sh").write_text(
                'zed_check_cmd() { command -v "$1" >/dev/null; }\n'
                'zed_log_msg() { printf "%s\\n" "$*" >> "$TEST_ROOT/log"; }\n'
            )
            zpool = root / "zpool"
            zpool.write_text(
                '#!/bin/sh\n'
                'printf "%s\\n" "$*" >> "$TEST_ROOT/calls"\n'
                'if [ "$1" = status ]; then\n'
                '  [ "$LC_ALL" = C ] || exit 99\n'
                '  cat "$TEST_ROOT/status"\n'
                '  exit "$STATUS_EXIT"\n'
                'fi\n'
            )
            zpool.chmod(0o755)
            environment = Environment()
            environment.filters["community.general.to_seconds"] = int
            script = environment.from_string(TEMPLATE.read_text()).render(
                proxmox_zfs_scrub_nvme_max_temp=65,
                proxmox_zfs_scrub_nvme_controller_max_temp=75,
                proxmox_zfs_scrub_nvme_cooldown_time=0,
            )
            script = script.replace("/sys/class/hwmon/*", f"{root}/hwmon/*")
            script_path = root / "throttle"
            script_path.write_text(script)
            result = subprocess.run(
                ["sh", str(script_path)],
                env={
                    **os.environ,
                    "TEST_ROOT": str(root),
                    "STATUS_EXIT": str(status_exit),
                    "ZPOOL": str(zpool),
                    "ZED_ZEDLET_DIR": str(root),
                    "ZEVENT_POOL": "rpool",
                    "ZEVENT_SUBCLASS": event,
                },
                capture_output=True,
                text=True,
                timeout=3,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = (root / "calls").read_text().splitlines()
            log = (root / "log").read_text() if (root / "log").exists() else ""
            return calls, log

    def test_import_continuing_hot_scrub_pauses(self):
        calls, log = self.run_event("  scan: scrub in progress since Sunday\n")
        self.assertEqual(calls, ["status rpool", "scrub -p rpool"])
        self.assertIn("event pool_import:", log)
        self.assertIn("temp2=70.0C, temp3=80.0C", log)

    def test_import_paused_cool_scrub_resumes(self):
        calls, log = self.run_event("  scan: scrub paused since Sunday\n", hot=False)
        self.assertEqual(calls, ["status rpool", "scrub -C rpool"])
        self.assertIn("below thresholds", log)

    def test_import_without_active_scrub_does_nothing(self):
        for status in (
            "  scan: none requested\n",
            "  scan: scrub repaired 0B in 01:00:00 with 0 errors on Sunday\n",
            "  scan: resilver in progress since Sunday\n",
        ):
            with self.subTest(status=status):
                calls, log = self.run_event(status)
                self.assertEqual(calls, ["status rpool"])
                self.assertEqual(log, "")

    def test_failed_import_status_does_not_change_scrub(self):
        calls, log = self.run_event(
            "  scan: scrub in progress since Sunday\n", status_exit=1
        )
        self.assertEqual(calls, ["status rpool"])
        self.assertEqual(log, "")

    def test_existing_start_and_resume_events_still_pause(self):
        for event in ("scrub_start", "scrub_resume"):
            with self.subTest(event=event):
                calls, _ = self.run_event("", event=event)
                self.assertEqual(calls, ["scrub -p rpool"])

    def test_existing_paused_event_still_resumes(self):
        calls, _ = self.run_event("", event="scrub_paused", hot=False)
        self.assertEqual(calls, ["scrub -C rpool"])


if __name__ == "__main__":
    unittest.main()
