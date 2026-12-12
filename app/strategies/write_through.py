from app import db, cache
from app.strategies import cache_aside

STRATEGY = "write_through"


def get_product(product_id: int):
    return cache_aside.get_product(product_id, STRATEGY)


def update_product(product_id: int, name: str, price: int):

    # Update SQLite first
    product = db.update_product(product_id, name, price)

    # Update Redis after successful DB update
    if product is not None:
        cache.set_cached_product(product_id, product)
        print(f"CACHE UPDATED: Product {product_id}", flush=True)

    return product