#!/usr/bin/env python3
"""Offline, evidence-checked Floci 2.6.0 catalog extension. Never contacts a registry."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

import yaml

from floci_image_evidence import verify_image

ROOT = Path(__file__).resolve().parents[1]
BUNDLED = ROOT / 'floci/2.6.0/image-catalog.yaml'
BUNDLED_SHA256 = '96868c5354a79ad786f06d3aa091823fca61c041b6ebd3287f8e4bd7c44f4946'
IMAGE = r'ghcr\.io/swapnajxd/deploylab@sha256:[0-9a-f]{64}'
SHA = r'[0-9a-f]{40}'
DIGEST = r'sha256:[0-9a-f]{64}'
FIELDS = {'image_digest', 'source_commit', 'version', 'build_time', 'architecture', 'image_id'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_release(release):
    require(isinstance(release, dict) and set(release) == FIELDS, 'invalid Floci release fields')
    require(all(isinstance(value, str) for value in release.values()), 'release values must be strings')
    require(re.fullmatch(IMAGE, release['image_digest']), 'only digest-pinned DeployLab GHCR images are supported')
    require(re.fullmatch(SHA, release['source_commit']), 'invalid source commit')
    require(re.fullmatch(DIGEST, release['image_id']), 'invalid image configuration ID')
    require(release['version'] == 'v0.0.0-sha.' + release['source_commit'], 'version/commit mismatch')
    require(release['architecture'] == 'amd64', 'initial adapter supports the published linux/amd64 release only')
    stamp = datetime.fromisoformat(release['build_time'].replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and stamp.utcoffset().total_seconds() == 0, 'build_time must be UTC')
    return release


def verify_evidence(release, inspected, run, manifest=None):
    require(isinstance(release, dict), 'release evidence must be an object')
    require(isinstance(inspected, list) and len(inspected) == 1, 'provide one docker image inspect result')
    image = inspected[0]
    normalized = {key: release[key] for key in FIELDS - {'architecture'}}
    normalized['architecture'] = image.get('Architecture')
    validate_release(normalized)
    verify_image(normalized, inspected, manifest)
    require(run.get('status') == 'completed' and run.get('conclusion') == 'success', 'CI run must have succeeded')
    require(run.get('event') == 'push' and run.get('head_branch') == 'main', 'CI run must be a main push')
    require(run.get('head_sha') == normalized['source_commit'], 'CI commit mismatch')
    require(run.get('repository', {}).get('full_name', '').lower() == 'swapnajxd/deploylab', 'wrong CI repository')
    require(run.get('path') == '.github/workflows/ci.yml' and type(run.get('id')) is int and run['id'] > 0, 'wrong CI workflow/run')
    return normalized


def ami_id(release):
    identity = release['image_digest'] + '|linux/' + release['architecture']
    return 'ami-' + hashlib.sha256(identity.encode()).hexdigest()[:17]


def entry(release):
    validate_release(release)
    return {
        'imageId': ami_id(release), 'dockerImage': release['image_digest'],
        'name': 'deploylab-' + release['source_commit'],
        'description': 'Floci-only DeployLab immutable release; not an AWS AMI',
        'architecture': 'x86_64', 'creationDate': release['build_time'],
        'guestRuntime': 'minimal', 'cloudInit': False,
        'provenance': json.dumps(release, sort_keys=True, separators=(',', ':')),
    }


def catalog(release, previous=None):
    raw = BUNDLED.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == BUNDLED_SHA256, 'bundled Floci 2.6.0 catalog checksum mismatch')
    base = yaml.safe_load(raw)
    result = base if previous is None else previous
    require(isinstance(result, dict) and set(result) == set(base), 'invalid previous catalog structure')
    require(result['defaultDockerImage'] == base['defaultDockerImage'], 'bundled default changed')
    require(isinstance(result['images'], list) and result['images'][:len(base['images'])] == base['images'], 'bundled catalog entries were changed or removed')
    seen = set()
    for index, image in enumerate(result['images']):
        require(isinstance(image, dict), 'invalid image entry')
        for name in [image['imageId']] + image.get('aliases', []):
            require(name not in seen, 'catalog ID/alias collision')
            seen.add(name)
        if index >= len(base['images']):
            require(image == entry(json.loads(image['provenance'])), 'previous release mapping changed')
    addition = entry(release)
    matching = next((image for image in result['images'] if image['imageId'] == addition['imageId']), None)
    if matching is not None:
        require(matching == addition, 'immutable release mapping collision')
    else:
        require(addition['imageId'] not in seen, 'AMI ID collides with an alias')
        result = dict(result, images=result['images'] + [addition])
    return result


def render_startup(release, region):
    import base64
    require(re.fullmatch(r'[a-z]{2}(?:-[a-z0-9]+)+-[0-9]+', region), 'invalid region')
    payload = dict(validate_release(release), region=region)
    template = (ROOT / 'modules/compute/floci_deploylab.py.tftpl').read_text()
    return template.replace('${release_b64}', base64.b64encode(json.dumps(payload, sort_keys=True).encode()).decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', required=True, type=Path, help='DeployLab GHCR publisher release.json')
    parser.add_argument('--image-inspect', required=True, type=Path)
    parser.add_argument('--image-manifest', type=Path, help='unaltered registry manifest bytes; required for manifest-based Docker IDs')
    parser.add_argument('--ci-run', required=True, type=Path, help='reviewed GitHub Actions run JSON; not fetched here')
    history = parser.add_mutually_exclusive_group(required=True)
    history.add_argument('--previous-catalog', type=Path)
    history.add_argument('--initial-catalog', action='store_true', help='explicit first catalog only; subsequent releases require --previous-catalog')
    parser.add_argument('--region', default='ap-south-1')
    parser.add_argument('--output-dir', required=True, type=Path, help='new directory; never overwritten')
    args = parser.parse_args()
    try:
        manifest = args.image_manifest.read_bytes() if args.image_manifest else None
        release = verify_evidence(json.loads(args.release.read_text()), json.loads(args.image_inspect.read_text()), json.loads(args.ci_run.read_text()), manifest)
        previous = yaml.safe_load(args.previous_catalog.read_text()) if args.previous_catalog else None
        generated = yaml.safe_dump(catalog(release, previous), sort_keys=False)
        startup = render_startup(release, args.region)
        compile(startup, 'floci-user-data.py', 'exec')
        selected = dict(release, ami_id=ami_id(release))
        outputs = {'image-catalog.yaml': generated, 'user-data.py': startup,
                   'release.json': json.dumps(selected, sort_keys=True, indent=2) + '\n',
                   'dev.tfvars.json': json.dumps({'floci_deploylab': selected}, sort_keys=True, indent=2) + '\n'}
        if manifest is not None:
            outputs['image-manifest.json'] = manifest.decode('utf-8')
        args.output_dir.mkdir(parents=True, exist_ok=False)
        for name, content in outputs.items():
            (args.output_dir / name).write_text(content)
        checksums = ''.join(hashlib.sha256(content.encode()).hexdigest() + '  ' + name + '\n' for name, content in sorted(outputs.items()))
        (args.output_dir / 'SHA256SUMS').write_text(checksums)
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as error:
        print('Floci release rejected: ' + str(error), file=sys.stderr)
        return 1
    print('Generated ' + ami_id(release) + '; runtime security acceptance is still required')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
