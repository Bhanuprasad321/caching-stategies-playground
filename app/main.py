from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app import db


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI( #something like starting an express server
    title="Caching Strategies Playground",
    lifespan=lifespan
)


class ProductUpdate(BaseModel): #describes the structure of body for PUT request
    name: str
    price: int = Field(ge=0) #price should be >= 0


@app.get("/products/{product_id}") #if it is a GET request
def get_product(product_id: int):
    product = db.get_product(product_id) #call the get_product which was defined in db.py

    if product is None:#If there is not product with given id this is the exception instead of having an error
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return product


@app.put("/products/{product_id}")
def update_product(product_id: int, data: ProductUpdate):
    product = db.update_product(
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