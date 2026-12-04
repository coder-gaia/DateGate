from dategate.key_checks import CustomerKey, KeyIssue, OrderKey, find_key_issues


def test_reports_all_duplicate_rows_and_distinguishes_reference_errors() -> None:
    customers = [
        CustomerKey(8, "duplicate", True),
        CustomerKey(3, "invalid", False),
        CustomerKey(1, "accepted", True),
        CustomerKey(2, "duplicate", False),
    ]
    orders = [
        OrderKey(6, "unique", "accepted"),
        OrderKey(4, "duplicate-order", "duplicate"),
        OrderKey(3, "unknown-customer", "unknown"),
        OrderKey(2, "duplicate-order", "invalid"),
    ]

    assert find_key_issues(customers, orders) == (
        KeyIssue("customers", "customer_id", 2, "duplicate_customer_id"),
        KeyIssue("customers", "customer_id", 8, "duplicate_customer_id"),
        KeyIssue("orders", "customer_id", 2, "customer_invalid", 3),
        KeyIssue("orders", "order_id", 2, "duplicate_order_id"),
        KeyIssue("orders", "customer_id", 3, "customer_not_found"),
        KeyIssue("orders", "customer_id", 4, "customer_duplicated", 2),
        KeyIssue("orders", "order_id", 4, "duplicate_order_id"),
    )


def test_preserves_leading_zeros_and_literal_text_in_keys() -> None:
    customers = [
        CustomerKey(1, "001", True),
        CustomerKey(2, "1", True),
        CustomerKey(3, " A'B ", True),
    ]
    orders = [
        OrderKey(1, "001", "001"),
        OrderKey(2, "1", "1"),
        OrderKey(3, "ab", " A'B "),
        OrderKey(4, "AB", "A'B"),
    ]

    assert find_key_issues(customers, orders) == (
        KeyIssue("orders", "customer_id", 4, "customer_not_found"),
    )


def test_excludes_empty_and_whitespace_only_keys() -> None:
    customers = [
        CustomerKey(1, "", False),
        CustomerKey(2, "", False),
        CustomerKey(3, None, False),
    ]
    orders = [OrderKey(1, " ", ""), OrderKey(2, " ", "\t"), OrderKey(3, None, None)]

    assert find_key_issues(customers, orders) == ()


def test_handles_empty_tables() -> None:
    assert find_key_issues([], []) == ()
    assert find_key_issues([], [OrderKey(1, "0001", "0001")]) == (
        KeyIssue("orders", "customer_id", 1, "customer_not_found"),
    )
