import json
from sqlalchemy.dialects.postgresql import insert
from db import Base, engine, Session, Restaurant, Dish

Base.metadata.create_all(engine)

def load(path, model):
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    for i in range(0, len(rows), 500):  # 500 rows chopuna
        with Session.begin() as s:      # prathi batch save avuthundi
            s.execute(insert(model).values(rows[i:i+500]).on_conflict_do_nothing())
        print(model.__tablename__, min(i + 500, len(rows)))

load("data/restaurants.json", Restaurant)
load("data/dishes.json", Dish)