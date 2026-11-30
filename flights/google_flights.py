"""Source: https://github.com/hugoglvs/google-flights-scraper"""

from datetime import datetime, timedelta
import re
import time

from playwright.sync_api import sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from parse_regex import ParseRegex


class GoogleFlights:
    """Class to interact with Google Flights for fetching flight data

    Attributes:
        headless (bool): Run in headless mode (no visible browser)
    """

    TICKET_TYPES = ("Economy", "Premium economy", "Business", "First")
    MAX_LAYOVERS = {
       -1: "Any number of stops",
        0: "Nonstop only",
        1: "stop or fewer",  # "One stop or fewer"
        2: "stops or fewer"  # "Two stops or fewer"
    }
    CURRENCY_CHARS = ("$", "€", "£", "₹", "¥", "₩")

    def __init__(self, headless=True, debug=False):
        self.headless = headless
        self.debug = debug

    def _attempt_retries(self, page, max_retries: int):
        """
        Reloads the page after a performed "click" action.

        Args:
            page: The webpage to reload
            max_retries (int): The maximum number of reattempts to make

        Raises:
            RuntimeError if page is still doesn't load results after max number of retries attempted
        """
        no_results = page.get_by_text("No flights found", exact=False)
        search_error = page.get_by_text("Oops, something went wrong", exact=False)
        generic_error = page.get_by_text("No results returned", exact=True)

        expand_buttons = page.get_by_role("button", name="Flight details")

        for attempt in range(max_retries):
            try:
                combined_check = expand_buttons.first.or_(no_results.first).or_(search_error.first).or_(generic_error.first)
                combined_check.wait_for(state="visible", timeout=15000)

                if expand_buttons.first.is_visible():
                    # Successful search
                    self._print("\t\t\tResults appeared, exiting reattempts...")
                    break
                elif no_results.first.is_visible():
                    # Genuine empty-results message
                    raise RuntimeError("No flights found for this route/date.")
                else:
                    # Otherwise, Google returned an error.
                    self._print("\t\t\tGoogle Flights returned an error.")

            except PlaywrightTimeoutError:
                self._print(f"\t\t\tResults page timed out.")

            self._print(f"\t\t\tReloading page (attempt #{attempt + 1} out of {max_retries})...")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
        else:
            # Didn't break, retries failed
            self._debug_page(page)
            raise RuntimeError("Google Flights failed to load results.")

    def _debug_page(self, page):
        if not self.debug:
            return

        print("URL:", page.url)
        print("Title:", page.title())
        print("Page text:")
        print(page.locator("body").inner_text()[:3000])

        page.screenshot(path=f"flights_timeout_{datetime.now():%Y%m%d_%H%M%S}.png", full_page=True)

    def _print(self, msg: str, *args, **kwargs):
        """Safe call to print to only turn on when self.debug is turned on."""
        if self.debug:
            print(msg, *args, **kwargs)

    def _extract(self, origin, destination, departure_date,
                 passengers, ticket_type, max_layovers, carryon_bags,
                 max_retries=2) -> list[str]:
        """
        Navigate to the Google Flights page and input flight search parameters.

        Args:
            origin (str): Departure city.
            destination (str): Arrival city.
            departure_date (str): Date of departure.
            passengers (int): Number of passengers.
            ticket_type (str): Ticket type.
            max_layovers (int): Max number of layovers.
            carryon_bags (int): Number of carryon bags, must be nonnegative!
        (optional):
            max_retries (int): Number of times to retry search if it fails, defaults to 2.

        Returns:
            List of raw text for each flight found
        """
        with sync_playwright() as p:
            self._print("\t\tLaunching Chromium...")
            browser = p.chromium.launch(headless=self.headless, slow_mo=100)

            try:
                page = browser.new_page()

                self._print("\t\tNavigating to Google Flights...")
                # Navigation to Google Flights page
                page.goto("https://www.google.com/travel/flights")

                # Select booking type
                self._print("\t\tSelect booking type...")
                page.get_by_role("combobox", name="Change ticket type.").locator("div").click()
                time.sleep(0.4)
                page.get_by_role("option", name="One way").click()

                # Set number of passengers
                self._print(f"\t\tSet number of passengers to {passengers}...")
                if passengers > 1:
                    page.get_by_label("1 passenger").click()
                    page.get_by_label("Add adult").click(click_count=passengers - 1)
                    page.get_by_role("button", name="Done").click()

                # Select ticket type
                self._print("\t\tSelect ticket type...")
                page.get_by_role("combobox", name="Change seating class.").locator("div").click()
                time.sleep(0.4)
                page.get_by_role("option", name=ticket_type, exact=True).click()

                # Set origin
                self._print("\t\tSet departing airport...")
                page.get_by_role("combobox", name="Where from?").click()
                page.get_by_role("combobox", name="Where else?").fill(origin)
                page.get_by_role("combobox", name="Where else?").press("Enter")

                # Set destination
                self._print("\t\tSet arriving airport...")
                page.get_by_role("combobox", name="Where to?").click()
                page.get_by_role("combobox", name="Where to?").fill(destination)
                page.get_by_role("combobox", name="Where to?").press("Enter")
                time.sleep(0.4)

                # Set departure date
                self._print("\t\tSet departure date...")
                page.get_by_role("textbox", name="Departure").click()
                page.get_by_role("textbox", name="Departure").fill(departure_date)
                page.get_by_role("textbox", name="Departure").press("Enter")
                time.sleep(0.7)

                # Start search
                self._print("\t\tStarting search...")
                page.get_by_label("Done. Search for one-way").click()
                page.get_by_label("Search", exact=True).click()

                # Ensure search results are loaded
                self._print("\t\tWaiting for results to load...")
                self._attempt_retries(page, max_retries)

                # Select number of stops
                self._print("\t\tSelecting number of stops...")
                page.get_by_role("button", name="Stops").click()
                page.get_by_role("radio", name=self.MAX_LAYOVERS[max_layovers]).click()
                page.get_by_role("button", name="Close dialog").click()
                self._attempt_retries(page, max_retries)

                # Select number of bags
                self._print("\t\tSelecting number of bags...")
                if carryon_bags > 0:
                    page.get_by_role("button", name="Bags").click()
                    add_bag_btn = page.get_by_role("button", name="Add carry-on bag")
                    for _ in range(carryon_bags):
                        add_bag_btn.click()
                    page.get_by_role("button", name="Close dialog").click()                
                    self._attempt_retries(page, max_retries)
                
                # Load all flights and then sort by departure time
                self._print("\t\tLoading all flights...")
                more_btn = page.get_by_role("button", name="View more flights")
                if more_btn.is_visible():
                    more_btn.click()
                    more_btn.wait_for(state="hidden", timeout=10000)
                self._attempt_retries(page, max_retries)

                self._print("\t\tResorting by departure time...")
                page.get_by_role("button", name=re.compile(r"^Sort(ed)? by")).click()
                page.get_by_role("menuitemradio", name="Departure time").click()
                self._attempt_retries(page, max_retries)

                # Click each "Flight details" chevron safely
                self._print("\t\tClicking on each flight for more details...")
                flight_cards = page.get_by_role("listitem").filter(has=page.locator("button[aria-expanded]"))      
                flight_cards.first.wait_for(state="visible", timeout=10000)          
                count = flight_cards.count() - 1  # Last button is "View fewer flights", so skip it

                card_infos = list()
                for i in range(count):
                    self._print(f"\t\t\tFlight #{i} of {count}")
                    card = flight_cards.nth(i)
                    card.scroll_into_view_if_needed()  # To unavoid "not visible" errors
                    
                    btn = card.locator("button[aria-expanded]")
                    if btn.get_attribute("aria-expanded") == "false":
                        btn.click()
                        card.get_by_text("Travel time:").first.wait_for(state="visible", timeout=5000)
                    raw_text = card.inner_text()
                    if btn.get_attribute("aria-expanded") == "true":
                        btn.click()
                        btn.wait_for(state="visible")

                    # Remove fixed-width spaces and save
                    clean_text = raw_text.replace('\u202f', ' ').replace('\xa0', ' ')
                    card_infos.append(clean_text)                                        

                page.close()
            finally:
                # Ensure the browser is closed properly
                browser.close()

        return card_infos

    @staticmethod
    def _parse_flight_segment(ptime, pdays, pname, pcode, depart_date):
        # Add date info to parsed time info
        parsed_time = datetime.strptime(ptime, "%I:%M %p").replace(year=depart_date.year,
                                                                   month=depart_date.month,
                                                                   day=depart_date.day)
        parsed_days = int(pdays) if pdays else 0
        parsed_airport = dict(name=pname, code=pcode)
        return dict(time=parsed_time, days=parsed_days, airport=parsed_airport)

    @staticmethod
    def _parse_flight_leg(ptime, povernight, pairline, pticket, pplane, pflight, pamenities) -> dict:
        if (time_match := re.match(r"(\d+) hr (\d+) min", ptime)) is None:
            parsed_time = ptime
        else:
            parsed_time = timedelta(hours=int(time_match.group(1)),
                                    minutes=int(time_match.group(2)))
        parsed_overnight = True if povernight else False
        parsed_amenities = pamenities.splitlines()

        return dict(travel_time=parsed_time,
                    overnight=parsed_overnight,
                    airline=pairline,
                    ticket_type=pticket,
                    plane=pplane,
                    flight_num=pflight,
                    amenities=parsed_amenities)

    @staticmethod
    def _parse_layover(ptime, pname, pcode) -> dict:
        if (time_match := re.match(r"(\d+) hr (\d+) min", ptime)) is None:
            parsed_time = ptime
        else:
            parsed_time = timedelta(hours=int(time_match.group(1)),
                                    minutes=int(time_match.group(2)))
        parsed_airport = dict(name=pname, code=pcode)

        return dict(layover_time=parsed_time, airport=parsed_airport)

    def _parse(self, card_infos: list[str], depart_date: datetime) -> list[dict]:
        parse_regex_collection = ParseRegex()
        results = list()
        
        for card in card_infos:
            card_dict = dict()
            parse_ind = 0
            multilines = list()
            for line in card.splitlines():
                (name, parser, regex) = parse_regex_collection[parse_ind]

                if (parse_match := re.match(regex, line)) is None:
                    # Parse didn't match, but should have
                    breakpoint()
                else:
                    # Successful parser used, increment to the next one
                    # NOTE: This will fail with multiline parsing
                    parse_ind += 1

                    if (parsed := parser(parse_match)) is None:
                        # Nothing to parse out, continue to next line
                        continue
                    else:
                        # Save the parsed info
                        card_dict |= parsed


        #     if (parse_match := parse_regex.fullmatch(card)) is None:
        #         self._print("Card didn't parse cleanly, breakpoint to debug:")
        #         breakpoint()
        #         raise RuntimeError
        #     else:
        #         parse_dict = parse_match.groupdict()

        #     card_dict = dict()
        #     card_dict["departure_date"] = parse_dict["departure_date"]
        #     if (co2_match := re.match(r"([\d,]+)\skg\sCO2e", parse_dict["co2_kg"])) is None:
        #         # Skip CO2 parsing, give the raw value
        #         card_dict["co2"] = parse_dict["co2_kg"]
        #     else:
        #         card_dict["co2_kg"] = int(co2_match.group(1).replace(",", ""))
        #     if (emissions_match := re.match(r"((?:\+|\-)\d+)%\semissions", parse_dict["emissions"])) is None:
        #         # Skip emissions parsing, give the raw value
        #         card_dict["emissions"] = parse_dict["emissions"]
        #     else:
        #         card_dict["emissions_pct"] = int(emissions_match.group(1))
        #     card_dict["price"] = parse_dict["price"]
        #     card_dict["layover"] = self._parse_layover(parse_dict["layover_time"],
        #                                                parse_dict["layover_airport"],
        #                                                parse_dict["layover_airport_code"])

        #     card_dict["flights"] = list()
        #     for leg_i in (1, 2):
        #         flight_leg = dict(departing=self._parse_flight_segment(parse_dict[f"departing_time_{leg_i}"],
        #                                                                parse_dict[f"departing_days_{leg_i}"],
        #                                                                parse_dict[f"departing_airport_{leg_i}"],
        #                                                                parse_dict[f"departing_airport_code_{leg_i}"],
        #                                                                depart_date),
        #                           arriving=self._parse_flight_segment(parse_dict[f"arriving_time_{leg_i}"],
        #                                                               parse_dict[f"arriving_days_{leg_i}"],
        #                                                               parse_dict[f"arriving_airport_{leg_i}"],
        #                                                               parse_dict[f"arriving_airport_code_{leg_i}"],
        #                                                               depart_date))
        #         flight_leg |= self._parse_flight_leg(parse_dict[f"travel_time_{leg_i}"],
        #                                              parse_dict[f"overnight_{leg_i}"],
        #                                              parse_dict[f"airline_{leg_i}"],
        #                                              parse_dict[f"ticket_type_{leg_i}"],
        #                                              parse_dict[f"plane_{leg_i}"],
        #                                              parse_dict[f"flight_num_{leg_i}"],
        #                                              parse_dict[f"amenities_{leg_i}"])
        #         card_dict["flights"].append(flight_leg)

        #     results.append(card_dict)

        # return results

    def search(self, origin, destination, departure_date,
               passengers=1, ticket_type="Economy", max_layovers=-1, carryon_bags=0):
        """
        Search for one-way flights using specified parameters and scrape the results.

        Args:
            origin (str): Departure city.
            destination (str): Arrival city.
            departure_date (str): Date of departure.
        (optional):
            passengers (int): Number of passengers, defaults to 1.
            ticket_type (str): Ticket type, defaults to "Economy". Options defined in cls.TICKET_TYPES
            max_layovers (int): Max number of layovers, defaults to "any number of stops". Options defined in cls.MAX_LAYOVERS
            carryon_bags (int): Number of carryon bags, defaults to 0.

        Returns:
            dict: Parsed flight data.
        """
        # Validate inputs
        depart_date = datetime.strptime(departure_date, "%Y-%m-%d")
        assert depart_date >= datetime.today()  # Cannot look up flights in the past
        assert passengers >= 1
        assert ticket_type in self.TICKET_TYPES
        assert max_layovers in self.MAX_LAYOVERS  # Check against the keys
        assert carryon_bags >= 0
        
        self._print("\tExtracting the page...")
        flights_data = self._extract(origin, destination, depart_date.strftime("%Y-%m-%d"),
                                     passengers, ticket_type, max_layovers, carryon_bags,
                                     max_retries=10)
        self._print("\tParsing the info...")
        # flights_data = ["Departure\nFri, Aug 27\n1,027 kg CO2e\n+13% emissions\nSelect flight\n$1,236\n3:45 PMChicago O'Hare International Airport (ORD)\nTravel time: 7 hr 25 minOvernight\n5:10 AM+1Dublin Airport (DUB)\nAer LingusEconomyAirbus A330EI 122\nAverage legroom (31 in)\nFree ultra fast Wi-Fi\nIn-seat power & USB outlets\nOn-demand video\nEmissions estimate: 749 kg CO2e\nContrail warming potential: Medium\n1 hr 50 min layoverDublin (DUB)\n7:00 AM+1Dublin Airport (DUB)\nTravel time: 2 hr 40 min\n10:40 AM+1Milan Linate Airport (LIN)\nAer LingusEconomyAirbus A320EI 432\nAverage legroom (30 in)\nEmissions estimate: 278 kg CO2e\nContrail warming potential: Low", "Departure\nFri, Aug 27\n835 kg CO2e\n-8% emissions\nSelect flight\n$1,324\n5:10 PMChicago O'Hare International Airport (ORD)\nTravel time: 8 hr 5 minOvernight\n8:15 AM+1Aéroport de Paris-Charles de Gaulle (CDG)\nAir FranceEconomyAirbus A350AF 67\nAverage legroom (31 in)\nIn-seat USB outlet\nOn-demand video\nEmissions estimate: 668 kg CO2e\nContrail warming potential: Medium\n1 hr 35 min layoverParis (CDG)\n9:50 AM+1Aéroport de Paris-Charles de Gaulle (CDG)\nTravel time: 1 hr 30 min\n11:20 AM+1Milan Linate Airport (LIN)\nAir FranceEconomyAirbus A220-300 PassengerAF 1412\nAverage legroom (30 in)\nIn-seat USB outlet\nEmissions estimate: 167 kg CO2e\nContrail warming potential: Low", "Departure\nFri, Aug 27\n997 kg CO2e\n+10% emissions\nSelect flight\n$1,326\n2:10 PMChicago O'Hare International Airport (ORD)\nTravel time: 2 hr 31 min\n5:41 PMBoston Logan International Airport (BOS)\nDeltaEconomyAirbus A319DL 1818\nAverage legroom (31 in)\nFree Wi-Fi\nIn-seat power & USB outlets\nLive TV\nEmissions estimate: 289 kg CO2e\nContrail warming potential: Medium\n2 hr 14 min layoverBoston (BOS)\n7:55 PMBoston Logan International Airport (BOS)\nTravel time: 7 hr 30 minOvernight\n9:25 AM+1Milano Malpensa Airport (MXP)\nDeltaEconomyAirbus A330DL 268\nAverage legroom (31 in)\nFree Wi-Fi\nIn-seat power & USB outlets\nOn-demand video\nEmissions estimate: 708 kg CO2e\nContrail warming potential: Medium"]
        results = self._parse(flights_data, depart_date)
        return results
