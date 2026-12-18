import sqlite3
from contextlib import closing


def names():
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE products(name TEXT)")
        db.execute("INSERT INTO products VALUES ('tea')")
        return [row[0] for row in db.execute("SELECT name FROM products ORDER BY name")]


def display(value):
    return value.strip(" ")
