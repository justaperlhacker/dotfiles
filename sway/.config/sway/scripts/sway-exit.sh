#!/usr/bin/env bash

case "$1" in
  lock)
    loginctl lock-session
    ;;
  logout)
    swaymsg exit
    ;;
  suspend)
    systemctl suspend
    ;;
  hibernate)
    systemctl hibernate
    ;;
  switch_user)
    dm-tool switch-to-greeter 2>/dev/null || notify-send "Switch user unavailable" "Install lightdm or use loginctl"
    ;;
  reboot)
    systemctl reboot
    ;;
  shutdown)
    systemctl poweroff
    ;;
  *)
    echo "Usage: $0 {lock|logout|suspend|hibernate|switch_user|reboot|shutdown}"
    ;;
esac

exit 0
