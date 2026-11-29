from pathlib import Path

from google_flights import GoogleFlights


def output_results(flights: list[dict], output_file):
    results = list()
    for flight in flights:
        res = dict()
        res["Rank"] = None
        res["Airline"] = set(flight['flights'][i]['airline'] for i in range(len(flight["flights"])))
        res["Flight 1 Number"] = flight['flights'][0]['flight_num']
        res["Flight 1 - Start Time"] = flight['flights'][0]['departing']['time'].strftime('%a, %b %#d @ %#I:%M%p')
        res["Flight 1 - End Time"] = flight['flights'][0]['arriving']['time'].strftime('%a, %b %#d @ %#I:%M%p')
        breakpoint()

    
def main():
    flights = GoogleFlights(headless=False)  # headless=True, debug=True)
    print("Searching for flights...")
    result = flights.search("Chicago", "Milan", "2027-08-27",
                            passengers=2, ticket_type="Economy", max_layovers=1, carryon_bags=1)
    output_results(result, Path("./google_flights.csv"))


if __name__ == "__main__":
    main()
