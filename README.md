# doctolib-checker
This little improvised python script is for anyone who books their doctor's appointment via [Doctolib](https://www.doctolib.de). Sometimes the next available appointment is several months away and you do not want to wait that long for your doctor's visit. But sometimes other patients cancel their appointments for various reasons and a free slot appears. This script automatically checks for these shortterm available appointments and notifies you on your pc/smartphone/tablet via [Apprise](https://github.com/caronc/apprise) (Pushover, Telegram, ntfy, Signal, Discord, E-Mail and [many more](https://github.com/caronc/apprise/wiki)) when there is a free slot before a specified date available. 

# Setup
This script has been tested with Python 3.11.9 and just needs the `pyyaml` and `apprise` packages:
- You can install the packages with `pip install pyyaml apprise` or `pip3 install pyyaml apprise`.

Furthermore, you will need to do some changes in the `config.yaml` for this script to work:
- The variables `run_in_loop` and `interval_in_seconds` are used in case you want to run this script in a `while`-loop. In this case `run_in_loop` should be `true`. `interval_in_seconds` specifies the interval in second the script will be executed. Alternatively, you can run this script via crontab. In this case you should put `"run_in_loop": false`
- `alive_check` and `hour_of_alive_check` are used to send a notification at one specific hour in the day in order to signal to you that the script is still running. So if you want this "alive check" to notify you everyday at 15 o'clock just put `"hour_of_alive_check": 15`

- `limit_date` is the latest date you want your appointment at, in the format of yyyy-mm-dd
- `start_date` is the date at which the script starts to look for appointments, also in the format of yyyy-mm-dd. If this date is in the past the current date will be chosen

- `limit` corresponds to the amount of days the script will check for appointments ahead of the `start_date`. Min. value is 2 and max. value is 15. 

- `url` is the Doctolib URL of your appointment overview. This one is a bit complicated but bear with me. There are better ways to this, I know, but this script is improvised :)
  - First of all you go to your preferred doctor and click through the menus to book an appointment until you can choose specific days and times for your appointment.
  - Then you go to the network monitor (Ctrl + Shift + E) and reload the page
  - Once you have done that you click on the last GET-Request and look to the right side of your window
  - Here you have to copy the URL of the GET-Request and paste it into the config file.
  - Then you prepare the link for formatting by replacing the part that looks like `start_date=2024-01-01&limit=15` with `start_date={start_date}&limit={limit}`.
- `apprise_urls` is a list of [Apprise URLs](https://github.com/caronc/apprise/wiki) that get notified in case a free appointment has been found. Each service has its own URL format, e.g.:
  - Pushover: `pover://user_key@api_token`
  - Telegram: `tgram://bot_token/chat_id`
  - ntfy: `ntfy://topic`

That was the setup. It is not as complicated as it looks ;) Have fun!

# Upgrading from the Pushover-only version
Your existing `config.yaml` keeps working without changes. The only thing you have to do is install Apprise (`pip install apprise`).

If your config still contains the old `pushover_credentials` block, the script automatically turns it into the matching Apprise URL:
```yaml
# old format, still supported
pushover_credentials:
  api_token: "token"
  user_key: "key"

# is treated exactly like
apprise_urls:
  - "pover://key@token"
```
You can also keep `pushover_credentials` and add `apprise_urls` for more services. Then you get notified on all of them. Switching to `apprise_urls` is recommended, because the old format may be removed in the future.

# Docker
A Docker image is built automatically by GitHub Actions on every push to `main` and on version tags (`v*`), for `linux/amd64` and `linux/arm64` (e.g. Raspberry Pi), and published as `ghcr.io/schlaurens/doctolib-checker`.

1. Set your settings as environment variables in `docker-compose.yml` (see table below) and keep `DOCTOLIB_RUN_IN_LOOP: "true"`. With `false`, the script exits after one check and Docker restarts it immediately, so you would hammer Doctolib with requests.
2. Adjust `TZ` in `docker-compose.yml` to your time zone, so `hour_of_alive_check` matches your local time.
3. Start it with `docker compose up -d` and look at the logs with `docker compose logs -f`.

Every setting from [Setup](#setup) has an environment variable: its name in upper case with the prefix `DOCTOLIB_`. Environment variables override the values from `config.yaml`; an empty variable counts as not set.

| `config.yaml` | Environment variable | Example |
| --- | --- | --- |
| `run_in_loop` | `DOCTOLIB_RUN_IN_LOOP` | `true` or `false` |
| `interval_in_seconds` | `DOCTOLIB_INTERVAL_IN_SECONDS` | `60` |
| `alive_check` | `DOCTOLIB_ALIVE_CHECK` | `true` or `false` |
| `hour_of_alive_check` | `DOCTOLIB_HOUR_OF_ALIVE_CHECK` | `15` |
| `limit_date` | `DOCTOLIB_LIMIT_DATE` | `2024-01-01` |
| `start_date` | `DOCTOLIB_START_DATE` | `2024-01-01` |
| `limit` | `DOCTOLIB_LIMIT` | `15` |
| `url` | `DOCTOLIB_URL` | see [Setup](#setup) |
| `apprise_urls` | `DOCTOLIB_APPRISE_URLS` | `pover://user_key@api_token, ntfy://topic` (several URLs separated by commas or spaces) |

In `docker-compose.yml`, a `$` in a value (e.g. in a password) has to be written as `$$`.

If you prefer a `config.yaml`, uncomment the `volumes` part in `docker-compose.yml` and remove the `DOCTOLIB_` variables, otherwise they override your `config.yaml`. You can also combine both, e.g. keep everything in `config.yaml` and only keep `DOCTOLIB_APPRISE_URLS` as environment variable. The old `pushover_credentials` can only be set in `config.yaml`.

To build the image yourself instead of pulling it, run `docker compose up -d --build`.

Your settings are passed in when the container starts and are never part of the image, so your credentials stay on your machine. The image contains Apprise and its dependencies; their license texts are included in the image under `/usr/local/lib/python3.14/site-packages/*.dist-info/`.
