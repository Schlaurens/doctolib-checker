import datetime
import json
import pathlib
import time
import urllib
import urllib.request

import apprise
import yaml

# load config.yaml
with open(f"{pathlib.Path(__file__).parent.resolve()}/config.yaml", "r") as file:
    config = yaml.safe_load(file)

# yyyy-mm-dd
limit_date = config["limit_date"]
start_date = config["start_date"]

# max number of days in advance
limit = config["limit"]

# the url to fetch the data from. The start_date and limit will be replaced by the actual values
url = config["url"].format_map({"start_date": start_date, "limit": limit})


# notification targets, see https://github.com/caronc/apprise/wiki
notify_urls = list(config.get("apprise_urls") or [])
# keep configs from before the Apprise switch working
if config.get("pushover_credentials"):
    notify_urls.append("pover://{user_key}@{api_token}".format_map(config["pushover_credentials"]))
notifier = apprise.Apprise()
if not notify_urls or not notifier.add(notify_urls):
    raise SystemExit("config.yaml: apprise_urls is empty or contains an invalid URL")


def send_notification(message):
    """Send a notification to all configured Apprise URLs"""

    notifier.notify(body=message)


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
    print("Starting...")

    while True:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Magic Browser"})
            con = urllib.request.urlopen(req)
            json_data = json.loads(con.read())

            # there is a free slot in the next <limit> days
            if json_data["total"] > 0:
                closest_slot = get_closest_available_time_slot(json_data)
                if closest_slot != "":
                    send_notification(
                        f"New appointment available on Doctolib within the next {limit} days! \nNumber of available appointments: {json_data['total']} \nEarliest appointment: {format_string_to_date(closest_slot)}"
                    )

            # if next available slot is before the limit date
            elif datetime.datetime.strptime(
                json_data["next_slot"][:10], "%Y-%m-%d"
            ) <= datetime.datetime.strptime(limit_date, "%Y-%m-%d"):
                send_notification(
                    f"New appointment available on Doctolib within your limit time! \nEarliest appointment: {format_string_to_date(json_data['next_slot'])}"
                )

            # send an alive message at <hour_of_alive_check> o'clock and minute 0 everyday if <alive_check> is True
            if (
                config["alive_check"]
                and datetime.datetime.now().hour == config["hour_of_alive_check"]
                and datetime.datetime.now().minute == 0
            ):
                send_notification(
                    f"Doctolib script is still running. \nLooking for appointments up to {limit_date}"
                )

            if config["run_in_loop"]:
                time.sleep(config["interval_in_seconds"])
            else:
                break

        except Exception as e:
            send_notification(
                f"An error occured while running the Doctolib script: {e}"
            )


if __name__ == "__main__":
    main()
