from fastapi import FastAPI

from store import display, names

app = FastAPI()


@app.get("/catalog")
def catalog():
    return [display(name) for name in names()]
