# app_bash.sh (linux-apps-0260): deterministic GNU Bash 5.2.37 test for Incudela's Linux compat sandbox.
# Exercises Bash arrays, functions, arithmetic, [[ ]], command substitution, external pipeline,
# and an ungranted file read (/efi/incudela/bin/cat -> EACCES).
TR_BIN="${1:-/efi/incudela/docs/busybox-dyn}"
TR_ARG="${2:-tr}"
DENY_PATH="${3:-/efi/incudela/bin/cat}"
arr=(incudela linux compat)
add() { echo $(( $1 + $2 )); }
res=$(add 19 23)
joined="${arr[0]}-${arr[1]}-${arr[2]}"
if [ -n "$TR_ARG" ]; then
  up=$(echo "$joined" | "$TR_BIN" "$TR_ARG" a-z A-Z)
else
  up=$(echo "$joined" | "$TR_BIN" a-z A-Z)
fi
if [[ "$up" == INCUDELA-* ]]; then match=yes; else match=no; fi
if ! read -r _ < "$DENY_PATH" 2>/dev/null; then deny=ok; else deny=FAIL; fi
echo "bash-app: sum=$res up=$up match=$match deny=$deny"
