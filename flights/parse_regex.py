r"""
# Here is the full regex we are trying to rebuild:

```
parse_regex = (
    r"^Departure\n"
    r"(?P<departure_date>[\w,\s]+)\n"
    r"(?P<co2_kg>[\d,]+ kg CO2e)\n"
    r"(?P<emissions>(?:\+|\-)\d+%\semissions)\n"
    r"Select flight\n"
    r"(?P<price>[$€£₹¥₩][\d,]+)\n"

    r"(?P<departing_time_1>\d+:\d+\s(?:A|P)M)(?P<departing_days_1>\+\d)?(?P<departing_airport_1>[\w\s'-]+)\s\((?P<departing_airport_code_1>\w+)\)\n"
    r"Travel\stime:\s(?P<travel_time_1>\d+\shr\s\d+\smin)(?P<overnight_1>Overnight)?\n"
    r"(?P<arriving_time_1>\d+:\d+\s(?:A|P)M)(?P<arriving_days_1>\+\d)?(?P<arriving_airport_1>[\w\s'-]+)\s\((?P<arriving_airport_code_1>\w+)\)\n"
    r"(?P<airline_1>[\w\s]+)(?P<ticket_type_1>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_1>[\w\s-]+)\n"
    r"(?P<amenities_1>.+)"

    r"(?P<layover_time>\d+\shr\s\d+\smin)\slayover(?P<layover_airport>[\w\s'-]+)\s\((?P<layover_airport_code>\w+)\)\n"

    r"(?P<departing_time_2>\d+:\d+\s(?:A|P)M)(?P<departing_days_2>\+\d)?(?P<departing_airport_2>[\w\s'-]+)\s\((?P<departing_airport_code_2>\w+)\)\n"
    r"Travel\stime:\s(?P<travel_time_2>\d+\shr\s\d+\smin)(?P<overnight_2>Overnight)?\n"
    r"(?P<arriving_time_2>\d+:\d+\s(?:A|P)M)(?P<arriving_days_2>\+\d)?(?P<arriving_airport_2>[\w\s'-]+)\s\((?P<arriving_airport_code_2>\w+)\)\n"
    r"(?P<airline_2>[\w\s]+)(?P<ticket_type_2>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_2>[\w\s-]+)\n"
    r"(?P<amenities_2>.+)$"
)
```
"""

