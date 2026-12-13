#!/usr/bin/env bash
# RunPod helpers for cloud_render.sh (sourced), and a small CLI for checking on the account:
#
#   cloud_runpod.sh pods                  # every pod on the account (there should be none between jobs)
#   cloud_runpod.sh gpus                  # Secure Cloud GPU types: price per hour and stock
#   cloud_runpod.sh balance               # balance and current spend per hour
#   cloud_runpod.sh terminate <pod id>    # terminate one pod and confirm it is gone
#   cloud_runpod.sh terminate gw          # terminate every pod named gw-* (cloud_render.sh's pods)
#   cloud_runpod.sh stock                 # per data centre with network storage: which of the
#                                         # job GPUs are in stock right now
#   cloud_runpod.sh volumes               # network volumes
#   cloud_runpod.sh volume-create <data centre> <GB>   # creates gw-cine and records it in
#                                         # ~/.config/runpod/gw_volume for cloud_render.sh
#   cloud_runpod.sh volume-delete <volume id>
#
# GraphQL only (api.runpod.io; rest.runpod.io doesn't resolve from homebox). The API key never
# appears on a command line, in the environment or in a file here: curl reads the ready-made
# header file ~/.config/runpod/auth_header (mode 600, "Authorization: Bearer <key>").

RP_AUTH=${RP_AUTH:-$HOME/.config/runpod/auth_header}
RP_API=https://api.runpod.io/graphql
RP_POD_FIELDS='id name desiredStatus costPerHr imageName machine { gpuDisplayName location dataCenterId } runtime { uptimeInSeconds ports { ip isIpPublic privatePort publicPort type } }'

_rp_post() {  # _rp_post <retry: 0|1> <query> [variables json]
  local retry=() body resp vars=${3:-}
  [ -n "$vars" ] || vars='{}'
  [ "$1" = 1 ] && retry=(--retry 4 --retry-all-errors --retry-delay 3)
  body=$(jq -cn --arg q "$2" --argjson v "$vars" '{query: $q, variables: $v}')
  resp=$(printf '%s' "$body" | curl -sS --max-time 60 "${retry[@]}" -H @"$RP_AUTH" \
    -H 'Content-Type: application/json' "$RP_API" --data-binary @-) || return 1
  printf '%s\n' "$resp"
  if jq -e '.errors | length > 0' <<<"$resp" >/dev/null 2>&1; then
    jq -r '.errors[] | "[runpod] \(.message) (\(.extensions.code // "?"))"' <<<"$resp" >&2
    return 2
  fi
}
rp_query() { _rp_post 1 "$@"; }    # read-only: retried
rp_mutate() { _rp_post 0 "$@"; }   # never retried (a retried deploy could start a second pod)

rp_balance() { rp_query 'query { myself { clientBalance currentSpendPerHr spendLimit } }' | jq -c '.data.myself'; }

rp_pods() {  # one line per pod: id, name, status, $/h, GPU, uptime
  rp_query "query { myself { pods { $RP_POD_FIELDS } } }" |
    jq -r '.data.myself.pods[] | [.id, .name, .desiredStatus, .costPerHr, (.machine.gpuDisplayName // "?"), "\(.runtime.uptimeInSeconds // 0)s"] | @tsv'
}

rp_pod() { rp_query "query Pod(\$i: PodFilter) { pod(input: \$i) { $RP_POD_FIELDS } }" "$(jq -cn --arg id "$1" '{i: {podId: $id}}')" | jq -c '.data.pod'; }

rp_gpus() {  # Secure Cloud only: id, VRAM, $/h, stock
  rp_query 'query { gpuTypes { id memoryInGb secureCloud securePrice lowestPrice(input: {gpuCount: 1, secureCloud: true}) { uninterruptablePrice stockStatus } } }' |
    jq -r '.data.gpuTypes[] | select(.secureCloud) | [.id, "\(.memoryInGb)GB", "$\(.securePrice)/h", (.lowestPrice.stockStatus // "none")] | @tsv' | sort -t$'\t' -k3,3V
}

rp_deploy() {  # rp_deploy <name> <gpu type id> <input json fragment> -> pod json; Secure Cloud only, always
  local input
  input=$(jq -cn --arg name "$1" --arg gpu "$2" --argjson extra "$3" \
    '{name: $name, gpuTypeId: $gpu, gpuCount: 1, cloudType: "SECURE", supportPublicIp: true, startSsh: true} + $extra | .cloudType = "SECURE"')
  rp_mutate "mutation Deploy(\$i: PodFindAndDeployOnDemandInput) { podFindAndDeployOnDemand(input: \$i) { id name costPerHr machineId machine { gpuDisplayName location dataCenterId } } }" \
    "$(jq -cn --argjson i "$input" '{i: $i}')" | jq -c '.data.podFindAndDeployOnDemand'
}

