from datetime import datetime
from pathlib import Path

from google_flights import GoogleFlights


def output_results(flights: list[dict], output_file):
    results = list()
    for flight in flights:
        res = dict()
        res["Rank"] = None
        res["Airline"] = set(flight['flights'][i]['airline'] for i in range(len(flight["flights"])))
        res["Flight 1 Number"] = flight['flights'][0]['flight_num']
        res["Flight 1 - Start Time"] = flight['flights'][0]['departing']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
        res["Flight 1 - End Time"] = flight['flights'][0]['arriving']['datetime'].strftime('%a, %b %#d @ %#I:%M%p')
        breakpoint()

    
def main():
    DEPARTURE_DATE = datetime(year=2027, month=8, day=27)

    flights = GoogleFlights(headless=False, debug=False)
    # print("Searching for flights...")
    # flight_text = flights.search("ORD", "MXP", DEPARTURE_DATE,
    #                              passengers=1, ticket_type="Economy", max_layovers=1, carryon_bags=1)
    flight_text = Path("./meow.txt").read_text(encoding="latin-1").split("=====\n")

    results = flights.parse(flight_text, departure_year=DEPARTURE_DATE.year)
    output_results(results, Path("./google_flights.csv"))


if __name__ == "__main__":
    main()
