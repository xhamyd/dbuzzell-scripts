"""Source: https://github.com/hugoglvs/google-flights-scraper"""

from playwright.sync_api import sync_playwright
from selectolax.lexbor import LexborHTMLParser
import json
import time


class GoogleFlights:
    """Class to interact with Google Flights for fetching flight data

    Attributes:
        headless (bool): Run in headless mode (no visible browser)
    """

    def __init__(self, headless=True):
        self.headless = headless

    def _extract(self, origin, destination, departure_date, passengers=1, ticket_type="Economy"):
        """
        Navigate to the Google Flights page and input flight search parameters.

        Args:
            origin (str): Departure city.
            destination (str): Arrival city.
            departure_date (str): Date of departure.
            passengers (int): Number of passengers.
            ticket_type (str): Ticket type, defaults to "Economy".

        Returns:
            page: A playwright page instance after loading search results.
        """
        with sync_playwright() as p:
            print("\t\tLaunching Firefox...")
            browser = p.firefox.launch(headless=self.headless, slow_mo=100)
            page = browser.new_page()

            try:
                print("\t\tNavigating to Google Flights...")
                # Navigation to Google Flights page
                page.goto("https://www.google.com/travel/flights")

                # Select booking type
                print("\t\tSelect booking type...")
                page.get_by_role("combobox", name="Change ticket type.").locator("div").click()
                time.sleep(0.4)
                page.get_by_role("option", name="One way").click()

                # Set number of passengers
                print(f"\t\tSet number of passengers to {passengers}...")
                if passengers > 1:
                    page.get_by_label("1 passenger").click()
                    page.get_by_label("Add adult").click(click_count=passengers - 1)
                    page.get_by_role("button", name="Done").click()

                # Select ticket type
                print("\t\tSelect ticket type...")
                page.get_by_role("combobox", name="Change seating class.").locator("div").click()
                time.sleep(0.4)
                page.get_by_role("option", name=ticket_type, exact=True).click()

                # Set origin
                print("\t\tSet departing airport...")
                page.get_by_role("combobox", name="Where from?").click()
                page.get_by_role("combobox", name="Where else?").fill(origin)
                page.get_by_role("combobox", name="Where else?").press("Enter")

                # Set destination
                print("\t\tSet arriving airport...")
                page.get_by_role("combobox", name="Where to?").click()
                page.get_by_role("combobox", name="Where to?").fill(destination)
                page.get_by_role("combobox", name="Where to?").press("Enter")
                time.sleep(0.4)

                # Set departure date
                print("\t\tSet departure date...")
                page.get_by_role("textbox", name="Departure").click()
                page.get_by_role("textbox", name="Departure").fill(departure_date)
                page.get_by_role("textbox", name="Departure").press("Enter")
                time.sleep(0.7)

                # Start search
                print("\t\tStarting search...")
                page.get_by_label("Done. Search for one-way").click()
                page.get_by_label("Search", exact=True).click()
                time.sleep(1)

                # Ensure search results are loaded
                print("\t\tWaiting for results to load...")
                no_results = page.get_by_text("No results returned").or_(page.get_by_text("No flights found"))
                expand_buttons = page.get_by_role("button", name="Flight details")
                expand_buttons.first.or_(no_results.first).wait_for(state="visible", timeout=15000)

                if no_results.first.is_visible():
                    raise RuntimeError("No flights found for this route/date.")

                # Load all flights and then sort by departure time
                print("\t\tLoading all flights, resorting...")
                page.get_by_role("button", name="View more flights").click()
                page.get_by_role("button", name="Sorted by").click()
                page.get_by_role("menuitemradio", name="Departure time").click()

                breakpoint()

                locators = page.locator(results_selector).all()
                for locator in locators:
                    locator.click()

                # Final content retrieval
                page.pause()
                return page.content()

            except TimeoutError as e:
                print("A timeout error occurred:", e)
                return None
            except Exception as e:
                print("An unexpected error occurred:", e)
                return None
            finally:
                # Ensure the browser is closed properly
                browser.close()

    def _parse(self, page_content):
        return LexborHTMLParser(page_content)

    def _process(self, parser):
        data = {}
        # Only get the first category results
        # The first category is the most relevant one
        # I had to pust lists so that I can iterate over them
        # categories = parser.root.css('.zBTtmb')
        # category_results = parser.root.css('.Rk10dc')
        categories = [parser.root.css_first('.zBTtmb')]
        category_results = [parser.root.css_first('.Rk10dc')]

        for category, category_result in zip(categories, category_results):
            category_data = []
            for result in category_result.css('.pIav2d'):
                main_information = result.css_first('.yR1fYc')
                if main_information is None:
                    continue  # Skip this iteration if main_information is not found
                if main_information.css_first('.PTuQse.sSHqwe.tPgKwe.ogfYpf') is None:
                    continue # Skip this iteration if main_information is not found (-> the trip contains train)

                time = main_information.css('[jscontroller="cNtv4b"] span') if main_information.css('[jscontroller="cNtv4b"] span') else None
                # TO-DO: Make it a datetime readable (DD/MM/YYYY HH:MM)
                # for now, it's just the time (HH:MM)
                # if time has +1, it means it's the next day
                departure_time = time[0].text() if time else None
                arrival_time = time[1].text() if time else None
                company = main_information.css_first('.Ir0Voe .sSHqwe').text()
                duration = main_information.css_first('.AdWm1c.gvkrdb').text()
                stops = main_information.css_first('.EfT7Ae .ogfYpf').text()
                emissions = main_information.css_first('.V1iAHe .AdWm1c').text()
                emission_comparison = main_information.css_first('.N6PNV').text() if main_information.css_first('.N6PNV') else None
                price = main_information.css_first('.U3gSDe .FpEdX span').text()
                price_type = main_information.css_first('.U3gSDe .N872Rd').text() if main_information.css_first('.U3gSDe .N872Rd') else None

                airports = main_information.css_first('.PTuQse.sSHqwe.tPgKwe.ogfYpf').css(".QylvBf")
                departure_airport = airports[0].text()[:3]
                arrival_airport = airports[-1].text()[:3]
                airports = [departure_airport, arrival_airport]
                if stops != "Sans escale":
                    stop_airports = main_information.css('.BbR8Ec > .sSHqwe.tPgKwe.ogfYpf > span')
                    if stop_airports:
                        temp = []
                        for stop_airport in stop_airports:
                            temp.append(stop_airport.text()[:3])
                        airports[1:1] = temp

                flight_data = {
                    'departure_date': departure_time,
                    'arrival_date': arrival_time,
                    'company': company,
                    'duration': duration,
                    'stops': stops,
                    'emissions': emissions,
                    'emission_comparison': emission_comparison,
                    'price': price,
                    'price_type': price_type,
                    'airports': airports
                }

                category_data.append(flight_data)
            data[category.text().lower().replace(' ', '_')] = category_data
        return data

    def search(self, origin, destination, departure_date, passengers=1):
        """
        Search for flights using specified parameters and scrape the results.

        Args:
            origin (str): Departure city.
            destination (str): Arrival city.
            departure_date (str): Date of departure.
            passengers (int): Number of passengers.

        Returns:
            dict: Parsed flight data.
        """
        print("\tExtracting the page...")
        page = self._extract(origin, destination, departure_date, passengers)
        print("\tParsing the info...")
        parser = self._parse(page)
        print("\tProcessing the results...")
        results = self._process(parser)
        return results
