CASH_COUNT_CATEGORIES = (
    ("collection_offertory", "Collection (Offertory)", (1, 2, 5, 10, 20, 50)),
    ("candles", "Candles", (1, 2, 5, 10, 20, 50)),
    ("registry", "Registry", (1, 2, 5, 10, 20, 50, 100)),
)


def empty_cash_counts():
    return {
        key: {denomination: 0 for denomination in denominations}
        for key, _label, denominations in CASH_COUNT_CATEGORIES
    }


def normalize_cash_counts(cash_counts):
    normalized = empty_cash_counts()
    if cash_counts is None:
        return normalized
    if not isinstance(cash_counts, dict):
        raise ValueError("Cash counts must be grouped by category.")

    for category, quantities in cash_counts.items():
        if category not in normalized:
            raise ValueError(f"Unknown cash count category: {category}")
        if not isinstance(quantities, dict):
            raise ValueError(f"Cash counts for {category} must be a mapping.")

        for denomination, quantity in quantities.items():
            if type(denomination) is int:
                denomination_value = int(denomination)
            elif isinstance(denomination, str) and denomination.isdigit():
                denomination_value = int(denomination)
            else:
                raise ValueError("Cash count denominations must be whole dollars.")
            if denomination_value not in normalized[category]:
                raise ValueError(
                    f"Unsupported denomination for {category}: {denomination}"
                )
            if type(quantity) is not int or quantity < 0:
                raise ValueError("Cash quantities must be nonnegative whole numbers.")
            normalized[category][denomination_value] = quantity

    return normalized


def cash_count_totals(cash_counts):
    normalized = normalize_cash_counts(cash_counts)
    return {
        category: sum(
            quantity * denomination * 100
            for denomination, quantity in quantities.items()
        )
        for category, quantities in normalized.items()
    }
