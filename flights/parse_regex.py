class ParseRegex:

    _CURRENCY_SYMBOLS = ["$", "€", "£", "₹", "¥", "₩"]
    _DURATION_REGEX = r"(?:\d+\shr)?\s?(?:\d+\smin)?"

    def __init__(self):
        self._parser_order = [
            "departure",
            "departure_date",
            "co2e_kg",
            "emissions_pct",
            "price",

            "departing_1",
            "travel_1",
            "arriving_1",
            "plane_info_1",
            "amenities_1",

            "layover",

            "departing_2",
            "travel_2",
            "arriving_2",
            "plane_info_2",
            "amenities_2",
            "select_flight"
        ]

        self.parsers = dict(
            departure=self._parse_none,
            departure_date=self._parse_single,
            co2e_kg=self._parse_single_int,
            emissions_pct=self._parse_single_int,
            price=self._parse_single,  # Keep as a string, because it includes the currency symbol

            departing_1=self._parse_multi,
            travel_1=self._parse_multi,
            arriving_1=self._parse_multi,
            plane_info_1=self._parse_multi,
            amenities_1=self._parse_multiline,

            layover=self._parse_multi,

            departing_2=self._parse_multi,
            travel_2=self._parse_multi,
            arriving_2=self._parse_multi,
            plane_info_2=self._parse_multi,
            amenities_2=self._parse_multiline,
            select_flight=self._parse_none
        )
        assert list(self.parsers.keys()) == self._parser_order

        self.regexes = dict(
            departure=r"Departure",
            departure_date=self._build_regex("departure_date", r"[\w,\s]+"),
            co2e_kg=self._build_co2e_regex(),
            emissions_pct=self._build_emissions_regex(),
            price=self._build_price_regex(),

            departing_1=self._build_leg_regex("departing", 1),
            travel_1=self._build_travel_regex(1),
            arriving_1=self._build_leg_regex("arriving", 1),
            plane_info_1=self._build_plane_regex(1),
            amenities_1=self._build_regex("amenities_1", r".+"),

            layover=self._build_layover_regex(),

            departing_2=self._build_leg_regex("departing", 2),
            travel_2=self._build_travel_regex(2),
            arriving_2=self._build_leg_regex("arriving", 2),
            plane_info_2=self._build_plane_regex(2),
            amenities_2=self._build_regex("amenities_2", r".+"),
            select_flight=r"Select flight"
        )
        assert list(self.regexes.keys()) == self._parser_order

    def __getitem__(self, subscript):
        """Usage: obj[<ind>] or obj[<name>] returns (<name>, <parser>, <regex>)"""
        if isinstance(subscript, int):
            # Treat like an array access
            key = self._parser_order[subscript]
        elif isinstance(subscript, str):
            key = subscript
        else:
            raise ValueError("Must provide the index or name for the parser/regex to lookup")

        return key, self.parsers[key], self.regexes[key]
    
    def __iter__(self):
        for parser_name in self._parser_order:
            yield (parser_name, self.parsers[parser_name], self.regexes[parser_name])
                
    def __str__(self):
        """Return the full string of all parsers combined."""
        return rf"^{r"\n".join(self.regexes.values())}\n$"

    @property
    def regex_str(self):
        """Legacy member kept for compatibility reasons."""
        return str(self)

    @staticmethod
    def _build_regex(group_name: str, raw_str: str) -> str:
        return rf"(?P<{group_name}>{raw_str})"    

    def _build_co2e_regex(self) -> str:
        return self._build_regex("co2e_kg", r"[\d,]+") + r"\skg\sCO2e"

    def _build_emissions_regex(self) -> str:
        return self._build_regex("emissions_pct", r"(?:\+|\-)\d+") + r"%\semissions"

    def _build_price_regex(self) -> str:
        symbols_str = "".join(self._CURRENCY_SYMBOLS)
        return self._build_regex("price", fr"[{symbols_str}][\d,]+")
        
    def _build_leg_regex(self, flight_type: str, leg_num: int) -> str:
        return (
            self._build_regex(f"{flight_type}_time_{leg_num}", r"\d+:\d+\s(?:A|P)M") +  # eg. departing_time_1
            self._build_regex(f"{flight_type}_days_{leg_num}", r"\+\d") +               # eg. departing_days_1
            r"?" +
            self._build_regex(f"{flight_type}_airport_{leg_num}", r"[\w\s'-]+") +       # eg. departing_airport_1
            r"\s\(" +
            self._build_regex(f"{flight_type}_airport_code_{leg_num}", r"\w+") +        # eg. departing_airport_code_1
            r"\)"
        )

    def _build_travel_regex(self, leg_num: int) -> str:
        return (
            r"Travel\stime:\s" +
            self._build_regex(f"travel_time_{leg_num}", self._DURATION_REGEX) +
            self._build_regex(f"overnight_{leg_num}", r"Overnight") + r"?"
        )

    def _build_plane_regex(self, leg_num: int) -> str:
        ticket_types = ("Economy", "Premium Economy", "Business Class", "First Class")
        ticket_types_regex = rf"(?:{"|".join(ticket_types)})"  # i.e. r"(?:Economy|Premium Economy|Business Class|First Class)""

        return (
            self._build_regex(f"airline_{leg_num}", r"[\w\s]+") +
            self._build_regex(f"ticket_type_{leg_num}", ticket_types_regex) +
            self._build_regex(f"plane_{leg_num}", r"[\w\s-]+") +
            self._build_regex(f"flight_num_{leg_num}", r"\w{2}\s\d+")
        )

    def _build_layover_regex(self) -> str:
        return (
            self._build_regex("layover_time", self._DURATION_REGEX) +
            r"\slayover" +
            self._build_regex("layover_airport", r"[\w\s'-]+") +
            r"\s\(" + self._build_regex("layover_airport_code", r"\w+") + r"\)" +
            self._build_regex("long_layover", r"Long layover") + r"?"
        )

    def _parse_none(self, match) -> None:
        # If we don't want the value, we just want to know the existence of the text     
        pass

    def _parse_single(self, match) -> dict:
        # There will only be a single key-value pair in `groupdict()`:
        #    "CaptureGroup name" -> "captured value"
        return match.groupdict()

    def _parse_single_int(self, match) -> dict:
        # Similar to parse single, but convert the value to a number
        res = match.groupdict()
        key = next(iter(res))
        try:
            val = int(res[key])
        except ValueError:
            val = res[key]        
        return {key: val}

    def _parse_multi(self, match) -> dict:
        raise NotImplementedError

    def _parse_multiline(self, match) -> dict:
        raise NotImplementedError
        

