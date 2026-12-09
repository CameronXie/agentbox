# Re-running the profile is a refresh: every key the previous merge set goes
# back to what it was before that merge. A key removed from a file does not
# linger in an already-open shell, and an operator's own key, overridden by a
# project, returns when the override goes. The saved copies are shell
# variables, never exported, and named so that no project file can set one:
# the allow list below takes none of their names.
for key in ${AGENTBOX_MERGED_KEYS:-}; do
  previous="AGENTBOX_PREVIOUS_${key}_VALUE"
  eval "was_set=\${$previous+set}"
  if [ -n "$was_set" ]; then
    eval "export \"$key=\$$previous\""
  else
    unset "$key"
  fi
  unset "$previous"
done
AGENTBOX_MERGED_KEYS=""

root="${AGENTBOX_WORK_ROOT:-/work}"
for env_file in "$root"/*/.agentbox/.env; do
  [ -f "$env_file" ] || continue
  skipped=""
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      ''|'#'*) continue ;;
    esac
    key="${line%%=*}"
    case "$key" in
      ''|*[!A-Za-z0-9_]*) continue ;;
    esac
    # a project's env carries model keys and API tokens, and nothing else.
    # A name that shapes process integrity (PATH, LD_PRELOAD, BASH_ENV, ...)
    # would let a repo run code in every shell without a prompt, and a deny
    # list always misses one — so this is an allow list. Extend it here.
    case "$key" in
      OPENAI_*|ANTHROPIC_*|GOOGLE_*|GEMINI_*|AWS_*|AZURE_*|GROQ_*|DEEPSEEK_*|MISTRAL_*|OPENROUTER_*|COHERE_*|TOGETHER_*|XAI_*|CEREBRAS_*|PERPLEXITY_*|FIREWORKS_*|REPLICATE_*|HUGGINGFACE_*|VOYAGE_*|*_API_KEY|*_TOKEN|*_SECRET) ;;
      *) skipped="${skipped:+$skipped }$key"; continue ;;
    esac
    value="${line#*=}"
    # only the first file to set a key saves what was there before it, so
    # the undo above restores each key exactly once
    case " $AGENTBOX_MERGED_KEYS " in
      *" $key "*) ;;
      *)
        previous="AGENTBOX_PREVIOUS_${key}_VALUE"
        eval "was_set=\${$key+set}"
        if [ -n "$was_set" ]; then
          eval "$previous=\$$key"
        else
          unset "$previous"
        fi
        AGENTBOX_MERGED_KEYS="${AGENTBOX_MERGED_KEYS:+$AGENTBOX_MERGED_KEYS }$key"
        ;;
    esac
    export "$key=$value"
  done < "$env_file"
  # silence here would cost a user an afternoon: name what was not merged
  if [ -n "$skipped" ]; then
    echo "agentbox: warning: $env_file: skipped key(s) that are not model keys or tokens: $skipped" >&2
  fi
done
