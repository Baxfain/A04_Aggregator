from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import httpx
import asyncio
from datetime import datetime

app = FastAPI(title="Product Page Aggregator")

# Service URLs
PRODUCT_SERVICE = "http://localhost:8081"
REVIEW_SERVICE = "http://localhost:8082"
INVENTORY_SERVICE = "http://localhost:8083"
RECOMMENDATION_SERVICE = "http://localhost:8084"

# Response Models
class Product(BaseModel):
    id: str
    name: str
    description: str
    price: float
    images: List[str]
    category: str

class Review(BaseModel):
    id: str
    user_name: str
    rating: int
    comment: str
    created_at: datetime

class Inventory(BaseModel):
    sku: str
    in_stock: bool
    quantity: int
    warehouse_location: str

class RecommendedProduct(BaseModel):
    id: str
    name: str
    price: float
    image: str

class ProductPageResponse(BaseModel):
    product: Product
    reviews: Optional[List[Review]] = None
    review_summary: Optional[dict] = None
    inventory: Optional[Inventory] = None
    recommendations: Optional[List[RecommendedProduct]] = None
    aggregated_at: datetime
    partial_response: bool = False
    errors: List[str] = []


async def fetch_with_timeout(
    client: httpx.AsyncClient,
    url: str,
    timeout: float = 3.0,
    service_name: str = ""
) -> tuple[Optional[dict], Optional[str]]:
    """Fetch with timeout, return (data, error)"""
    try:
        response = await client.get(url, timeout=timeout)
        response.raise_for_status()
        return response.json(), None
    except httpx.TimeoutException:
        return None, f"{service_name} timeout"
    except httpx.HTTPStatusError as e:
        return None, f"{service_name} error: {e.response.status_code}"
    except Exception as e:
        return None, f"{service_name} error: {str(e)}"


@app.get("/products/{product_id}/full", response_model=ProductPageResponse)
async def get_product_page(product_id: str):
    """
    Aggregate product page data from multiple services.
    Uses parallel fetching with graceful degradation.
    """
    errors = []

    async with httpx.AsyncClient() as client:
        # Product is required - fail if not available
        product_data, product_error = await fetch_with_timeout(
            client,
            f"{PRODUCT_SERVICE}/products/{product_id}",
            timeout=5.0,
            service_name="Product"
        )

        if product_error:
            raise HTTPException(status_code=404, detail="Product not found")

        product = Product(**product_data)

        # Fetch optional data in parallel
        results = await asyncio.gather(
            fetch_with_timeout(
                client,
                f"{REVIEW_SERVICE}/products/{product_id}/reviews?limit=10",
                timeout=3.0,
                service_name="Reviews"
            ),
            fetch_with_timeout(
                client,
                f"{INVENTORY_SERVICE}/products/{product_id}",
                timeout=2.0,
                service_name="Inventory"
            ),
            fetch_with_timeout(
                client,
                f"{RECOMMENDATION_SERVICE}/products/{product_id}/related?limit=4",
                timeout=3.0,
                service_name="Recommendations"
            ),
            return_exceptions=True
        )

        reviews_data, reviews_error = results[0]
        inventory_data, inventory_error = results[1]
        recommendations_data, recommendations_error = results[2]

        # Process reviews
        reviews = None
        review_summary = None
        if reviews_data:
            reviews = [Review(**r) for r in reviews_data.get("reviews", [])]
            if reviews:
                ratings = [r.rating for r in reviews]
                review_summary = {
                    "average_rating": sum(ratings) / len(ratings),
                    "total_reviews": reviews_data.get("total", len(reviews)),
                    "rating_distribution": {
                        i: ratings.count(i) for i in range(1, 6)
                    }
                }
        else:
            errors.append(reviews_error)

        # Process inventory
        inventory = None
        if inventory_data:
            inventory = Inventory(**inventory_data)
        else:
            errors.append(inventory_error)

        # Process recommendations
        recommendations = None
        if recommendations_data:
            recommendations = [
                RecommendedProduct(**r)
                for r in recommendations_data.get("products", [])
            ]
        else:
            errors.append(recommendations_error)

        return ProductPageResponse(
            product=product,
            reviews=reviews,
            review_summary=review_summary,
            inventory=inventory,
            recommendations=recommendations,
            aggregated_at=datetime.utcnow(),
            partial_response=len(errors) > 0,
            errors=[e for e in errors if e]
        )


# Checkout aggregator example
class CartItem(BaseModel):
    product_id: str
    quantity: int
    price: float

class ShippingOption(BaseModel):
    id: str
    name: str
    price: float
    estimated_days: int

class CheckoutResponse(BaseModel):
    cart_items: List[CartItem]
    subtotal: float
    shipping_options: List[ShippingOption]
    estimated_tax: float
    user_addresses: List[dict]
    payment_methods: List[dict]


@app.get("/checkout/{user_id}", response_model=CheckoutResponse)
async def get_checkout_data(user_id: str):
    """Aggregate all data needed for checkout page"""

    async with httpx.AsyncClient() as client:
        # All these are required for checkout
        cart_task = client.get(f"http://cart-service:8080/users/{user_id}/cart")
        user_task = client.get(f"http://user-service:8080/users/{user_id}")
        shipping_task = client.get("http://shipping-service:8080/options")
        payment_task = client.get(f"http://payment-service:8080/users/{user_id}/methods")

        try:
            cart_resp, user_resp, shipping_resp, payment_resp = await asyncio.gather(
                cart_task, user_task, shipping_task, payment_task
            )

            cart_data = cart_resp.json()
            user_data = user_resp.json()
            shipping_data = shipping_resp.json()
            payment_data = payment_resp.json()

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Failed to load checkout data"
            )

        # Calculate derived values
        subtotal = sum(item["price"] * item["quantity"] for item in cart_data["items"])
        estimated_tax = subtotal * 0.08  # Simplified tax calculation

        return CheckoutResponse(
            cart_items=[CartItem(**item) for item in cart_data["items"]],
            subtotal=subtotal,
            shipping_options=[ShippingOption(**opt) for opt in shipping_data["options"]],
            estimated_tax=estimated_tax,
            user_addresses=user_data.get("addresses", []),
            payment_methods=payment_data.get("methods", [])
        )

##uvicorn PPL_Aggregator:app --reload
##http://127.0.0.1:8000/products/1/full