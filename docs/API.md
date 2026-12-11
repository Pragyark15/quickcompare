# REST API

Interactive docs with request bodies: `/docs`. Authenticated calls send `Authorization: Bearer <token>`.

| Method and path | Who | Purpose |
|---|---|---|
| POST `/api/auth/register`, `/login`; GET `/me` | all | Accounts |
| GET `/api/compare?q=&platform=&min_price=&max_price=&in_stock=&sort=` | public | Compare prices |
| GET `/api/compare/platforms`, `/api/compare/{id}/history` | public | Platforms, price history |
| POST `/api/compare/basket` | public | Cart total per platform with delivery |
| GET `/api/products?q=&category_id=&sort=&page=`, `/api/products/{id}`, `/api/categories` | public | Marketplace |
| POST / GET `/api/orders`, GET `/api/orders/{id}` | customer | Checkout, history |
| GET / POST `/api/vendor/products`, PUT / DELETE `/api/vendor/products/{id}` | approved vendor | Product CRUD |
| GET `/api/vendor/orders`, PATCH `/api/vendor/orders/{id}` | vendor | Orders and status |
| GET `/api/admin/vendors`, PATCH `/api/admin/vendors/{id}` | admin | Approve or reject |
| GET `/api/admin/products`, PATCH `/api/admin/products/{id}?active=` | admin | Moderate products |
| POST / PUT / DELETE `/api/admin/categories` | admin | Categories |
| GET `/api/admin/orders`, POST `/api/admin/settlements/{id}` | admin | Orders and payouts |
| POST `/api/admin/refresh-prices`, GET `/api/admin/refresh-runs` | admin | Data pipeline |
| GET `/api/health` | public | Health check |

Errors are `{"detail": ...}`: 400 bad reference, 401 not logged in, 403 wrong role, 404 not found or not yours, 409 conflict (stock, duplicate, status), 422 invalid input.
