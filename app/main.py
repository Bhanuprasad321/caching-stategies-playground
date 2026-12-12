from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import db, cache
from app.strategies import (
    cache_aside,
    write_through,
    write_around,
    write_behind
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    db.init_db()
    write_behind.start_worker()

    try:
        yield
    finally:
        write_behind.stop_worker()


app = FastAPI(
    title="Caching Strategies Playground",
    lifespan=lifespan
)


class ProductUpdate(BaseModel):
    name: str
    price: int = Field(ge=0)

STRATEGIES = {
    "none": db,
    "cache_aside": cache_aside,
    "write_through": write_through,
    "write_around": write_around,
    "write_behind": write_behind
}

@app.get("/products/{product_id}")
def get_product(
    product_id: int,
    strategy: Literal[
    "none",
    "cache_aside",
    "write_through",
    "write_around",
    "write_behind"
] = "cache_aside"
):
    product = STRATEGIES[strategy].get_product(product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product

@app.put("/products/{product_id}")
def update_product(
    product_id: int,
    data: ProductUpdate,
    strategy: Literal[
        "none",
        "cache_aside",
        "write_through",
        "write_around",
        "write_behind"
    ] = "cache_aside"
):
    product = STRATEGIES[strategy].update_product(
        product_id,
        data.name,
        data.price
    )

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product

@app.get("/stats")
def get_stats(
    strategy: Literal[
        "none",
        "cache_aside",
        "write_through",
        "write_around",
        "write_behind"
    ] = "cache_aside"
):
    return cache.get_stats(strategy)