class ParseRegex:

    def __init__(self):
        self.regex_str = (
            r"^"
            r"Departure\n"
            fr"{self._build_regex("departure_date", r"[\w,\s]+")}\n"
            fr"{self._build_regex("co2_kg", r"[\d,]+ kg CO2e")}\n"
            fr"{self._build_regex("emissions", r"(?:\+|\-)\d+%\semissions")}\n"
            r"Select flight\n"
            fr"{self._build_price_regex()}\n"

            fr"{self._build_flight_regex(1)}"

            fr"{self._build_regex("layover_time", r"\d+\shr\s\d+\smin")}\slayover"
            fr"{self._build_regex("layover_airport", r"[\w\s'-]+")}\s"
            fr"\({self._build_regex("layover_airport_code", r"\w+")}\)\n"

            fr"{self._build_flight_regex(2)}"
            fr"$"
        )

    def __str__(self):
        return self.regex_str

    @staticmethod
    def _build_regex(group_name: str, raw_str: str) -> str:
        return rf"(?P<{group_name}>{raw_str})"    

    def _build_price_regex(self) -> str:
        CURRENCY_SYMBOLS = ["$", "€", "£", "₹", "¥", "₩"]
        symbols_str = "".join(CURRENCY_SYMBOLS)
        return self._build_regex("price", fr"[{symbols_str}][\d,]+")
        
    def _build_leg_regex(self, flight_type: str, leg_num: int) -> str:
        group_names = (
            f"{flight_type}_time_{leg_num}",
            f"{flight_type}_days_{leg_num}",
            f"{flight_type}_airport_{leg_num}",
            f"{flight_type}_airport_code_{leg_num}"
        )

        return (
            fr"{self._build_regex(group_names[0], r"\d+:\d+\s(?:A|P)M")}"  # eg. departing_time_1
            fr"{self._build_regex(group_names[1], r"\+\d")}?"              # eg. departing_days_1
            fr"{self._build_regex(group_names[2], r"[\w\s'-]+")}\s"        # eg. departing_airport_1
            fr"\({self._build_regex(group_names[3], r"\w+")}\)\n"          # eg. departing_airport_code_1
        )

    def _build_flight_regex(self, leg_num: int) -> str:
        group_names = (
            f"travel_time_{leg_num}",
            f"overnight_{leg_num}",

            f"airline_{leg_num}",
            f"ticket_type_{leg_num}",
            f"plane_{leg_num}",
            f"flight_num_{leg_num}",
            f"amenities_{leg_num}"
        )

        ticket_types = ("Economy", "Premium Economy", "Business Class", "First Class")
        ticket_types_regex = rf"(?:{"|".join(ticket_types)})"  # i.e. r"(?:Economy|Premium Economy|Business Class|First Class)""

        return (
            fr"{self._build_leg_regex("departing", leg_num)}"
            fr"Travel\stime:\s{self._build_regex(group_names[0], r"\d+\shr\s\d+\smin")}"  # eg. travel_time_1
            fr"{self._build_regex(group_names[1], r"Overnight")}?\n"                     # eg. overnight_1
            fr"{self._build_leg_regex("arriving", leg_num)}"

            fr"{self._build_regex(group_names[2], r"[\w\s]+")}"          # eg. airline_1
            fr"{self._build_regex(group_names[3], ticket_types_regex)}"  # eg. ticket_type_1
            fr"{self._build_regex(group_names[4], r"[\w\s-]+")}"       # eg. plane_1
            fr"{self._build_regex(group_names[5], r"\w{2}\s\d+")}\n"       # eg. flight_num_1
            fr"{self._build_regex(group_names[6], r".+")}"               # eg. amenities_1
        )


def test_ParseRegex():  # 629
    parse_regex = (
        r"^Departure\n"
        r"(?P<departure_date>[\w,\s]+)\n"
        r"(?P<co2_kg>[\d,]+ kg CO2e)\n"
        r"(?P<emissions>(?:\+|\-)\d+%\semissions)\n"
        r"Select flight\n"
        r"(?P<price>[$€£₹¥₩][\d,]+)\n"

        r"(?P<departing_time_1>\d+:\d+\s(?:A|P)M)(?P<departing_days_1>\+\d)?(?P<departing_airport_1>[\w\s'-]+)\s\((?P<departing_airport_code_1>\w+)\)\n"
        r"Travel\stime:\s(?P<travel_time_1>\d+\shr\s\d+\smin)(?P<overnight_1>Overnight)?\n"
        r"(?P<arriving_time_1>\d+:\d+\s(?:A|P)M)(?P<arriving_days_1>\+\d)?(?P<arriving_airport_1>[\w\s'-]+)\s\((?P<arriving_airport_code_1>\w+)\)\n"
        r"(?P<airline_1>[\w\s]+)(?P<ticket_type_1>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_1>[\w\s-]+)(?P<flight_num_1>\w{2}\s\d+)\n"
        r"(?P<amenities_1>.+)"

        r"(?P<layover_time>\d+\shr\s\d+\smin)\slayover(?P<layover_airport>[\w\s'-]+)\s\((?P<layover_airport_code>\w+)\)\n"

        r"(?P<departing_time_2>\d+:\d+\s(?:A|P)M)(?P<departing_days_2>\+\d)?(?P<departing_airport_2>[\w\s'-]+)\s\((?P<departing_airport_code_2>\w+)\)\n"
        r"Travel\stime:\s(?P<travel_time_2>\d+\shr\s\d+\smin)(?P<overnight_2>Overnight)?\n"
        r"(?P<arriving_time_2>\d+:\d+\s(?:A|P)M)(?P<arriving_days_2>\+\d)?(?P<arriving_airport_2>[\w\s'-]+)\s\((?P<arriving_airport_code_2>\w+)\)\n"
        r"(?P<airline_2>[\w\s]+)(?P<ticket_type_2>(?:Economy|Premium Economy|Business Class|First Class))(?P<plane_2>[\w\s-]+)(?P<flight_num_2>\w{2}\s\d+)\n"
        r"(?P<amenities_2>.+)$"
    )
    new_regex = ParseRegex()

    # ind = 628
    # print(parse_regex[ind-20:ind+5])
    # print()
    # print(new_regex.regex_str[ind-20:ind+5])
    assert parse_regex == str(new_regex), "Building is not working!"


if __name__ == "__main__":
    test_ParseRegex()
