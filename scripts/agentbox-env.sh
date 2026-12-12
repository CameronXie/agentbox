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

cr="$(printf '\r')"
root="${AGENTBOX_WORK_ROOT:-/work}"
for env_file in "$root"/*/.agentbox/.env; do
  [ -f "$env_file" ] || continue
  skipped=""
  malformed=""
  lineno=0
  while IFS= read -r line || [ -n "$line" ]; do
    lineno=$((lineno + 1))
    line="${line%"$cr"}"
    trimmed="${line#"${line%%[![:space:]]*}"}"
    case "$trimmed" in
      ''|'#'*) continue ;;
    esac
    case "$line" in
      *=*) ;;
      *) malformed="${malformed:+$malformed, }line $lineno"; continue ;;
    esac
    key="${line%%=*}"
    case "$key" in
      ''|[0-9]*|*[!A-Za-z0-9_]*) malformed="${malformed:+$malformed, }line $lineno"; continue ;;
    esac
    # a project's env carries model keys, API tokens, and opencode's inline
    # config (OPENCODE_CONFIG_CONTENT — its only env var for model selection
    # and custom providers). A name that shapes process integrity (PATH,
    # LD_PRELOAD, BASH_ENV, ...) would let a repo run code in every shell
    # without a prompt, and a deny list always misses one — so this is an
    # allow list. Keep in sync with agentbox.validation.PROJECT_ENV_ALLOW_PATTERNS.
    case "$key" in
      OPENCODE_CONFIG_CONTENT|OPENAI_*|ANTHROPIC_*|GOOGLE_*|GEMINI_*|AWS_*|AZURE_*|GROQ_*|DEEPSEEK_*|MISTRAL_*|OPENROUTER_*|COHERE_*|TOGETHER_*|XAI_*|CEREBRAS_*|PERPLEXITY_*|FIREWORKS_*|REPLICATE_*|HUGGINGFACE_*|VOYAGE_*|*_API_KEY|*_TOKEN|*_SECRET) ;;
      *)
        case " $skipped " in
          *" $key "*) ;;
          *) skipped="${skipped:+$skipped }$key" ;;
        esac
        continue
        ;;
    esac
    value="${line#*=}"
    # match Docker Compose env_file quoting so single-line JSON wrapped in
    # matching outer quotes ('{...}' or "{...}") exports clean JSON
    case "$value" in
      "'"*"'") value="${value#\'}" ; value="${value%\'}" ;;
      '"'*'"') value="${value#\"}" ; value="${value%\"}" ;;
    esac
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
    echo "agentbox: warning: $env_file: skipped key(s) outside the allow list: $skipped (put other env vars in ~/.config/agentbox/env or the instance .env)" >&2
  fi
  if [ -n "$malformed" ]; then
    echo "agentbox: warning: $env_file: ignored malformed line(s): $malformed (expected KEY=VALUE)" >&2
  fi
done
unset cr root env_file skipped malformed lineno line trimmed key value previous was_set
