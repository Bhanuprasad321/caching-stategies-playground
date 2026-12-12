from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import db, cache
from app.strategies import cache_aside


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Caching Strategies Playground",
    lifespan=lifespan
)


class ProductUpdate(BaseModel):
    name: str
    price: int = Field(ge=0)


@app.get("/products/{product_id}")
def get_product(
    product_id: int,
    strategy: Literal["none", "cache_aside"] = "cache_aside"
):
    if strategy == "none":
        product = db.get_product(product_id)
    else:
        product = cache_aside.get_product(product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


@app.put("/products/{product_id}")
def update_product(product_id: int, data: ProductUpdate):

    product = cache_aside.update_product(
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
def get_stats():
    return cache.get_stats("cache_aside")