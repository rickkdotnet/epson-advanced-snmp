"""Condition messages rendered in the configured Home Assistant language.

Machine codes remain available separately for automations. Only known messages
and numeric codes are rendered; the SNMP payload never reaches attributes.
"""

import re

_MESSAGES = {
    "low_paper": ("Paper is low", "Papier is bijna op"),
    "paper_out": ("Out of paper", "Papier is op"),
    "low_ink": ("Ink is low", "Inkt is bijna op"),
    "no_ink": ("Out of ink", "Inkt is op"),
    "cover_open": ("Cover is open", "Klep staat open"),
    "paper_jam": ("Paper jam", "Papierstoring"),
    "offline": ("Printer reports offline", "Printer meldt dat hij offline is"),
    "service_required": ("Service required", "Service nodig"),
    "input_tray_missing": ("Input tray missing", "Invoerlade ontbreekt"),
    "output_tray_missing": ("Output tray missing", "Uitvoerlade ontbreekt"),
    "supply_missing": ("Supply missing", "Verbruiksartikel ontbreekt"),
    "output_near_full": ("Output tray nearly full", "Uitvoerlade is bijna vol"),
    "output_full": ("Output tray full", "Uitvoerlade is vol"),
    "input_tray_empty": ("Input tray empty", "Invoerlade is leeg"),
    "maintenance_overdue": ("Maintenance overdue", "Onderhoud is achterstallig"),
    "wrong_paper": ("Incorrect paper", "Verkeerd papier"),
    "st2_fault": ("Epson reports a fault", "Epson meldt een fout"),
}
_NUMERIC_MESSAGES = {
    "hr_bit": ("Unknown printer error bit {value}", "Onbekende printerfoutbit {value}"),
    "st2_error": ("Epson error 0x{value}", "Epson-fout 0x{value}"),
    "st2_warning": ("Epson warning 0x{value}", "Epson-waarschuwing 0x{value}"),
}
_NUMERIC_CODE = re.compile(r"(hr_bit)_([0-9]+)|(st2_error|st2_warning)_([0-9a-f]{2})")


def message(language: str, code: str, input_row: int | None = None) -> str:
    """Map a condition or numeric code to a human-readable message."""
    index = int(language.lower().replace("_", "-").split("-", 1)[0] == "nl")
    inputs = {
        1: ("the rear feeder", "de achterste papierinvoer"),
        2: ("cassette 1", "lade 1"),
        3: ("cassette 2", "lade 2"),
        4: ("the rear manual feed", "de handmatige achterinvoer"),
        5: ("the CD tray", "de cd-lade"),
    }
    if code in {"paper_out", "input_tray_empty"} and input_row in inputs:
        return ("Out of paper in {}", "Papier op in {}")[index].format(inputs[input_row][index])
    if code in _MESSAGES:
        return _MESSAGES[code][index]
    if match := _NUMERIC_CODE.fullmatch(code):
        prefix, decimal, st2_prefix, hexadecimal = match.groups()
        return _NUMERIC_MESSAGES[prefix or st2_prefix][index].format(
            value=decimal or hexadecimal
        )
    return ("Unknown printer condition", "Onbekende printerconditie")[index]
