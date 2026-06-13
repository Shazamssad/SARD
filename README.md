# ecom-final

This repository follows the `ecom-final` structure from the thesis document:

- `gateway/`
- `user-service/`
- `product-service/`
- `cart-service/`
- `order-service/`
- `payment-service/`
- `shipping-service/`
- `ai-service/`

The stack uses Django/DRF for the business services and FastAPI for `ai-service`, with each service owning its own local SQLite database. The gateway routes public traffic to the correct service using Nginx, matching the architecture shown in the document.

## Local run

Install the shared Python dependencies:

```bash
pip install -e .
```

Run each service from its folder:

```bash
cd ecom-final/user-service && python manage.py runserver 0.0.0.0:8000
cd ecom-final/product-service && python manage.py runserver 0.0.0.0:8001
cd ecom-final/cart-service && python manage.py runserver 0.0.0.0:8002
cd ecom-final/order-service && python manage.py runserver 0.0.0.0:8003
cd ecom-final/payment-service && python manage.py runserver 0.0.0.0:8004
cd ecom-final/shipping-service && python manage.py runserver 0.0.0.0:8005
cd ecom-final/ai-service && uvicorn app:app --reload --port 8006
```

## Docker

Use the root `docker-compose.yml` to start the full stack, including the gateway and Neo4j.

## Main endpoints

- `GET /api/auth/`, `GET /api/users/`
- `GET /api/products/`
- `GET /api/cart/`
- `GET /api/orders/`
- `GET /api/payment/`
- `GET /api/shipping/`
- `GET /api/ai/`
