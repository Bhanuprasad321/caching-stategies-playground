from app import db, cache

STRATEGY = "cache_aside"


def get_product(product_id: int, strategy: str = STRATEGY):

    # Check Redis first
    product = cache.get_cached_product(product_id)

    if product is not None:
        cache.record_hit(strategy)
        print(f"CACHE HIT: Product {product_id}", flush=True)
        return product

    # Cache miss
    cache.record_miss(strategy)
    print(f"CACHE MISS: Product {product_id}", flush=True)

    # Retrieve from SQLite
    product = db.get_product(product_id)

    # Populate cache if product exists
    if product is not None:
        cache.set_cached_product(product_id, product)

    return product


def update_product(product_id: int, name: str, price: int):

    # Update SQLite first
    product = db.update_product(product_id, name, price)

    # Invalidate cache after successful DB update
    if product is not None:
        cache.delete_cached_product(product_id)
        print(f"CACHE INVALIDATED: Product {product_id}", flush=True)
    return product