rp_terminate() {  # rp_terminate <pod id>: terminate, then poll until the API no longer knows the pod
  local id=$1 i out
  for i in 1 2 3 4 5; do
    out=$(rp_mutate "mutation T(\$i: PodTerminateInput!) { podTerminate(input: \$i) }" "$(jq -cn --arg id "$id" '{i: {podId: $id}}')" 2>&1) && break
    grep -q POD_NOT_FOUND <<<"$out" && break
    echo "[runpod] terminate $id failed (attempt $i): $out" >&2
    sleep 5
  done
  for i in $(seq 1 24); do
    [ "$(rp_pod "$id" 2>/dev/null)" = null ] && { echo "[runpod] pod $id terminated" >&2; return 0; }
    sleep 5
  done
  echo "[runpod] WARNING: pod $id still exists after terminate; check with cloud_runpod.sh pods" >&2
  return 1
}

rp_volumes() { rp_query 'query { myself { networkVolumes { id name size dataCenterId } } }' | jq -r '.data.myself.networkVolumes[] | [.id, .name, "\(.size)GB", .dataCenterId] | @tsv'; }

rp_stock() {  # data centres with network storage: the job GPUs (and the 5090) that are in stock
  rp_query 'query { dataCenters { id storageSupport gpuAvailability { gpuTypeId stockStatus available } } }' |
    jq -r '.data.dataCenters[] | select(.storageSupport) | [.id, ([.gpuAvailability[]? | select(.available and (.gpuTypeId | test("4090|5090|L40S|6000 Ada")))
      | "\(.gpuTypeId | sub("NVIDIA "; "") | sub("GeForce "; "") | sub(" Generation"; "")) \(.stockStatus)"] | join(", "))] | @tsv' | awk -F'\t' '$2 != ""'
}

rp_ssh_endpoint() {  # rp_ssh_endpoint <pod json> -> "ip port" of public 22/tcp, or nothing
  jq -r '.runtime.ports[]? | select(.privatePort == 22 and .isIpPublic and .type == "tcp") | "\(.ip) \(.publicPort)"' <<<"$1" | head -1
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  set -euo pipefail
  case ${1:-} in
    pods) rp_pods; echo "$(rp_pods | grep -c . || true) pod(s)" >&2 ;;
    gpus) rp_gpus | column -t -s$'\t' ;;
    balance) rp_balance ;;
    terminate)
      [ -n "${2:-}" ] || { echo "usage: $0 terminate <pod id>|gw" >&2; exit 2; }
      if [ "$2" = gw ]; then
        rp_pods | awk -F'\t' '$2 ~ /^gw-/ {print $1}' | while read -r id; do rp_terminate "$id"; done
      else rp_terminate "$2"; fi ;;
    stock) rp_stock | column -t -s$'\t' ;;
    volumes) rp_volumes ;;
    volume-create)
      [ -n "${3:-}" ] || { echo "usage: $0 volume-create <data centre> <GB>" >&2; exit 2; }
      v=$(rp_mutate 'mutation C($i: CreateNetworkVolumeInput!) { createNetworkVolume(input: $i) { id name size dataCenterId } }' \
        "$(jq -cn --arg dc "$2" --argjson gb "$3" '{i: {name: "gw-cine", size: $gb, dataCenterId: $dc}}')" | jq -c '.data.createNetworkVolume')
      echo "$v"
      jq -r '"\(.id) \(.dataCenterId)"' <<<"$v" >"$HOME/.config/runpod/gw_volume"
      echo "recorded in ~/.config/runpod/gw_volume" >&2 ;;
    volume-delete)
      [ -n "${2:-}" ] || { echo "usage: $0 volume-delete <volume id>" >&2; exit 2; }
      rp_mutate 'mutation D($i: DeleteNetworkVolumeInput!) { deleteNetworkVolume(input: $i) }' "$(jq -cn --arg id "$2" '{i: {id: $id}}')" >/dev/null
      if [ "$(cut -d' ' -f1 "$HOME/.config/runpod/gw_volume" 2>/dev/null)" = "$2" ]; then rm -f "$HOME/.config/runpod/gw_volume"; fi
      echo "deleted $2" >&2 ;;
    *) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
  esac
fi
