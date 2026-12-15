#!/usr/bin/env python3
"""Read-only verification of classic/config IDs and containerd/manifest IDs."""
import hashlib
import json
from pathlib import Path
import re
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_image(release, inspected, manifest=None):
    require(isinstance(inspected, list) and len(inspected) == 1, 'provide one docker image inspect result')
    image = inspected[0]
    reference = release['image_digest']
    require(re.fullmatch(r'ghcr\.io/swapnajxd/deploylab@sha256:[0-9a-f]{64}', reference), 'invalid GHCR reference')
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', release['image_id']), 'invalid publisher configuration ID')
    require(image.get('Os') == 'linux' and image.get('Architecture') == 'amd64', 'image platform mismatch')
    require(reference in image.get('RepoDigests', []), 'inspect does not establish the GHCR digest')
    digest = reference.split('@', 1)[1]
    if manifest is not None:
        require('sha256:' + hashlib.sha256(manifest).hexdigest() == digest, 'raw registry manifest digest mismatch')
        document = json.loads(manifest)
        require(document.get('schemaVersion') == 2 and document.get('mediaType') in (
            'application/vnd.docker.distribution.manifest.v2+json', 'application/vnd.oci.image.manifest.v1+json'), 'expected a single-platform image manifest')
        require(document.get('config', {}).get('digest') == release['image_id'], 'registry/publisher configuration digest mismatch')
    if image.get('Id') != release['image_id']:
        require(manifest is not None, 'manifest-based Docker IDs require authentic --image-manifest evidence')
        require(image.get('Id') == digest and image.get('Descriptor', {}).get('digest') == digest,
                'Docker ID matches neither the publisher config nor verified manifest')
    config = image['Config']
    require(config.get('User') == '10001:10001' and config.get('WorkingDir') == '/app', 'unexpected runtime user/workdir')
    require(config.get('Cmd') == ['python', '-m', 'deploylab'] and not config.get('Entrypoint'), 'unexpected startup contract')
    env = dict(item.split('=', 1) for item in config['Env'])
    labels = config['Labels']
    for field, env_key, label_key in [('version', 'APP_VERSION', 'version'), ('source_commit', 'GIT_SHA', 'revision'), ('build_time', 'BUILD_TIME', 'created')]:
        require(env.get(env_key) == release[field] == labels.get('org.opencontainers.image.' + label_key), 'baked metadata mismatch: ' + field)
    return image['Id']


if __name__ == '__main__':
    try:
        require(len(sys.argv) in (3, 4), 'usage: floci_image_evidence.py RELEASE INSPECT [RAW_MANIFEST]')
        release, inspected = [json.loads(Path(path).read_text()) for path in sys.argv[1:3]]
        manifest = Path(sys.argv[3]).read_bytes() if len(sys.argv) == 4 else None
        print(verify_image(release, inspected, manifest))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Image evidence rejected: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
