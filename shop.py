import math, re, secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Header, HTTPException
from sqlalchemy import JSON, update
from sqlalchemy.orm import Mapped, mapped_column
from db import Base, engine, Session, Restaurant, Dish
from auth import current_user

router = APIRouter()

class CartItem(Base):
    __tablename__ = "cart_items"
    user_id: Mapped[int] = mapped_column(primary_key=True)
    dish_id: Mapped[str] = mapped_column(primary_key=True)
    qty: Mapped[int]

class Confirmation(Base):
    __tablename__ = "confirmations"
    id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    cart: Mapped[dict] = mapped_column(JSON)
    total: Mapped[int]
    expires: Mapped[float]
    used: Mapped[bool] = mapped_column(default=False)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    items: Mapped[list] = mapped_column(JSON)
    total: Mapped[int]
    created: Mapped[float]
    cancelled: Mapped[bool] = mapped_column(default=False)

Base.metadata.create_all(engine)

def now():
    return datetime.now(timezone.utc).timestamp()

def is_open(r):
    t = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M")  # IST
    start, end = r.open_hours.split("-")
    inside = start <= t < end if start < end else (t >= start or t < end)
    return r.is_open and inside

# everyday words people type, mapped to the dataset's allergen names
ALIASES = {"curd": "dairy", "milk": "dairy", "paneer": "dairy", "butter": "dairy", "cheese": "dairy",
           "ghee": "dairy", "yogurt": "dairy", "lactose": "dairy", "wheat": "gluten", "maida": "gluten",
           "soya": "soy", "groundnut": "peanut", "peanuts": "peanut", "nuts": "tree_nut", "cashew": "tree_nut",
           "almond": "tree_nut", "tree nut": "tree_nut", "eggs": "egg", "prawn": "shellfish",
           "prawns": "shellfish", "seafood": "shellfish"}

def allergen_names(allergens):
    names = set()
    for a in allergens:
        a = a.lower().strip().removeprefix("no ").strip()
        names.add(ALIASES.get(a, a))
        if a == "nuts":
            names.add("peanut")
    return names

def unsafe(dish, user):  # guardrail: reason why this user must not eat it
    bad = set(dish.allergens) & allergen_names(user.allergens)
    if bad:
        return "contains " + ", ".join(sorted(bad))
    allowed = {"veg": ["veg"], "jain": ["veg"], "eggetarian": ["veg", "egg"],
               "nonveg": ["veg", "egg", "nonveg"]}[user.diet]
    if dish.veg_type not in allowed or (user.diet == "jain" and not dish.jain_friendly):
        return "does not match " + user.diet + " diet"

def travel_minutes(s, r, city):  # distance from city centre, about 3 min per km
    rows = s.query(Restaurant).filter_by(city=city).all()
    lat = sum(x.lat for x in rows) / len(rows)
    lng = sum(x.lng for x in rows) / len(rows)
    km = 111 * math.hypot(r.lat - lat, (r.lng - lng) * math.cos(math.radians(lat)))
    return round(km * 3)

def dish_info(d):
    return {"dish_id": d.id, "name": d.name, "price": d.price, "veg_type": d.veg_type,
            "spice_level": d.spice_level, "allergens": d.allergens, "rating": d.rating}

# the diet and allergy filters already handle these words, so they are not dish or cuisine names
IGNORE = {"jain", "veg", "vegetarian", "nonveg", "eggetarian", "gluten", "dairy", "free",
          "food", "meal", "lunch", "dinner", "light"}

def search_restaurants(s, user, cuisine=None, max_price=None, min_rating=0, max_eta=None, min_spice=0, dish=None):
    words = [w for w in re.findall(r"[a-z]+", (dish or "").lower()) if w not in IGNORE]
    if cuisine and all(w in IGNORE for w in re.findall(r"[a-z]+", cuisine.lower())):
        cuisine = None
    out = []
    restaurants = s.query(Restaurant).filter_by(city=user.city).all()
    if not any(is_open(r) for r in restaurants):
        raise HTTPException(400, "All restaurants are closed now. Most open from 10 AM to 11 PM IST")
    for r in restaurants:
        if not is_open(r) or r.rating < min_rating or (cuisine and r.cuisine.lower() != cuisine.lower()):
            continue
        travel = travel_minutes(s, r, user.city)
        dishes = []
        for d in s.query(Dish).filter_by(restaurant_id=r.id):
            eta = d.prep_minutes + travel
            if not all(w in d.name.lower() for w in words):
                continue
            if unsafe(d, user) or d.spice_level < min_spice or (max_price and d.price > max_price) or (max_eta and eta > max_eta):
                continue
            dishes.append({**dish_info(d), "eta_minutes": eta})
        if dishes:
            dishes.sort(key=lambda x: -x["rating"])
            out.append({"restaurant_id": r.id, "name": r.name, "cuisine": r.cuisine,
                        "rating": r.rating, "dishes": dishes[:3]})
    return sorted(out, key=lambda x: -x["rating"])[:5]

def get_menu(s, user, restaurant_id):
    return [dish_info(d) for d in s.query(Dish).filter_by(restaurant_id=restaurant_id) if not unsafe(d, user)]

def view_cart(s, user):
    items = []
    for c in s.query(CartItem).filter_by(user_id=user.id).order_by(CartItem.dish_id):
        d = s.get(Dish, c.dish_id)
        items.append({"dish_id": d.id, "name": d.name, "qty": c.qty, "price": d.price,
                      "restaurant_id": d.restaurant_id})
    return {"items": items, "total": sum(i["price"] * i["qty"] for i in items)}

