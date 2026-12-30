# HeatWatch

Discord alerts for air or feels-like temperatures above your limit. Checks [Open-Meteo](https://open-meteo.com/) every 15 minutes and reports changes, including a warning when the next hourly forecast exceeds your limit.

## Ubuntu Server (Python 3.9+, systemd)

```sh
git clone https://github.com/T-J-DEV/heatwatch.git ~/heatwatch
cd ~/heatwatch
cp -n town.example.json town.json
nano town.json
./setup.sh
```

Set your town name, coordinates, IANA timezone and Celsius limit. Preview first, then choose start. The hidden webhook prompt sends a test. For operation after logout, run `sudo loginctl enable-linger "$USER"` (account-wide).

Use `~/heatwatch/setup.sh` to check status, view logs or restart after edits. Stop disables autostart. Uninstall removes the service. Purge also deletes the local webhook and alert state; remove the folder separately to delete town settings and code.
