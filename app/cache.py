import redis
import json

CACHE_TTL = 60

redis_client = redis.Redis(
    host="127.0.0.1",
    port=6379,
    db=0,
    decode_responses=True
)


def get_key(product_id: int):
    return f"playground:product:{product_id}"


def get_cached_product(product_id: int):
    data = redis_client.get(get_key(product_id))

    if data is None:
        return None

    return json.loads(data)


def set_cached_product(product_id: int, product: dict):
    redis_client.set(
        get_key(product_id),
        json.dumps(product),
        ex=CACHE_TTL
    )


def delete_cached_product(product_id: int):
    redis_client.delete(get_key(product_id))



def record_hit(strategy: str):
    redis_client.incr(f"playground:stats:{strategy}:hits")


def record_miss(strategy: str):
    redis_client.incr(f"playground:stats:{strategy}:misses")


def get_stats(strategy: str):
    hits, misses = redis_client.mget([
        f"playground:stats:{strategy}:hits",
        f"playground:stats:{strategy}:misses"
    ])

    hits = int(hits or 0)
    misses = int(misses or 0)

    total = hits + misses

    return {
        "strategy": strategy,
        "hits": hits,
        "misses": misses,
        "total_requests": total,
        "hit_ratio_percent": round(
            (hits / total) * 100, 2
        ) if total else 0
    }