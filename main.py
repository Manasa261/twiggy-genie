from fastapi import FastAPI
from db import Session, Restaurant

app = FastAPI()  # mana web server
from auth import router
app.include_router(router)
from shop import router as shop_router
app.include_router(shop_router)
@app.get("/")
def home():
    return {"message": "Twiggy Genie is running"}

@app.get("/restaurants")
def restaurants(city: str):
    with Session() as s:
        rows = s.query(Restaurant).filter_by(city=city).all()
        return [{"id": r.id, "name": r.name, "cuisine": r.cuisine,
                 "rating": r.rating, "is_open": r.is_open} for r in rows]