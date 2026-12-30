#!/bin/bash
set -eu
umask 077
cd "$(dirname "$0")"
unit=$HOME/.config/systemd/user/heatwatch.service
ctl(){ systemctl --user "$@"; }
configure(){
  read -rsp 'Discord webhook (hidden; sends one test): ' hook
  printf '\n'
  printf '%s\n' "$hook" | python3 watch.py --test --stdin || { printf 'Test failed. Existing settings unchanged.\n'; return 1; }
  tmp=$(mktemp .hook.XXXXXX)
  printf '%s\n' "$hook" > "$tmp"
  mv -f "$tmp" .webhook
}
case ${1:-menu} in
 menu)
  printf '\nHeatWatch | %s\n' "$(pwd)"
  PS3='Choose a number: '
  select choice in preview start status stop restart logs webhook test uninstall purge quit reading raw full forecast hazards coast radar history; do
    case $choice in quit) exit;; '') continue;; *) bash setup.sh "$choice" || printf 'Action failed.\n';; esac
  done;;
 reading) read -rp "Local temperature °C (valid 30 minutes, blank clears): " value; python3 watch.py --reading "$value";;
 full|forecast|hazards|coast|radar|history) python3 watch.py "--$1";;
 raw) python3 watch.py --raw;;
 preview) python3 watch.py --preview;;
 webhook) configure;;
 test) python3 watch.py --test;;
 start|restart)
  [[ $PWD == "$HOME/heatwatch" ]] || { printf 'Place this folder at ~/heatwatch first.\n'; exit 1; }
  if [[ ! -s .webhook ]]; then configure; fi
  mkdir -p "${unit%/*}"
  install -m 600 heatwatch.service "$unit"
  ctl daemon-reload
  ctl enable heatwatch.service
  ctl "$1" heatwatch.service
  ctl is-active heatwatch.service
  if [[ $(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null || true) != yes ]]; then printf 'For startup before login and after logout run: sudo loginctl enable-linger "%s"\n' "$(id -un)"; fi;;
 status) if [[ -f $unit ]]; then ctl is-enabled heatwatch.service || :; ctl is-active heatwatch.service || :; else printf 'Not installed\n'; fi;;
 logs) journalctl --user -u heatwatch.service -n 20 --no-pager;;
 stop|uninstall|purge)
  if [[ $1 == purge ]]; then read -rp 'Remove service and erase saved webhook and alert history? Type YES: ' confirm; [[ $confirm == YES ]] || exit 0; fi
  if [[ -f $unit ]]; then
    ctl disable --now heatwatch.service
    if [[ $1 != stop ]]; then rm -f "$unit"; ctl daemon-reload; fi
  fi
  if [[ $1 == purge ]]; then rm -f .webhook state.json state.tmp reading.json reading.tmp radar.gif radar.tmp .hook.??????; fi
  printf 'Monitoring off. Application folder retained.\n';;
 *) printf 'Run bash setup.sh for options.\n'; exit 2;;
esac