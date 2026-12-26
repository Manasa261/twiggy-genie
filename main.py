from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from db import Session, Restaurant
from auth import router
from shop import router as shop_router
from agent import router as agent_router
from mcp_server import attach

app = FastAPI()  # our web server
app.include_router(router)
app.include_router(shop_router)
app.include_router(agent_router)

@app.get("/")
def home():
    return RedirectResponse("/chat")  # the base link opens the app

@app.get("/restaurants")
def restaurants(city: str):
    with Session() as s:
        rows = s.query(Restaurant).filter_by(city=city).all()
        return [{"id": r.id, "name": r.name, "cuisine": r.cuisine,
                 "rating": r.rating, "is_open": r.is_open} for r in rows]

attach(app)  # must be last