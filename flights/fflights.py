import fast_flights as ff


"""
flight = FlightQuery(
    date="YYYY-MM-DD",
    from_airport="MYJ",
    to_airport="TPE",
    max_stops=1,
    airlines=["JL", "ONEWORLD"],
    earliest_departure_hour=7,
    latest_departure_hour=18,
    earliest_arrival_hour=10,
    latest_arrival_hour=23,
    max_duration_minutes=720,
    connecting_airports=["HND", "NRT"],
    min_layover_minutes=60,
    max_layover_minutes=240,
    less_emissions_only=True,
)

query = create_query(
    flights=[flight],
    currency="USD",
    max_price=1500,
    carry_on_bags=1,
    checked_bags=1,
    hide_separate_and_self_transfer=True,
    exclude_basic_economy=True,
)
"""

query = ff.create_query(
    flights=[
        ff.FlightQuery(
            date="2027-01-15",   # change the date
            from_airport="ORD",  # three-letter name
            to_airport="CUN",    # three-letter name
        ),
    ],
    seat="economy",  # business/economy/first/premium-economy
    trip="one-way",  # multi-city/one-way/round-trip
    passengers=ff.Passengers(adults=1),
    language="en-US",
)

res = ff.get_flights(query)
breakpoint()
# for flight in res:
#     print(f"{flight['airlines']} {flight['type']} 1656 departing Fri, Jan 15 @ 9:02am, landing Fri, Jan 15 @ 1:59pm with no layover, costs $419"
#     assert False

# (
#     type='AA',
#     price=392,
#     airlines=['American'],
#     flights=[
#         SingleFlight(
#             from_airport=Airport(name="Chicago O'Hare International Airport", code='ORD'), 
#             to_airport=Airport(name='Cancun International Airport', code='CUN'), 
#             departure=SimpleDatetime(date=(2027, 1, 15), time=(10, 2)), 
#             arrival=SimpleDatetime(date=(2027, 1, 15), time=(15, 7)), duration=245, plane_type='Boeing 737'
#         )
#     ],
#     carbon=CarbonEmission(typical_on_route=253000, emission=183000)
# )
