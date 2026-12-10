#!/usr/bin/env python3
"""Regression checks for the Floci EC2 user-data branch."""

import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "modules/compute/user_data.sh.tftpl"


def render(floci_mode: bool) -> str:
    source = TEMPLATE.read_text()
    values = {
        name: ("true" if name == "floci_mode" and floci_mode else "false" if name == "floci_mode" else "8080" if name == "app_port" else "test")
        for name in re.findall(r"(?<!\$)\$\{([A-Za-z_][A-Za-z0-9_]*)\}", source)
    }
    rendered = re.sub(
        r"(?<!\$)\$\{([A-Za-z_][A-Za-z0-9_]*)\}",
        lambda match: values[match.group(1)],
        source,
    )
    return rendered.replace("$${", "${")


class FlociBootstrapTests(unittest.TestCase):
    def test_rendered_floci_and_aws_scripts_have_valid_shell_syntax(self) -> None:
        for mode in (True, False):
            with self.subTest(floci_mode=mode):
                subprocess.run(["bash", "-n"], input=render(mode), text=True, check=True)

    def test_floci_bootstrap_is_logged_idempotent_and_health_checked(self) -> None:
        script = render(True)
        floci_start = script.index('if [ "true" = "true" ]; then')
        floci_end = script.index("dnf install -y awscli-2 ansible-core", floci_start)
        floci = script[floci_start:floci_end]

        self.assertIn("set -Eeuo pipefail", script)
        self.assertIn("exec > >(tee --output-error=warn-nopipe -a /var/log/user-data.log)", script)
        self.assertNotIn("tee -a /var/log/user-data.log | logger", script)
        self.assertIn("dnf install -y nginx", floci)
        self.assertIn("mv /etc/nginx/conf.d/floci-app.conf.tmp /etc/nginx/conf.d/floci-app.conf", floci)
        self.assertIn("nginx -t", floci)
        self.assertIn("nginx -s reload", floci)
        self.assertIn("nginx\n", floci)
        self.assertIn("http://127.0.0.1:8080/", floci)
        self.assertIn("after 30 attempts", floci)
        self.assertNotIn("systemctl", floci)

    def test_pipefail_survives_a_closed_console_consumer(self) -> None:
        subprocess.run(
            [
                "bash",
                "-c",
                "set -o pipefail; printf 'bootstrap\\n' | "
                "tee --output-error=warn-nopipe /dev/null | head -c 0",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )

    def test_aws_ansible_path_remains_present(self) -> None:
        script = render(False)
        self.assertIn("dnf install -y awscli-2 ansible-core", script)
        self.assertIn("ansible-playbook playbooks/bootstrap.yml", script)
        self.assertIn("tee --output-error=warn-nopipe -a /var/log/ansible-deployment.log", script)


if __name__ == "__main__":
    unittest.main()
