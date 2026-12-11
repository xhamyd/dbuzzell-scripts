from csv import DictWriter
from datetime import datetime, timedelta
from pathlib import Path

from google_flights import GoogleFlights


def _timedelta_to_duration(td: timedelta) -> str:
    total_seconds = td.total_seconds()
    total_minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:.0f}hr {minutes:.0f}min"


def output_results(flights: list[dict], output_file, access_date: datetime = datetime.today()):
    results = list()
    for flight in flights:
        res = dict()
        res["Rank"] = None
        unique_airlines = set(flight['flights'][i]['airline'] for i in range(len(flight["flights"])))
        res["Airline"] = ", ".join(airline for airline in unique_airlines)
        res["Flight 1 Number"] = flight['flights'][0]['flight_num']
        res["Flight 1 - Start Time"] = flight['flights'][0]['departing']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
        res["Flight 1 - End Time"] = flight['flights'][0]['arriving']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
        if flight['layover'] == "N/A":
            res["Layover Duration"] = "=NA()"
            res["Layover Airport"] = ""

            res["Flight 2 Number"] = ""
            res["Flight 2 - Start Time"] = ""
            res["Flight 2 - End Time"] = ""
        else:
            res["Layover Duration"] = _timedelta_to_duration(flight['layover']['elapsed_time'])
            layover_name, layover_code = flight['layover']['airport']['name'], flight['layover']['airport']['code']
            if layover_name is None and layover_code is None:
                res["Layover Airport"] = "<unknown parsing error>"
            elif layover_name is None:  # but layover_code exists!                
                res["Layover Airport"] = flight['layover']['airport']['code']
            elif layover_code is None:  # but layover_name exists!
                res["Layover Airport"] = flight['layover']['airport']['name']
            else:
                res["Layover Airport"] = f"{flight['layover']['airport']['name']} ({flight['layover']['airport']['code']})"

            res["Flight 2 Number"] = flight['flights'][1]['flight_num']
            res["Flight 2 - Start Time"] = flight['flights'][1]['departing']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
            res["Flight 2 - End Time"] = flight['flights'][1]['arriving']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
        res["Price"] = "=NA()" if flight["price"] is None else f"{flight["price"]["currency"]}{flight["price"]["amt"]:.0f}"
        res["Accessed"] = access_date.strftime("%m/%d/%Y")

        results.append(res)

    with output_file.open("w", newline="") as out_f:
        csv_writer = DictWriter(out_f, fieldnames=results[0].keys())
        csv_writer.writeheader()
        csv_writer.writerows(results)
    print(f"Wrote to {output_file}!")

    
def main():
    DEPARTURE_DATE = datetime(year=2027, month=9, day=1)

    flights = GoogleFlights(headless=False, debug=False)
    print("Searching for flights...")
    flight_text = flights.search("MXP", "ORD", DEPARTURE_DATE,
                                 passengers=1, ticket_type="Economy", max_layovers=1, carryon_bags=1)
    Path("./meow-2.txt").write_text("=====\n".join(flight_text))
    # flight_text = Path("./meow.txt").read_text(encoding="latin-1").split("=====\n")

    results = flights.parse(flight_text, departure_year=DEPARTURE_DATE.year)
    output_results(results, Path(f"./google_flights_{datetime.now():%Y%m%d_%H%M%S}.csv"))


if __name__ == "__main__":
    main()
