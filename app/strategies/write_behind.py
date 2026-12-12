import threading

from app import db, cache
from app.strategies import cache_aside

STRATEGY = "write_behind"
FLUSH_INTERVAL = 30

pending_updates = {}

lock = threading.Lock()
stop_event = threading.Event()

worker_thread = None


def get_product(product_id: int):

    with lock:

        # Protect pending updates from TTL expiration
        if product_id in pending_updates:

            product = cache.get_cached_product(product_id)

            if product is not None:
                cache.record_hit(STRATEGY)
                return product

            cache.record_miss(STRATEGY)

            name, price, _ = pending_updates[product_id]

            product = {
                "id": product_id,
                "name": name,
                "price": price
            }

            cache.set_cached_product(product_id, product)

            return product

        return cache_aside.get_product(
            product_id, STRATEGY
        )


def update_product(product_id: int, name: str, price: int):

    # Our playground contains exactly 100 products
    if not 1 <= product_id <= 100:
        return None

    product = {
        "id": product_id,
        "name": name,
        "price": price
    }

    with lock:

        # Update Redis immediately
        cache.set_cached_product(product_id, product)

        # Buffer the database update
        pending_updates[product_id] = (
            name, price, product_id
        )

        print(
            f"QUEUED: Product {product_id} | "
            f"Pending: {len(pending_updates)}",
            flush=True
        )

    return product


def flush_pending():

    with lock:

        if not pending_updates:
            return 0

        updates = list(pending_updates.values())

        count = db.batch_update_products(updates)

        # Clear only after successful DB commit
        pending_updates.clear()

        print(
            f"FLUSHED: {count} products to SQLite",
            flush=True
        )

        return count


def flush_worker():

    while not stop_event.wait(FLUSH_INTERVAL):

        try:
            flush_pending()

        except Exception as error:
            print(f"FLUSH FAILED: {error}", flush=True)


def start_worker():

    global worker_thread

    stop_event.clear()

    worker_thread = threading.Thread(
        target=flush_worker,
        daemon=True
    )

    worker_thread.start()

    print("Write-Behind worker started", flush=True)


def stop_worker():

    stop_event.set()

    if worker_thread is not None:
        worker_thread.join()

    # Persist remaining updates on graceful shutdown
    flush_pending()

    print("Write-Behind worker stopped", flush=True)