def test_ParseRegex():
    parse_regex = (
        r"^Departure\n"
        r"(?P<departure_date>[\w,\s]+)\n"
        r"(?P<co2e_kg>[\d,]+)\skg\sCO2e\n"
        r"(?P<emissions_pct>(?:\+|\-)\d+)%\semissions\n"
        r"(?P<price>[$€£₹¥₩][\d,]+)\n"

        r"(?P<departing_time_1>\d+:\d+\s(?:A|P)M)(?P<departing_days_1>\+\d)?(?P<departing_airport_1>[\w\s'-]+)\s\((?P<departing_airport_code_1>\w+)\)\n"
        r"Travel\stime:\s(?P<travel_time_1>(?:\d+\shr)?\s?(?:\d+\smin)?)(?P<overnight_1>Overnight)?\n"
        r"(?P<arriving_time_1>\d+:\d+\s(?:A|P)M)(?P<arriving_days_1>\+\d)?(?P<arriving_airport_1>[\w\s'-]+)\s\((?P<arriving_airport_code_1>\w+)\)\n"
        r"(?P<airline_1>[\w\s]+)(?P<ticket_type_1>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_1>[\w\s-]+)(?P<flight_num_1>\w{2}\s\d+)\n"
        r"(?P<amenities_1>.+)\n"

        r"(?P<layover_time>(?:\d+\shr)?\s?(?:\d+\smin)?)\slayover(?P<layover_airport>[\w\s'-]+)\s\((?P<layover_airport_code>\w+)\)(?P<long_layover>Long layover)?\n"
        
        r"(?P<departing_time_2>\d+:\d+\s(?:A|P)M)(?P<departing_days_2>\+\d)?(?P<departing_airport_2>[\w\s'-]+)\s\((?P<departing_airport_code_2>\w+)\)\n"
        r"Travel\stime:\s(?P<travel_time_2>(?:\d+\shr)?\s?(?:\d+\smin)?)(?P<overnight_2>Overnight)?\n"
        r"(?P<arriving_time_2>\d+:\d+\s(?:A|P)M)(?P<arriving_days_2>\+\d)?(?P<arriving_airport_2>[\w\s'-]+)\s\((?P<arriving_airport_code_2>\w+)\)\n"
        r"(?P<airline_2>[\w\s]+)(?P<ticket_type_2>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_2>[\w\s-]+)(?P<flight_num_2>\w{2}\s\d+)\n"
        r"(?P<amenities_2>.+)\n"
        r"Select flight\n$"
    )
    new_regex = ParseRegex()

    width_radius = 50
    for ind in range(width_radius, len(parse_regex), width_radius):
        expect = parse_regex[ind - width_radius:ind + width_radius]
        actual = new_regex.regex_str[ind - width_radius:ind + width_radius]

        if expect != actual:
            print(f"{expect =}\n\n{actual =}")
            break
    else:
        assert parse_regex == str(new_regex), "Building is not working!"


if __name__ == "__main__":
    test_ParseRegex()
