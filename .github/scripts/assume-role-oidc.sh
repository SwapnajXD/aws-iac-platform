#!/usr/bin/env bash
set -euo pipefail
: "${AWS_ROLE_ARN:?Set AWS_ROLE_ARN in the protected GitHub environment}"
: "${ACTIONS_ID_TOKEN_REQUEST_URL:?GitHub OIDC is unavailable}"
: "${ACTIONS_ID_TOKEN_REQUEST_TOKEN:?GitHub OIDC is unavailable}"
response=$(curl --fail --silent --show-error \
  -H "Authorization: bearer ${ACTIONS_ID_TOKEN_REQUEST_TOKEN}" \
  "${ACTIONS_ID_TOKEN_REQUEST_URL}&audience=sts.amazonaws.com")
web_token=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["value"])' <<<"$response")
credentials=$(aws sts assume-role-with-web-identity \
  --role-arn "$AWS_ROLE_ARN" \
  --role-session-name "github-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}" \
  --web-identity-token "$web_token" --duration-seconds 3600 --output json)
credentials_file=$(mktemp)
trap 'rm -f "$credentials_file"' EXIT
chmod 600 "$credentials_file"
printf '%s' "$credentials" > "$credentials_file"
python3 - "$GITHUB_ENV" "$credentials_file" <<'PY'
import json,sys
path=sys.argv[1]
with open(sys.argv[2]) as source:
    c=json.load(source)["Credentials"]
with open(path,"a") as f:
    for key, value in (("AWS_ACCESS_KEY_ID",c["AccessKeyId"]),("AWS_SECRET_ACCESS_KEY",c["SecretAccessKey"]),("AWS_SESSION_TOKEN",c["SessionToken"])):
        f.write(f"{key}={value}\n")
PY
unset response web_token credentials
