# HeatWatch

Discord alerts for air or feels-like temperatures above your limit. Checks [Open-Meteo](https://open-meteo.com/) every 15 minutes. Best Match, ECMWF and GFS are model estimates, not home sensors. Any estimate above the limit triggers a heat alert; missing models block the all-clear. The cooling forecast requires two consecutive hourly points within the limit across all three feeds.

Use `~/heatwatch/setup.sh reading` to enter your own temperature for 30 minutes. This previews immediately; the running service checks it on its next cycle. A blank entry clears it. Local readings can raise an alert but never suppress a hotter estimate.

## Bureau of Meteorology observations (Australia)

Add `"bom_station": "IDN60801.94768"` to town.json (example only). Use the product and station code from your local BOM observation page filename without `.shtml`. Change it when moving; coordinates do not select a station. Run `./setup.sh preview` to confirm the name and timestamp. Restart if running.

This mode uses only [Bureau of Meteorology](https://www.bom.gov.au/) station observations and any manual report, instead of models. No forecast warnings. Data older than 45 minutes, blocked feeds or missing temperatures cannot trigger an all-clear. A station may differ from your home.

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
In BOM mode, `./setup.sh preview` and Discord alerts include the full weather summary and sampled daily extremes (not official daily maxima/minima). Use `./setup.sh raw > observations.json` to save the complete station response including metadata and history. Missing fields are shown as dashes, not zero.
