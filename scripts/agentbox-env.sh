root="${AGENTBOX_WORK_ROOT:-/work}"
for env_file in "$root"/*/.agentbox/.env; do
  [ -f "$env_file" ] || continue
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      ''|'#'*) continue ;;
    esac
    key="${line%%=*}"
    case "$key" in
      ''|*[!A-Za-z0-9_]*) continue ;;
    esac
    # a project must not hijack process/environment integrity — model keys
    # and API tokens are the contract, PATH-shaping variables are not
    case "$key" in
      PATH|LD_PRELOAD|LD_LIBRARY_PATH|PYTHONHOME|PYTHONPATH|SHELL|HOME|USER|LOGNAME|IFS|PS1) continue ;;
    esac
    value="${line#*=}"
    export "$key=$value"
  done < "$env_file"
done
