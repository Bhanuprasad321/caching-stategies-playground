from app.strategies import cache_aside

STRATEGY = "write_around"


def get_product(product_id: int):
    return cache_aside.get_product(
        product_id, STRATEGY
    )


def update_product(product_id: int, name: str, price: int):
    return cache_aside.update_product(
        product_id, name, price
    )