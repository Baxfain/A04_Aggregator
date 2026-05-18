from fastapi import FastAPI

app = FastAPI()

@app.get("/products/{product_id}/reviews")
def get_reviews(product_id: str, limit: int = 10):
    return {
        "total": 2,
        "reviews": [
            {
                "id": "1",
                "user_name": "Budi",
                "rating": 5,
                "comment": "Bagus",
                "created_at": "2026-05-18T10:00:00"
            },
            {
                "id": "2",
                "user_name": "Andi",
                "rating": 4,
                "comment": "Lumayan",
                "created_at": "2026-05-18T11:00:00"
            }
        ]
    }

#uvicorn mock_review:app --port 8082