from fastapi import FastAPI

app = FastAPI()

@app.get("/products/{product_id}")
def get_product(product_id: str):
    return {
        "id": product_id,
        "name": "Laptop Gaming",
        "description": "RTX Laptop",
        "price": 1500,
        "images": ["img1.jpg"],
        "category": "Electronics"
    }

#uvicorn mock_product:app --port 8081