from csv import DictWriter
import datetime as dt
from math import nan
from pathlib import Path

from fli.models import (
    Airport,
    # BagsFilter,
    FlightSearchFilters,
    FlightSegment,
    MaxStops,
    PassengerInfo,
    SeatType,
    SortBy
)
from fli.search import SearchFlights

CURRENCY_CHARS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "CAN": "CA$",
    "MEX": "Mex$"
}

OUTPUT_FILE = Path.cwd() / "flights.csv"


def convert_timedelta(td: dt.timedelta):
    total_seconds = int(td.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return hours, minutes, seconds


# Create search filters
filters = FlightSearchFilters(
    passenger_info=PassengerInfo(adults=1),
    flight_segments=[
        FlightSegment(
            departure_airport=[[Airport.ORD, 0]],
            arrival_airport=[[Airport.MXP, 0]],
            travel_date="2027-08-28",  # must be in "YYYY-MM-DD" format
        )
    ],
    seat_type=SeatType.ECONOMY,
    stops=MaxStops.ONE_STOP_OR_FEWER,
    sort_by=SortBy.DEPARTURE_TIME,
    # bags=BagsFilter(carry_on=True) will be ignored anyway, limitation of tool
)

# Search flights
search = SearchFlights()
search_time = dt.datetime.now()
print(f"Searching for flights as of {search_time}...")
flights = search.search(filters)
assert flights is not None
print(f"{len(flights)} results found")

results = list()
for flight in flights:
    # # "United UA 1656 departing Fri, Jan 15 @ 9:02am, landing Fri, Jan 15 @ 1:59pm with no layover, costs $419"
    # print(f"{flight.legs[0].airline.value} {flight.legs[0].airline.name} {flight.legs[0].flight_number} "
    #       f"departing {flight.legs[0].departure_datetime.strftime('%a, %b %#d @ %#I:%M%p')}, "
    #       f"landing {flight.legs[0].arrival_datetime.strftime('%a, %b %#d @ %#I:%M%p')} "
    #       f"with no layover, costs {CURRENCY_CHARS[flight.currency]}{flight.price:.2f}")

    res = dict()
    res["Rank"] = None
    res["Airline"] = ", ".join(set(leg.airline.value for leg in flight.legs))
    res["Flight 1 Number"] = f"{flight.legs[0].airline.name} {flight.legs[0].flight_number}"
    # Skip leading zero on Windows with `#`: https://stackoverflow.com/a/2073189
    res["Flight 1 - Start Time"] = flight.legs[0].departure_datetime.strftime('%a, %b %#d @ %#I:%M%p')
    res["Flight 1 - End Time"] = flight.legs[0].arrival_datetime.strftime('%a, %b %#d @ %#I:%M%p')
    if len(flight.legs) > 1:
        # Add layover information
        hours, minutes, _ = convert_timedelta(flight.legs[1].departure_datetime - flight.legs[0].arrival_datetime)
        res["Layover Duration"] = f"{hours}hr {minutes}min"
        if flight.legs[1].departure_airport.name != flight.legs[0].arrival_airport.name:
            res["Layover Airport"] = f"{flight.legs[0].arrival_airport.name} -> {flight.legs[1].departure_airport.name}"
        else:
            res["Layover Airport"] = flight.legs[0].arrival_airport.name

        # Add second flight info
        res["Flight 2 Number"] = f"{flight.legs[1].airline.name} {flight.legs[1].flight_number}"
        res["Flight 2 - Start Time"] = flight.legs[1].departure_datetime.strftime('%a, %b %#d @ %#I:%M%p')
        res["Flight 2 - End Time"] = flight.legs[1].arrival_datetime.strftime('%a, %b %#d @ %#I:%M%p')
    else:
        # Skip layover information
        res["Layover Duration"] = nan
        res["Layover Airport"] = None

        # Skip second flight info
        res["Flight 2 Number"] = None
        res["Flight 2 - Start Time"] = None
        res["Flight 2 - End Time"] = None
    res["Price"] = f"{CURRENCY_CHARS[flight.currency]}{flight.price:.2f}"
    res["Accessed"] = search_time.strftime("%#m/%#d/%Y")

    results.append(res)
print()

print(f"Writing to {OUTPUT_FILE}...")
with OUTPUT_FILE.open('w', newline='') as csvfile:
    writer = DictWriter(csvfile, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)
print("Done!")
