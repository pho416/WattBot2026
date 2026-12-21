"""Stage 18A serializer contract cases: (case_id, category, question, answer_unit, raw_answer_value, expected).

Revised in the Stage 18B closure: scalar-vs-list is decided from value *shape* only, never from question wording.
"""
from __future__ import annotations

Q_GENERIC = "What is the value?"
Q_MULTI = "What are the 2006 and 2024 values, in GW?"

CASES = [
    ("thousands_scalar_q171", "thousands_integer", "Above what daily withdrawal capacity must a user register?", "gallons per day", "100,000", "100000"),
    ("thousands_leading_zero_group", "thousands_integer", Q_GENERIC, "MWh", "1,050", "1050"),
    ("thousands_millions_zero_groups", "thousands_integer", Q_GENERIC, "tokens", "1,000,000", "1000000"),
    ("thousands_millions_zero_groups_multi_wording", "thousands_integer", Q_MULTI, "tokens", "1,000,000", "1000000"),
    ("thousands_plus_sign_zero_group", "thousands_integer", Q_GENERIC, "MWh", "+12,000", "+12000"),
    ("thousands_decimal_zero_group", "decimal", Q_GENERIC, "MWh", "1,000.5", "1000.5"),
    ("ambiguous_15_100", "ambiguous_preserved", Q_GENERIC, "GW", "15,100", "15,100"),
    ("ambiguous_15_100_multi_wording_same", "ambiguous_preserved", Q_MULTI, "GW", "15,100", "15,100"),
    ("ambiguous_1_234", "ambiguous_preserved", Q_GENERIC, "MWh", "1,234", "1,234"),
    ("ambiguous_12_345_678", "ambiguous_preserved", Q_GENERIC, "tokens", "12,345,678", "12,345,678"),
    ("ambiguous_negative_1_234", "ambiguous_preserved", Q_GENERIC, "USD", "-1,234", "-1,234"),
    ("ambiguous_decimal_1_234_56", "ambiguous_preserved", Q_GENERIC, "MWh", "1,234.56", "1,234.56"),
    ("ambiguous_decimal_comma_pair", "ambiguous_preserved", Q_GENERIC, "GW", "14,6", "14,6"),
    ("plain_integer", "plain_integer", Q_GENERIC, "GW", "100000", "100000"),
    ("plain_decimal", "decimal", Q_GENERIC, "GW", "14.6", "14.6"),
    ("plain_negative_decimal", "negative", Q_GENERIC, "percent", "-3.5", "-3.5"),
    ("scientific_notation", "scientific", Q_GENERIC, "FLOPs", "3.14e23", "3.14e23"),
    ("scientific_negative_exp", "scientific", Q_GENERIC, "kg", "1.5E-3", "1.5E-3"),
    ("bare_list_q515", "bare_numeric_list", Q_MULTI, "GW", "15,14.6", "(15,14.6)"),
    ("bare_list_q515_generic_wording_same", "bare_numeric_list", Q_GENERIC, "GW", "15,14.6", "(15,14.6)"),
    ("bare_list_spaced", "bare_numeric_list", Q_MULTI, "GW", "15, 14.6", "(15,14.6)"),
    ("bare_list_three", "bare_numeric_list", Q_MULTI, "GW", "1,2.5,-3", "(1,2.5,-3)"),
    ("bare_list_years", "bare_numeric_list", Q_MULTI, "year", "2006,2024", "(2006,2024)"),
    ("bare_list_leading_zero_first_group", "bare_numeric_list", Q_MULTI, "GW", "0,500", "(0,500)"),
    ("bracketed_tuple", "already_structured", Q_MULTI, "GW", "(15,14.6)", "(15,14.6)"),
    ("bracketed_range", "already_structured", Q_MULTI, "GW", "[15, 14.6]", "[15, 14.6]"),
    ("bracketed_set", "already_structured", Q_MULTI, "GW", "{a, b}", "{a, b}"),
    ("prose_with_comma", "prose", Q_GENERIC, "is_blank", "Texas, USA", "Texas, USA"),
    ("prose_digits_comma", "prose", Q_GENERIC, "is_blank", "In 2020, 1,000 users", "In 2020, 1,000 users"),
    ("identifier_comma", "identifier", Q_GENERIC, "is_blank", "luccioni2025a, strubell2019", "luccioni2025a, strubell2019"),
    ("identifier_alnum", "identifier", Q_GENERIC, "is_blank", "GPT-3", "GPT-3"),
    ("identifier_numeric_comma_text", "identifier", Q_GENERIC, "is_blank", "A100,H100", "A100,H100"),
    ("boolean_word", "boolean", Q_GENERIC, "is_blank", "yes", "1"),
    ("boolean_numeric", "boolean", Q_GENERIC, "is_blank", "0", "0"),
    ("percent_symbol_strip_existing", "unit_strip", Q_GENERIC, "percent", "53%", "53"),
    ("abstention", "abstention", Q_GENERIC, "GW", "is_blank", "is_blank"),
]
