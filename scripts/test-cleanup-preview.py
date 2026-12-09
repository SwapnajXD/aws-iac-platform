import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("dev-cleanup-preview.py")
SPEC = importlib.util.spec_from_file_location("cleanup_preview", SCRIPT)
cleanup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cleanup)


class CleanupPreviewTests(unittest.TestCase):
    def test_raw_terraform_state_maps_addresses_without_exposing_values(self):
        state = {
            "resources": [
                {
                    "module": "module.vpc",
                    "mode": "managed",
                    "type": "aws_vpc",
                    "name": "this",
                    "instances": [{"attributes": {"id": "vpc-123", "arn": "arn:aws:ec2:region:account:vpc/vpc-123", "secret_value": "not returned"}}],
                }
            ]
        }
        result = cleanup.state_resource_addresses(state)
        self.assertEqual(result["vpc-123"], "module.vpc.aws_vpc.this")
        self.assertNotIn("secret_value", str(result))

    def test_show_json_state_shape_is_supported(self):
        state = {
            "values": {
                "root_module": {
                    "resources": [{"address": "aws_vpc.this", "values": {"id": "vpc-456"}}],
                    "child_modules": [],
                }
            }
        }
        self.assertEqual(cleanup.state_resource_addresses(state), {"vpc-456": "aws_vpc.this"})

    def test_backend_requires_aws_s3_native_locking(self):
        for backend, should_pass in (
            ({"type": "s3", "config": {"use_lockfile": True}}, True),
            ({"type": "s3", "config": {"use_lockfile": True, "endpoint": "http://hermes:4566"}}, False),
            ({"type": "s3", "config": {"use_lockfile": False}}, False),
        ):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "terraform.tfstate"
                path.write_text(json.dumps({"backend": backend}))
                if should_pass:
                    cleanup.verify_backend_metadata(path)
                else:
                    with self.assertRaises(SystemExit):
                        cleanup.verify_backend_metadata(path)


if __name__ == "__main__":
    unittest.main()
