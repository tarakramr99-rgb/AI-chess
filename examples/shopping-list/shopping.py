"""A small shopping list: add things, then see what they cost."""


def add(items, name, price, amount=1):
    """Put one thing on the list."""
    items.append({"name": name, "price": price, "amount": amount})


def total(items):
    """What everything costs together."""
    return sum(item["price"] for item in items)


if __name__ == "__main__":
    basket = []
    add(basket, "Bread", 2.50)
    add(basket, "Apple", 0.40, 6)
    print("Total:", total(basket))
