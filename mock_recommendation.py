from fastapi import FastAPI

app = FastAPI()

@app.get("/products/{product_id}/related")
def related(product_id: str, limit: int = 4):
    return {
        "products": [
            {
                "id": "2",
                "name": "Mouse Gaming",
                "price": 50,
                "image": "mouse.jpg"
            }
        ]
    }

#uvicorn mock_recommendation:app --port 8084