def add_to_cart(s, user, dish_id, qty=1):  # qty 0 removes the dish
    item = s.get(CartItem, (user.id, dish_id))
    if qty <= 0:
        if item:
            s.delete(item)
            s.flush()
        return view_cart(s, user)
    d = s.get(Dish, dish_id)
    if not d:
        raise HTTPException(404, "Dish not found")
    if unsafe(d, user):
        raise HTTPException(400, "Blocked: " + unsafe(d, user))
    r = s.get(Restaurant, d.restaurant_id)
    if r.city != user.city or not is_open(r):
        raise HTTPException(400, "Restaurant is closed or not in your city")
    if any(i["restaurant_id"] != r.id for i in view_cart(s, user)["items"]):
        raise HTTPException(400, "Cart has another restaurant. Remove those items first")
    if item:
        item.qty = qty
    else:
        s.add(CartItem(user_id=user.id, dish_id=dish_id, qty=qty))
    s.flush()
    return view_cart(s, user)

def check_cart(s, user):
    cart = view_cart(s, user)
    if not cart["items"]:
        raise HTTPException(400, "Cart is empty")
    for i in cart["items"]:
        d = s.get(Dish, i["dish_id"])
        if unsafe(d, user) or not is_open(s.get(Restaurant, d.restaurant_id)):
            raise HTTPException(400, i["name"] + " cannot be ordered now")
    return cart

def preview_order(s, user):
    cart = check_cart(s, user)
    c = Confirmation(id=secrets.token_urlsafe(12), user_id=user.id, cart=cart,
                     total=cart["total"], expires=now() + 600)
    s.add(c)
    return {**cart, "confirmation_id": c.id, "over_budget": c.total > user.budget,
            "needs_high_value_confirmation": c.total > 2000}

def place_order(s, user, confirmation_id, confirm_high_value=False):
    c = s.get(Confirmation, confirmation_id)
    if not c or c.user_id != user.id or c.used or c.expires < now():
        raise HTTPException(400, "Invalid or expired confirmation id")
    if check_cart(s, user) != c.cart:
        raise HTTPException(400, "Cart changed. Preview again")
    if c.total > 2000 and not confirm_high_value:
        raise HTTPException(400, "Above Rs 2000: ask the user again, then set confirm_high_value")
    done = s.execute(update(Confirmation).where(Confirmation.id == c.id, Confirmation.used == False).values(used=True))
    if done.rowcount != 1:  # already used by another request
        raise HTTPException(400, "Confirmation id already used")
    order = Order(id=secrets.token_hex(6), user_id=user.id, items=c.cart["items"], total=c.total, created=now())
    s.add(order)
    s.query(CartItem).filter_by(user_id=user.id).delete()
    s.flush()
    return order_info(order)

def order_info(o):  # status simulator: moves forward with time
    age = now() - o.created
    status = "PLACED"
    for after, name in [(30, "ACCEPTED"), (60, "PREPARING"), (180, "OUT_FOR_DELIVERY"), (300, "DELIVERED")]:
        if age >= after:
            status = name
    return {"order_id": o.id, "status": "CANCELLED" if o.cancelled else status,
            "total": o.total, "items": o.items}

def find_order(s, user, order_id):  # no id means the latest order
    if order_id:
        o = s.get(Order, order_id)
    else:
        o = s.query(Order).filter_by(user_id=user.id).order_by(Order.created.desc()).first()
    if not o or o.user_id != user.id:
        raise HTTPException(404, "Order not found")
    return o

def track_order(s, user, order_id):
    return order_info(find_order(s, user, order_id))

def cancel_order(s, user, order_id):
    o = find_order(s, user, order_id)
    if order_info(o)["status"] not in ("PLACED", "ACCEPTED", "PREPARING"):
        raise HTTPException(400, "Too late to cancel")
    o.cancelled = True
    return order_info(o)

def run(fn, authorization, *args):
    with Session.begin() as s:
        return fn(s, current_user(s, authorization), *args)

@router.get("/search")
def api_search(cuisine: str | None = None, max_price: int | None = None, min_rating: float = 0,
               max_eta: int | None = None, min_spice: int = 0, dish: str | None = None, authorization: str = Header("")):
    return run(search_restaurants, authorization, cuisine, max_price, min_rating, max_eta, min_spice, dish)

@router.get("/menu/{restaurant_id}")
def api_menu(restaurant_id: str, authorization: str = Header("")):
    return run(get_menu, authorization, restaurant_id)

@router.get("/cart")
def api_cart(authorization: str = Header("")):
    return run(view_cart, authorization)

@router.post("/cart")
def api_add(dish_id: str, qty: int = 1, authorization: str = Header("")):
    return run(add_to_cart, authorization, dish_id, qty)

@router.post("/orders/preview")
def api_preview(authorization: str = Header("")):
    return run(preview_order, authorization)

@router.post("/orders")
def api_place(confirmation_id: str, confirm_high_value: bool = False, authorization: str = Header("")):
    return run(place_order, authorization, confirmation_id, confirm_high_value)

@router.get("/orders/{order_id}")
def api_track(order_id: str, authorization: str = Header("")):
    return run(track_order, authorization, order_id)

@router.post("/orders/{order_id}/cancel")
def api_cancel(order_id: str, authorization: str = Header("")):
    return run(cancel_order, authorization, order_id)