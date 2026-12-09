#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
VALID={"schema_version":1,"source_commit":"a"*40,"ansible_source_commit":"d"*40,"image_digest":"123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:"+"b"*64,"ansible_artifact_key":"releases/ansible/v1.0.0/ansible.tar.gz","ansible_artifact_sha256":"c"*64}

class ReleaseManifestTest(unittest.TestCase):
    def test_schema_contract_matches_validator_fields(self):
        schema=json.loads((ROOT/"schemas/release-manifest.schema.json").read_text())
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["required"]),set(VALID))
        self.assertEqual(schema["properties"]["schema_version"]["const"],1)

    def test_valid_manifest_and_tfvars_are_immutable(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest=Path(temp)/"release.json"; tfvars=Path(temp)/"release.tfvars.json"
            manifest.write_text(json.dumps(VALID))
            subprocess.run([sys.executable,str(ROOT/"scripts/validate-release-manifest.py"),str(manifest),"--tfvars",str(tfvars)],check=True,capture_output=True)
            values=json.loads(tfvars.read_text())
            self.assertEqual(values["app_image"],VALID["image_digest"])
            self.assertEqual(values["release_source_commit"],VALID["source_commit"])
            self.assertEqual(values["ansible_artifact_key"],VALID["ansible_artifact_key"])
            self.assertEqual(values["ecr_registry"],"123456789012.dkr.ecr.ap-south-1.amazonaws.com")
            self.assertEqual(values["ecr_repository_arn"],"arn:aws:ecr:ap-south-1:123456789012:repository/demo")

    def test_rejects_mutable_image_tag(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest=Path(temp)/"release.json"; manifest.write_text(json.dumps(dict(VALID,image_digest="nginx:latest")))
            result=subprocess.run([sys.executable,str(ROOT/"scripts/validate-release-manifest.py"),str(manifest)],capture_output=True)
            self.assertNotEqual(result.returncode,0)


    def test_terraform_inputs_derive_ecr_and_manifest_values(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest=Path(temp)/"release.json"
            inputs=Path(temp)/"inputs.json"
            output=Path(temp)/"aws.tfvars.json"
            manifest.write_text(json.dumps(VALID))
            inputs.write_text(json.dumps({"target":"aws","floci_mode":False,"environment":"dev","aws_region":"ap-south-1","project_name":"aws-iac-platform"}))
            env=dict(os.environ,ANSIBLE_ARTIFACT_BUCKET="private-artifacts")
            subprocess.run([sys.executable,str(ROOT/"scripts/render-release-tfvars.py"),str(inputs),str(manifest),str(output),"--environment","dev","--region","ap-south-1"],env=env,check=True,capture_output=True)
            values=json.loads(output.read_text())
            self.assertEqual(values["release_source_commit"],VALID["source_commit"])
            self.assertEqual(values["ansible_artifact_key"],VALID["ansible_artifact_key"])
            self.assertEqual(values["ecr_repository_arn"],"arn:aws:ecr:ap-south-1:123456789012:repository/demo")

    def test_rejects_floci_or_secret_bearing_environment_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest=Path(temp)/"release.json"; manifest.write_text(json.dumps(VALID))
            inputs=Path(temp)/"inputs.json"; output=Path(temp)/"out.json"
            for body in ({"target":"floci","floci_mode":True,"environment":"dev","aws_region":"ap-south-1"},{"target":"aws","floci_mode":False,"environment":"dev","aws_region":"ap-south-1","db_password":"unsafe"}):
                inputs.write_text(json.dumps(body))
                result=subprocess.run([sys.executable,str(ROOT/"scripts/render-release-tfvars.py"),str(inputs),str(manifest),str(output),"--environment","dev","--region","ap-south-1"],env=dict(os.environ,ANSIBLE_ARTIFACT_BUCKET="private-artifacts"),capture_output=True)
                self.assertNotEqual(result.returncode,0)

    def test_rejects_wrong_artifact_key_or_checksum(self):
        for change in ({"ansible_artifact_key":"latest.tar.gz"},{"ansible_artifact_sha256":"0"}):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temp:
                manifest=Path(temp)/"release.json"; manifest.write_text(json.dumps(dict(VALID,**change)))
                result=subprocess.run([sys.executable,str(ROOT/"scripts/validate-release-manifest.py"),str(manifest)],capture_output=True)
                self.assertNotEqual(result.returncode,0)

if __name__=="__main__": unittest.main()
