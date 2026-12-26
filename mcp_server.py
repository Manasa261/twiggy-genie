from contextlib import asynccontextmanager
from fastapi import HTTPException
from starlette.responses import JSONResponse
from typing_extensions import TypedDict
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
import shop
from auth import current_user
from db import Session

mcp = MCPServer("twiggy-genie", instructions="Order food. Always show preview_order to the user "
                "and get a clear yes before calling place_order.")

# typed output schemas
class Dish(TypedDict):
    dish_id: str
    name: str
    price: int
    veg_type: str
    spice_level: int
    allergens: list[str]
    rating: float

class FoundDish(Dish):
    eta_minutes: int

class FoundRestaurant(TypedDict):
    restaurant_id: str
    name: str
    cuisine: str
    rating: float
    dishes: list[FoundDish]

class CartLine(TypedDict):
    dish_id: str
    name: str
    qty: int
    price: int
    restaurant_id: str

class Cart(TypedDict):
    items: list[CartLine]
    total: int

class Preview(Cart):
    confirmation_id: str
    over_budget: bool
    needs_high_value_confirmation: bool

class OrderStatus(TypedDict):
    order_id: str
    status: str
    total: int
    items: list[CartLine]

def run(ctx: Context, fn, *args):  # find the user from the bearer token, then call shop.py
    try:
        with Session.begin() as s:
            user = current_user(s, ctx.headers.get("authorization", ""))
            return fn(s, user, *args)
    except HTTPException as e:
        raise ToolError(e.detail)

@mcp.tool()
def search_restaurants(ctx: Context, cuisine: str | None = None, max_price: int | None = None,
                       min_rating: float = 0, max_eta: int | None = None, min_spice: int = 0,
                       dish: str | None = None) -> list[FoundRestaurant]:
    """Find open restaurants with dishes safe for the user. Use dish for a food name such as biryani or
    noodles. cuisine is only a type like South Indian. min_spice is 0-5, max_eta is minutes."""
    return run(ctx, shop.search_restaurants, cuisine, max_price, min_rating, max_eta, min_spice, dish)

@mcp.tool()
def get_menu(ctx: Context, restaurant_id: str) -> list[Dish]:
    """Menu of one restaurant, only dishes safe for the user."""
    return run(ctx, shop.get_menu, restaurant_id)

@mcp.tool()
def add_to_cart(ctx: Context, dish_id: str, qty: int = 1) -> Cart:
    """Set the quantity of a dish in the cart. qty 0 removes it."""
    return run(ctx, shop.add_to_cart, dish_id, qty)

@mcp.tool()
def view_cart(ctx: Context) -> Cart:
    """Show the cart."""
    return run(ctx, shop.view_cart)

@mcp.tool()
def preview_order(ctx: Context) -> Preview:
    """Preview the order and get a confirmation id. Show it to the user and wait for yes."""
    return run(ctx, shop.preview_order)

@mcp.tool()
def place_order(ctx: Context, confirmation_id: str, confirm_high_value: bool = False) -> OrderStatus:
    """Place the order only after the user said yes. Above Rs 2000 ask again, then set confirm_high_value."""
    return run(ctx, shop.place_order, confirmation_id, confirm_high_value)

@mcp.tool()
def track_order(ctx: Context, order_id: str = "") -> OrderStatus:
    """Current status of an order. Leave order_id empty for the latest order."""
    return run(ctx, shop.track_order, order_id)

@mcp.tool()
def cancel_order(ctx: Context, order_id: str = "") -> OrderStatus:
    """Cancel an order that has not left the restaurant. Leave order_id empty for the latest order."""
    return run(ctx, shop.cancel_order, order_id)

class RequireToken:  # 401 for /mcp without a valid token
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            try:
                with Session() as s:
                    current_user(s, headers.get(b"authorization", b"").decode())
            except HTTPException:
                return await JSONResponse({"error": "Invalid token"}, 401)(scope, receive, send)
        await self.app(scope, receive, send)

def attach(app):  # serve MCP (Streamable HTTP) at /mcp
    mcp_app = mcp.streamable_http_app(
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))

    @asynccontextmanager
    async def lifespan(_):
        async with mcp.session_manager.run():
            yield

    app.router.lifespan_context = lifespan
    app.mount("/", RequireToken(mcp_app))  # keep this after all other routes