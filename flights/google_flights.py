"""Source: https://github.com/hugoglvs/google-flights-scraper"""

from datetime import datetime, timedelta
import re
import time
from typing import Optional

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

        page.screenshot(path=f"google_flights_timeout_{datetime.now():%Y%m%d_%H%M%S}.png", full_page=True)

    def _print(self, msg: str, *args, **kwargs):
        """Safe call to print to only turn on when self.debug is turned on."""
        if self.debug:
            print(msg, *args, **kwargs)

    def _webscrape(self, origin, destination, departure_date,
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

                card_infos: list[str] = list()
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
    def _parse_flight_segment(ptime, pdays, pairport, depart_date):
        _airport_code_split_regex = re.compile(r"(?P<name>[\w\s'.-]+)\s\((?P<code>\w+)\)")

        parsed_time = datetime.strptime(ptime, "%I:%M %p")
        parsed_days = 0 if pdays is None else int(pdays)
        parsed_datetime = parsed_time.replace(year=depart_date.year,
                                              month=depart_date.month,
                                              day=depart_date.day + parsed_days)

        parsed_match = _airport_code_split_regex.match(pairport)
        assert parsed_match is not None
        # parsed_airport = parsed_match.group('name')
        # parsed_airport_code = parsed_match.group('code')

        return parsed_datetime, parsed_match.groupdict()

    # @staticmethod
    # def _parse_flight_leg(ptime, povernight, pairline, pticket, pplane, pflight, pamenities) -> dict:
    #     if (time_match := re.match(r"(\d+) hr (\d+) min", ptime)) is None:
    #         parsed_time = ptime
    #     else:
    #         parsed_time = timedelta(hours=int(time_match.group(1)),
    #                                 minutes=int(time_match.group(2)))
    #     parsed_overnight = True if povernight else False
    #     parsed_amenities = pamenities.splitlines()

    #     return dict(travel_time=parsed_time,
    #                 overnight=parsed_overnight,
    #                 airline=pairline,
    #                 ticket_type=pticket,
    #                 plane=pplane,
    #                 flight_num=pflight,
    #                 amenities=parsed_amenities)

    # @staticmethod
    # def _parse_layover(ptime, pname, pcode) -> dict:
    #     if (time_match := re.match(r"(\d+) hr (\d+) min", ptime)) is None:
    #         parsed_time = ptime
    #     else:
    #         parsed_time = timedelta(hours=int(time_match.group(1)),
    #                                 minutes=int(time_match.group(2)))
    #     parsed_airport = dict(name=pname, code=pcode)

    #     return dict(layover_time=parsed_time, airport=parsed_airport)

    def _extract(self, card_infos: list[str]) -> list[dict]:
        parse_regex_collection = ParseRegex()
        results: list[dict] = list()

        # 1. Basic Parsing - extract info from capture groups
        for card in card_infos:
            card_lines = card.splitlines()

            card_dict = dict()
            parse_ind = 0
            multilines: list[str] = list()
            add_next_line: Optional[str] = None
            for line in card_lines:
                (name, parser, regex) = parse_regex_collection[parse_ind]

                if (parse_match := re.match(regex, line)) is None:
                    if add_next_line:
                        # This line should be added to the last regex capture group (eg. "layover_additional")
                        card_dict[add_next_line] += f"\n{line}"
                        add_next_line = None
                        continue  # to the next line, no need to continue parsing this line
                    else:
                        # Parse didn't match, but should have
                        breakpoint()
                # else:
                #     pass

                if name.startswith("amenities"):
                    if parse_ind + 1 == len(parse_regex_collection):
                        #If this is the last parser, just copy the remaining text and move to the next card
                        breakpoint()

                        curr_line_i = card_lines.index(line)
                        multilines = card_lines[curr_line_i:]
                        card_dict[name] = "\n".join(multilines)
                        break  # out of line loop, continuing the card loop
                    elif line == card_lines[-1]:
                        # We're in a multiline collection but there's only 1 parse left to go
                        # Right now, assuming this only happens for nonstop flights (i.e. no 2nd flight leg to parse)

                        # Process is the same as ending the multiline case, 
                        # just need to skip the parser to the last one in the list
                        next_parse_ind = len(parse_regex_collection) - 1
                    else:
                        # Nominal case
                        next_parse_ind = parse_ind + 1

                    next_name, next_parser, next_regex = parse_regex_collection[next_parse_ind]

                    if (next_match := re.match(next_regex, line)) is None:
                        # Still on an amenity line, add to multilines
                        multilines.append(line)
                        continue  # to the next line
                    else:
                        # Save the cached lines as the "parsed" amenities
                        card_dict[name] = "\n".join(multilines)

                        # Fix with the correct parser and match, to be parsed later on
                        name, parser, regex = next_name, next_parser, next_regex
                        parse_match = next_match

                        if next_name == "layover":
                            # Do some special multiline parsing, in some weird scenarios
                            add_next_line = "layover_additional"

                        # Reset variables
                        multilines = list()
                        parse_ind += 2  # skip the index past the amenities and the next parser,
                                        # since the next parse_regex_collection lookup isn't until the next line
                else:
                    # Successful parser used, increment to the next one
                    parse_ind += 1

                if (parsed := parser(parse_match)) is None:
                    assert parser.__name__ == "_parse_none"
                    continue
                else:
                    # Save the parsed info
                    card_dict |= parsed

            results.append(card_dict)

        return results

    def _parse(self, results: list[dict], departure_year: int) -> list[dict]:
        # 2. Data clean - refined parsing of data types/info
        _duration_regex = re.compile(r"(?P<hrs>\d+) hr (?P<mins>\d+) min")

        for result in results:
            depart_date = datetime.strptime(result["departure_date"], "%a, %b %#d").replace(year=departure_year)
            co2e_kg = int(result["co2e_kg"])
            emissions = int(result["emissions"].removesuffix("%"))
            # price = result["price"]

            departing_time_1, departing_airport_1 = self._parse_flight_segment(result["departing_time_1"],
                                                                               result["departing_days_1"],
                                                                               result["departing_airport_1"],
                                                                               depart_date)

            travel_1_match = _duration_regex.match(result["travel_time_1"])
            assert travel_1_match is not None
            travel_time_1 = timedelta(hours=int(travel_1_match.group("hrs")),
                                      minutes=int(travel_1_match.group("mins")))
            overnight_1 = False if result["overnight_1"] is None else True

            arriving_time_1, arriving_airport_1 = self._parse_flight_segment(result["arriving_time_1"],
                                                                             result["arriving_days_1"],
                                                                             result["arriving_airport_1"],
                                                                             depart_date)

            flight_1 = dict(
                departing=dict(
                    datetime=departing_time_1,
                    airport=departing_airport_1
                ),
                travel_time=travel_time_1,
                overnight=overnight_1,
                arriving=dict(
                    datetime=arriving_time_1,
                    airport=arriving_airport_1
                )
            )

            result["co2e_kg"] = co2e_kg
            result["emissions"] = emissions
            result["flights"] = [flight_1]
            del result["departure_date"], \
                result["departing_time_1"], result["departing_days_1"], result["departing_airport_1"], \
                result["travel_time_1"], result["overnight_1"], \
                result["arriving_time_1"], result["arriving_days_1"], result["arriving_airport_1"]
            # "plane_info_1",
            # "amenities_1",

            # "layover",

            # "departing_2",
            # "travel_2",
            # "arriving_2",
            # "plane_info_2",
            # "amenities_2",
            # "select_flight"

            print(result)
            print()
            print(result["flights"])
            print()
            raise NotImplementedError

        return results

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
               passengers=1, ticket_type="Economy", max_layovers=-1, carryon_bags=0) -> list[str]:
        """
        Search for one-way flights using specified parameters and scrape the results.

        Args:
            origin (str): Departure city.
            destination (str): Arrival city.
            departure_date (datetime): Date of departure.
        (optional):
            passengers (int): Number of passengers, defaults to 1.
            ticket_type (str): Ticket type, defaults to "Economy". Options defined in cls.TICKET_TYPES
            max_layovers (int): Max number of layovers, defaults to "any number of stops". Options defined in cls.MAX_LAYOVERS
            carryon_bags (int): Number of carryon bags, defaults to 0.

        Returns:
            Scraped flight data, as a list of raw text.
        """
        self._print("\tValidating inputs...")
        assert departure_date >= datetime.today()  # Cannot look up flights in the past
        assert passengers >= 1
        assert ticket_type in self.TICKET_TYPES
        assert max_layovers in self.MAX_LAYOVERS  # Check against the keys
        assert carryon_bags >= 0
        
        self._print("\tExtracting the page...")
        flights_data = self._webscrape(origin, destination, departure_date.strftime("%Y-%m-%d"),
                                       passengers, ticket_type, max_layovers, carryon_bags,
                                       max_retries=10)
        return flights_data

    def parse(self, flights_data: list[str], *, departure_year: int) -> dict:
        """
        Parse the scraped results into usable structures and datatypes.

        Args:
            flights_data (list[str]): Scraped flight data, as a list of raw text.
            departure_year (int): Year of departure (this information is typically missing in the webscrape text).

        Returns:
            Parsed and restructured results.
        """
        self._print("\tValidating inputs...")
        assert departure_year >= datetime.today().year  # Cannot look up flights in the past

        self._print("\tParsing the info...")
        extracted_results = self._extract(flights_data)
        parsed_results = self._parse(extracted_results, departure_year)
        return parsed_results
