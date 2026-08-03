from app.core.product_rules import (
    normalize_size,
    normalize_size_system,
    size_sort_key,
)


def test_normalize_size_accepts_open_numeric_and_alpha_curves():
    assert normalize_size("10-") == "10.5"
    assert normalize_size("10½") == "10.5"
    assert normalize_size("4XL") == "XXXXL"
    assert normalize_size("XXXXL") == "XXXXL"
    assert normalize_size("5XL") == "XXXXXL"
    assert normalize_size("34/36") == "34/36"
    assert normalize_size("Talle-Nuevo") == "TALLE-NUEVO"


def test_size_sort_key_places_new_sizes_without_fixed_limits():
    numeric = ["49", "47", "48", "10-", "10"]
    assert sorted(numeric, key=size_sort_key) == [
        "10",
        "10-",
        "47",
        "48",
        "49",
    ]

    alpha = ["5XL", "XXXL", "4XL", "S", "XS", "M", "L", "XL"]
    assert [
        normalize_size(value)
        for value in sorted(alpha, key=size_sort_key)
    ] == [
        "XS",
        "S",
        "M",
        "L",
        "XL",
        "XXXL",
        "XXXXL",
        "XXXXXL",
    ]


def test_size_system_prefers_explicit_value_and_infers_known_brands():
    assert normalize_size_system(
        "EU",
        brand="Adidas",
        category="02-CALZADO",
        size="8",
    ) == "EU"
    assert normalize_size_system(
        brand="Adidas",
        category="02-CALZADO",
        size="8",
    ) == "UK"
    assert normalize_size_system(
        brand="Nike",
        category="02-CALZADO",
        size="8",
    ) == "US"
    assert normalize_size_system(
        brand="Topper",
        category="02-CALZADO",
        size="40",
    ) == "AR"
