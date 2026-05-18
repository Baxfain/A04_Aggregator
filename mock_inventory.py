from fastapi import FastAPI

app = FastAPI()

@app.get("/products/{product_id}")
def get_inventory(product_id: str):
    return {
        "sku": "SKU123",
        "in_stock": True,
        "quantity": 12,
        "warehouse_location": "Jakarta"
    }

#uvicorn mock_inventory:app --port 8083