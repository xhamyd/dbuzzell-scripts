from csv import DictWriter
from pathlib import Path

import pymupdf


def _build_groups_between_inds(inds_list: list[int], arr_length: int):
    """
    Generic function that provides the start/end indices as groupings,
        from a list of start indices. Useful when you know the headers
        of every text section, and want to capture all the text rows
        between the headers.

        e.g. [0, 5, 6, 9] -> [(0, 5), (5, 6), (6, 9), (9, arr_length)]
    """
    assert inds_list == sorted(inds_list), "Indices list must be sorted!"
    assert arr_length >= inds_list[-1], "The last index of the array must be at least the final start_i"

    groups = list()
    for ind, start_i in enumerate(inds_list):
        end_i = arr_length if ind == len(inds_list) - 1 else inds_list[ind + 1]
        groups.append((start_i, end_i))
    return groups


def _colon_split(line: str) -> dict[str, str]:
    key, val = line.split(": ", maxsplit=1)
    return {key: val}


def _provider_sections(lines: list[str]) -> list[list[str]]:
    provider_headers = list()
    for ind, line in enumerate(lines):
        if line.isupper() \
                and ":" not in line \
                and ind-1 not in provider_headers \
                and ind-2 not in provider_headers:
            provider_headers.append(ind)

    ind_groups = _build_groups_between_inds(provider_headers, len(lines))
    temp_page = [lines[start_i:end_i] for start_i, end_i in ind_groups]
    return temp_page


def _provider_details(section: list[str]):
    comma_inds = [ind for ind, line in enumerate(section) if ":" in line]
    groups = _build_groups_between_inds(comma_inds, len(section))
    details = [" ".join(section[start_i:end_i]) for start_i, end_i in groups]
    res = dict()
    for line in details:
        res |= _colon_split(line)
    return res


def _build_page(lines: list[str], type: str = "other"):
    """Returns page_data (list[dict[str, str]]) and headers (list[str])."""
    page = list()
    headers = list()

    if type == "cover":
        section = dict()
        # assert lines[0] == "Search Criteria"
        for line in lines[1:4]:  # [lines[1], lines[2], lines[3]]
            section |= _colon_split(line)
        section["Created"] = lines[4].lstrip("Created on ")

        page.append(section)
        headers += section.keys()
    elif type == "disclaimer":
        _ = lines.pop()  # Remove the page number
        section = dict()

        res = ""
        for line in lines[1:]:
            if line.endswith("-"):  # It's auto-hyphenated,
                res += line[:-1]    # ...so drop the hyphen
            else:                   # Otherwise,
                res += line + " "   # ...add a space in between lines
        section[lines[0]] = res

        page.append(section)
        headers += section.keys()
    else:
        # Split lines into each provider's section
        sections = _provider_sections(lines)
        for section in sections:
            provider = dict()
            if section[0] == 'PREMIER':
                pass

            # Build provider name
            if ":" in section[1]:
                # Provider name fits in one line
                provider["provider"] = section[0]
                remaining_ind = 1  # only one line to skip
            else:
                # Provider extends to second line
                provider["provider"] = " ".join(section[:2])
                remaining_ind = 2  # two lines to skip

            provider |= _provider_details(section[remaining_ind:])
            headers += [header for header in provider.keys() if header not in headers]
            page.append(provider)

    return page, headers


def parse_provider_results(pdf_file: Path) -> list[list[dict[str, str]]]:
    doc = pymupdf.open(pdf_file)
    pages = [ocr_page.get_text().splitlines() for ocr_page in doc]

    cover_page, _ = _build_page(pages[0], "cover")
    disclaimer_page, _ = _build_page(pages[1], "disclaimer")
    other_pages_text = list()
    for page in pages[2:]:
        _ = page.pop()  # Remove the page number
        other_pages_text += page
    other_page, headers = _build_page(other_pages_text)
    return dict(cover=cover_page[0], disclaimer=disclaimer_page[0], other=other_page, headers=headers)

if __name__ == "__main__":
    PDF_FILE = Path(r"C:\Users\xhamy\Desktop\provider_results.pdf")
    OUTPUT_FILE = PDF_FILE.with_suffix(".csv")    

    print(f"Parsing {PDF_FILE}...")
    page_data = parse_provider_results(PDF_FILE)
    print(page_data["cover"])

    print(f"Writing results to {OUTPUT_FILE}...")
    with OUTPUT_FILE.open("w", newline="") as out_f:
        writer = DictWriter(out_f, fieldnames=page_data["headers"])
        writer.writeheader()
        writer.writerows(page_data["other"])
    print("Done!")
