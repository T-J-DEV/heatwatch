# HeatWatch

Discord alerts for air or feels-like temperatures above your limit. Checks [Open-Meteo](https://open-meteo.com/) every 15 minutes. Best Match, ECMWF and GFS are model estimates, not home sensors. Any estimate above the limit triggers a heat alert; missing models block the all-clear. The cooling forecast requires two consecutive hourly points within the limit across all three feeds.

Use `~/heatwatch/setup.sh reading` to enter your own temperature for 30 minutes. This previews immediately; the running service checks it on its next cycle. A blank entry clears it. Local readings can raise an alert but never suppress a hotter estimate.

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