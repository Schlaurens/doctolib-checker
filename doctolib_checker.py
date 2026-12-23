import datetime
import json
import logging
import os
import pathlib
import time
import urllib
import urllib.request

import apprise
import yaml

# also shows Apprise's own messages, e.g. why a URL is invalid or a notification failed
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def env_bool(value):
    if value.lower() not in ("true", "false"):
        raise ValueError
    return value.lower() == "true"


# load config.yaml, optional when everything is set via environment variables
config_file = pathlib.Path(__file__).parent.resolve() / "config.yaml"
config = (yaml.safe_load(config_file.read_text()) or {}) if config_file.is_file() else {}

# every setting can be set or overridden by an environment variable, e.g. limit_date -> DOCTOLIB_LIMIT_DATE
settings = {
    "run_in_loop": env_bool,
    "interval_in_seconds": int,
    "alive_check": env_bool,
    "hour_of_alive_check": int,
    "limit_date": str,
    "start_date": str,
    "limit": str,
    "url": str,
    "apprise_urls": str,
}
for key, convert in settings.items():
    # empty counts as unset, so compose files can list every variable
    if value := os.environ.get(f"DOCTOLIB_{key.upper()}"):
        try:
            config[key] = convert(value)
        except ValueError:
            raise SystemExit(f"DOCTOLIB_{key.upper()}: invalid value {value!r}")
    # apprise_urls is checked below, it may come from the old pushover_credentials instead
    if key not in config and key != "apprise_urls":
        raise SystemExit(f"missing setting: {key} in config.yaml or DOCTOLIB_{key.upper()}")

# yyyy-mm-dd
limit_date = config["limit_date"]
start_date = config["start_date"]

# max number of days in advance
limit = config["limit"]

# the url to fetch the data from. The start_date and limit will be replaced by the actual values
url = config["url"].format_map({"start_date": start_date, "limit": limit})


# notification targets, see https://github.com/caronc/apprise/wiki
notifier = apprise.Apprise()
# a list from config.yaml, or one string (DOCTOLIB_APPRISE_URLS) that Apprise splits at commas and spaces
urls_valid = notifier.add(config.get("apprise_urls") or [])
# keep configs from before the Apprise switch working
if config.get("pushover_credentials"):
    urls_valid &= notifier.add("pover://{user_key}@{api_token}".format_map(config["pushover_credentials"]))
if not urls_valid or len(notifier) == 0:
    raise SystemExit("apprise_urls is empty or contains an invalid URL")


def send_notification(message):
    """Send a notification to all configured Apprise URLs, return whether all of them got it"""

    # log on one line, the messages contain line breaks
    one_line = " ".join(message.split())
    if notifier.notify(body=message):
        logging.info(f"Notification sent: {one_line}")
        return True
    logging.warning(f"Notification could not be sent to all targets: {one_line}")
    return False


def get_closest_available_time_slot(json_data):
    """Get the closest available time slot"""

    availabilities = json_data["availabilities"]
    closest_slot = ""

    for slot in availabilities:
        if slot["slots"] == []:
            continue

        if datetime.datetime.strptime(
            slot["date"][:10], "%Y-%m-%d"
        ) <= datetime.datetime.strptime(limit_date, "%Y-%m-%d"):
            closest_slot = slot["slots"][0]
            break

    return closest_slot


def format_string_to_date(date):
    """Get a proper date string
    Input will be something like "2024-11-07T11:20:00.000+01:00"
    Output will be something like "2024-11-07 11:20:00"
    """
    return str(datetime.datetime.strptime(date[:-10], "%Y-%m-%dT%H:%M:%S"))


def main():
    logging.info(f"Starting, looking for appointments up to {limit_date}")

    last_message = None
    last_alive_date = None

    while True:
        # what this check has to report, None if nothing
        message = None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Magic Browser"})
            con = urllib.request.urlopen(req)
            json_data = json.loads(con.read())
            # missing when the doctor has no free appointment at all
            next_slot = json_data.get("next_slot")

            # there is a free slot in the next <limit> days
            if json_data["total"] > 0:
                closest_slot = get_closest_available_time_slot(json_data)
                if closest_slot != "":
                    message = (
                        f"New appointment available on Doctolib within the next {limit} days! \nNumber of available appointments: {json_data['total']} \nEarliest appointment: {format_string_to_date(closest_slot)}"
                    )
                else:
                    logging.info(f"{json_data['total']} appointments in the next {limit} days, but none up to {limit_date}")

            # if next available slot is before the limit date
            elif next_slot and datetime.datetime.strptime(
                next_slot[:10], "%Y-%m-%d"
            ) <= datetime.datetime.strptime(limit_date, "%Y-%m-%d"):
                message = (
                    f"New appointment available on Doctolib within your limit time! \nEarliest appointment: {format_string_to_date(next_slot)}"
                )
            elif next_slot:
                logging.info(f"No appointment up to {limit_date}, next available: {format_string_to_date(next_slot)}")
            else:
                logging.info(f"No appointment up to {limit_date}, Doctolib reports no free appointment at all")

            # send an alive message once a day at <hour_of_alive_check> o'clock if <alive_check> is True;
            # in a loop the first check in that hour sends it, a single run (cron) has no memory and uses minute 0
            now = datetime.datetime.now()
            if (
                config["alive_check"]
                and now.hour == config["hour_of_alive_check"]
                and now.date() != last_alive_date
                and (config["run_in_loop"] or now.minute == 0)
            ):
                send_notification(
                    f"Doctolib script is still running. \nLooking for appointments up to {limit_date}"
                )
                last_alive_date = now.date()

        except Exception as e:
            logging.error(f"Check failed: {e!r}")
            message = f"An error occured while running the Doctolib script: {e}"

        # report a result only once while it stays the same, a failed send is retried at the next check
        if message and message == last_message:
            logging.info("Same result as the last check, notification not sent again")
        elif message and not send_notification(message):
            message = None
        last_message = message

        # also after an error, otherwise a failing request is retried without pause
        if config["run_in_loop"]:
            time.sleep(config["interval_in_seconds"])
        else:
            break


if __name__ == "__main__":
    main()
