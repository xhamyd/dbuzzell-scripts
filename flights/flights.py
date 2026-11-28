from google_flights import GoogleFlights


def main():
    flights = GoogleFlights(headless=False)
    print("Searching for flights...")
    result = flights.search("Chicago", "Milan", "2027-08-27", 2)
    print(result)


if __name__ == "__main__":
    main()
