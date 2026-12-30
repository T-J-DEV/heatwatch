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
## Reports

Run `./setup.sh full` for the combined terminal briefing, or choose a menu item:

| Command | Output |
| --- | --- |
| `./setup.sh preview` | Current conditions and radar link |
| `./setup.sh forecast` | Hourly and seven-day outlook, cooldown, UV and daylight |
| `./setup.sh hazards` | Warnings and fire danger |
| `./setup.sh coast` | Coastal conditions and tide information |
| `./setup.sh radar` | Radar loop link and local `radar.gif` snapshot when configured |
| `./setup.sh history` | 24 hourly buckets of BOM station observations |

Set `radar` to the product ID from your local BOM radar loop (for example `IDR713` for Sydney). Check the timestamp on the image. Charts use the last available sample in each hour, so short peaks can differ from daily extremes. Neither radar images nor local settings are committed.

Reports run on demand, without posting to Discord. Background notifications require a configured webhook and running service. A polling service can miss changes; always follow official emergency instructions.

Forecast, UV and daylight are from Open-Meteo, separate from BOM station observations. Marine estimates use Open-Meteo Marine; tide times are approximate hourly extrema, not official predictions or navigation data.

Regional monitoring currently supports the NSW Hunter only. Set `"hazard_region": "greater_hunter"` and `"hazard_alerts": true` for changed regional BOM severe storm and heatwave warnings and NSW RFS High or higher fire danger or a total fire ban. Check warning maps for the actual affected area. Remove these settings when moving out of the region. No notification does not mean there is no danger.
