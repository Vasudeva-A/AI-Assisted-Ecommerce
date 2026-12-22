# Architecture Plan

This document records the planned folder structure, database schema, API endpoints, and frontend pages for the e-commerce web app. It will be updated as each phase is built.

## System Baseline (Checked in Phase 0)

- OS: Windows 11 Home Single Language 64-bit (10.0.26300)
- CPU: 13th Gen Intel Core i3-1315U (6 cores, 8 logical processors)
- GPU: Intel UHD Graphics (integrated, CPU-only inference for Ollama)
- RAM: 7.65 GB total (1.23 GB free during idle check)
- Disk: D: drive has 61.38 GB free (73.24 GB total)
- Local Ollama model choice: `qwen2.5:1.5b` (~986 MB download, Q4 quantization, native tool calling, conservative tool restraint, fits alongside Django, Vite, and browser in 7.65 GB RAM with `num_ctx=4096`). Configurable via `OLLAMA_MODEL` in `.env`.
- Database choice: SQLite now via `DATABASE_URL=sqlite:///db.sqlite3` (using only portable Django ORM fields and migrations so moving to PostgreSQL requires only changing `DATABASE_URL` and migrating data).

## Folder Structure

```text
ai_powered_ecomerce/
  backend/
    config/
      settings/
        base.py
        dev.py
        prod.py
      urls.py
      wsgi.py
      asgi.py
    apps/
      accounts/      # User, Address, Auth tokens, Google OAuth
      catalog/       # Category, Brand, Product, ProductVariant, ProductImage
      cart/          # Cart, CartItem, WishlistItem
      orders/        # Coupon, Order, OrderItem, OrderStatusHistory, Payment, ReturnRequest
      reviews/       # Review
      dashboard/     # Banner, SiteSetting, AuditLog, Admin analytics & CSV export
      agent/         # ChatSession, ChatMessage, PendingAction, Ollama tool runner
    manage.py
    requirements.txt
    pyproject.toml   # Ruff & pytest configuration
  frontend/
    src/
      api/           # Axios/fetch client, CSRF & refresh interceptors, endpoint modules
      components/    # Reusable UI primitives (Button, Input, Modal, Skeleton, Toast, etc.)
      features/      # Domain slices (auth, catalog, cart, checkout, orders, reviews, admin, agent)
      pages/         # Route-level page components (lazy-loaded)
      hooks/         # Shared hooks (useAuth, useTheme, useDebounce, useToast)
      layouts/       # StorefrontLayout, AuthLayout, AccountLayout, AdminLayout
      routes/        # Route definitions and role/auth guards
      utils/         # Formatting, validation helpers, constants
      index.css      # Tailwind setup and CSS design tokens (light/dark)
      main.jsx
    package.json
    vite.config.js
    eslint.config.js
    .prettierrc
  scripts/
    env.ps1          # Process-scoped env/PATH/cache setup (no global changes)
    setup-tools.ps1  # Downloads and extracts portable tools into tools/
    start.ps1        # Starts Ollama, Django API, and Vite dev server
    stop.ps1         # Gracefully stops all project services
    status.ps1       # Shows health and PIDs of project services
  docs/
    architecture.md
    oauth-setup.md   # Added in Phase 1
    optimization.md  # Added in Phase 7
    deployment.md    # Added in Phase 8 (includes SQLite -> PostgreSQL steps)
  tools/             # Gitignored local runtimes, ollama-models, caches
  logs/              # Gitignored runtime logs and PID files
  .env               # Gitignored local secrets
  .env.example
  .gitignore
  README.md
```

Each Django app keeps the same internal layout: `models.py`, `serializers.py`, `services.py`, `views.py`, `urls.py`, `admin.py` (minimal, since Phase 4 provides a custom React dashboard), and `tests/`. Views stay thin; business logic, stock locks, price math, and agent tool checks live in `services.py`.

## Database Schema (ER Diagram)

```mermaid
erDiagram
    USER ||--o{ ADDRESS : has
    USER ||--o{ EMAIL_TOKEN : requests
    USER ||--o| CART : owns
    USER ||--o{ WISHLIST_ITEM : saves
    USER ||--o{ ORDER : places
    USER ||--o{ REVIEW : writes
    USER ||--o{ RETURN_REQUEST : submits
    USER ||--o{ CHAT_SESSION : starts
    USER ||--o{ AUDIT_LOG : performs

    CATEGORY ||--o{ CATEGORY : parent_of
    CATEGORY ||--o{ PRODUCT : groups
    BRAND ||--o{ PRODUCT : manufactures
    PRODUCT ||--o{ PRODUCT_VARIANT : has
    PRODUCT ||--o{ PRODUCT_IMAGE : displays
    PRODUCT ||--o{ REVIEW : receives
    PRODUCT ||--o{ WISHLIST_ITEM : saved_in

    CART ||--o{ CART_ITEM : contains
    PRODUCT_VARIANT ||--o{ CART_ITEM : added_as

    COUPON ||--o{ ORDER : applied_to
    ADDRESS ||--o{ ORDER : shipped_to
    ORDER ||--o{ ORDER_ITEM : contains
    ORDER ||--o{ ORDER_STATUS_HISTORY : tracks
    ORDER ||--o{ PAYMENT : paid_by
    ORDER ||--o{ RETURN_REQUEST : has
    PRODUCT_VARIANT ||--o{ ORDER_ITEM : ordered_as
    ORDER_ITEM ||--o| REVIEW : verified_for
    ORDER_ITEM ||--o{ RETURN_REQUEST : returned_in

    CHAT_SESSION ||--o{ CHAT_MESSAGE : contains
    CHAT_SESSION ||--o{ PENDING_ACTION : queues

    USER {
        uuid id PK
        string email UK
        string password
        string full_name
        string phone
        string avatar
        string role "customer|staff|admin"
        bool is_email_verified
        bool is_active
        string google_sub UK "nullable"
        datetime created_at
    }
    ADDRESS {
        uuid id PK
        uuid user_id FK
        string label
        string recipient_name
        string phone
        string line1
        string line2
        string city
        string state
        string postal_code
        string country
        bool is_default
    }
    EMAIL_TOKEN {
        uuid id PK
        uuid user_id FK
        string token_hash UK
        string purpose "verify_email|reset_password"
        datetime expires_at
        datetime used_at "nullable"
    }
    CATEGORY {
        uuid id PK
        uuid parent_id FK "nullable"
        string name
        string slug UK
        string description
        string image
        bool is_active
        int sort_order
    }
    BRAND {
        uuid id PK
        string name UK
        string slug UK
        string logo
        bool is_active
    }
    PRODUCT {
        uuid id PK
        uuid category_id FK
        uuid brand_id FK "nullable"
        string name
        string slug UK
        text description
        decimal base_price
        bool is_active
        bool is_featured
        datetime created_at
    }
    PRODUCT_VARIANT {
        uuid id PK
        uuid product_id FK
        string sku UK
        string color
        string size
        decimal price
        decimal mrp
        int stock_qty
        int low_stock_threshold
        bool is_active
    }
    PRODUCT_IMAGE {
        uuid id PK
        uuid product_id FK
        uuid variant_id FK "nullable"
        string image
        string alt_text
        bool is_primary
        int sort_order
    }
    CART {
        uuid id PK
        uuid user_id FK "nullable"
        string session_key UK "nullable"
        datetime updated_at
    }
    CART_ITEM {
        uuid id PK
        uuid cart_id FK
        uuid variant_id FK
        int quantity
    }
    WISHLIST_ITEM {
        uuid id PK
        uuid user_id FK
        uuid product_id FK
        datetime created_at
    }
    COUPON {
        uuid id PK
        string code UK
        string discount_type "percent|fixed"
        decimal discount_value
        decimal min_order_amount
        decimal max_discount_amount "nullable"
        int usage_limit "nullable"
        int used_count
        datetime starts_at
        datetime expires_at
        bool is_active
    }
    ORDER {
        uuid id PK
        string order_number UK
        uuid user_id FK
        uuid coupon_id FK "nullable"
        json shipping_address_snapshot
        string status "pending|confirmed|packed|shipped|delivered|cancelled|returned"
        string payment_method "cod|razorpay"
        string payment_status "pending|paid|failed|refunded"
        decimal subtotal
        decimal discount_amount
        decimal shipping_fee
        decimal tax_amount
        decimal total_amount
        string tracking_number
        datetime created_at
    }
    ORDER_ITEM {
        uuid id PK
        uuid order_id FK
        uuid variant_id FK "nullable"
        string product_name_snapshot
        string variant_label_snapshot
        string sku_snapshot
        decimal unit_price
        int quantity
        decimal line_total
    }
    ORDER_STATUS_HISTORY {
        uuid id PK
        uuid order_id FK
        string status
        string note
        uuid changed_by_id FK "nullable"
        datetime created_at
    }
    PAYMENT {
        uuid id PK
        uuid order_id FK
        string provider "cod|razorpay"
        string provider_order_id
        string provider_payment_id
        decimal amount
        string currency
        string status "created|paid|failed|refunded"
        bool signature_verified
        datetime created_at
    }
    RETURN_REQUEST {
        uuid id PK
        uuid order_id FK
        uuid order_item_id FK "nullable"
        uuid user_id FK
        string reason
        string status "requested|approved|rejected|refunded"
        string admin_note
        datetime created_at
    }
    REVIEW {
        uuid id PK
        uuid product_id FK
        uuid user_id FK
        uuid order_item_id FK "nullable"
        int rating
        string title
        text comment
        bool is_verified_purchase
        bool is_approved
        datetime created_at
    }
    BANNER {
        uuid id PK
        string title
        string subtitle
        string image
        string link_url
        int sort_order
        bool is_active
    }
    SITE_SETTING {
        uuid id PK
        string key UK
        json value
        datetime updated_at
    }
    AUDIT_LOG {
        uuid id PK
        uuid actor_id FK "nullable"
        string action
        string target_type
        string target_id
        json changes
        string ip_address
        datetime created_at
    }
    CHAT_SESSION {
        uuid id PK
        uuid user_id FK
        string title
        datetime created_at
        datetime updated_at
    }
    CHAT_MESSAGE {
        uuid id PK
        uuid session_id FK
        string role "user|assistant|tool"
        text content
        string tool_name
        json tool_payload
        datetime created_at
    }
    PENDING_ACTION {
        uuid id PK
        uuid session_id FK
        uuid user_id FK
        string action_type "add_to_cart|cancel_order"
        json arguments
        string summary
        string status "pending|confirmed|cancelled|expired"
        datetime expires_at
    }
```

Note on database portability and indexes:
- Use only standard Django ORM fields (`UUIDField`, `CharField`, `TextField`, `DecimalField`, `IntegerField`, `BooleanField`, `DateTimeField`, `JSONField`, `ForeignKey`) and standard migrations — no PostgreSQL-only fields or raw SQL.
- Prevent overselling in Phase 3 inside `transaction.atomic()` using a conditional `F()` update (`ProductVariant.objects.filter(pk=id, stock_qty__gte=qty).update(stock_qty=F("stock_qty") - qty)`) and checking the updated row count, because `select_for_update()` is a no-op on SQLite.
- Planned indexes (tuned with `EXPLAIN QUERY PLAN` in Phase 7):
  - `Product`: `(is_active, category_id, base_price)`, `(is_active, brand_id)`, `(is_active, created_at)`, `(is_featured)`, `(name)`.
  - `ProductVariant`: `(product_id, is_active)`, `(stock_qty)` for low stock alerts.
  - `Order`: `(user_id, created_at)`, `(status, created_at)`, `(order_number)`.
  - `Review`: `(product_id, is_approved, created_at)`, unique constraint `(user_id, product_id)`.
  - `AuditLog`: `(created_at)`, `(target_type, target_id)`.
  - `ChatMessage`: `(session_id, created_at)`.

## API List (`/api/v1/...`)

### Health
- `GET /health/` — DB connectivity & basic status

### Auth & Account (Phase 1)
- `GET /auth/csrf/` — issue CSRF cookie
- `GET /auth/config/` — public flags (e.g. `google_oauth_enabled`)
- `POST /auth/register/` — register account and send verification email
- `POST /auth/verify-email/` — verify email token
- `POST /auth/resend-verification/` — resend verification email
- `POST /auth/login/` — issue httpOnly access & refresh JWT cookies (rate limited)
- `POST /auth/logout/` — blacklist refresh token and clear cookies
- `POST /auth/refresh/` — rotate refresh token cookie and issue new access cookie
- `POST /auth/password/forgot/` — request password reset email
- `POST /auth/password/reset/` — confirm password reset with token
- `POST /auth/password/change/` — change password for logged-in user
- `GET /auth/google/` — redirect to Google OAuth consent screen
- `GET /auth/google/callback/` — handle Google OAuth code and set JWT cookies
- `GET / PATCH /account/profile/` — read/update profile and upload avatar
- `POST /account/deactivate/` — deactivate own account and revoke tokens
- `GET / POST /account/addresses/` — list and create addresses
- `GET / PATCH / DELETE /account/addresses/<id>/` — manage own address
- `POST /account/addresses/<id>/set-default/` — set default shipping address

### Catalog (Phase 2)
- `GET /catalog/home/` — featured categories, featured products, active banners
- `GET /catalog/categories/` — category tree
- `GET /catalog/brands/` — active brands
- `GET /catalog/products/` — search, filter (category, brand, price, rating, in_stock), sort, paginate
- `GET /catalog/products/<slug>/` — product detail with variants, images, rating summary

### Shopping (Phase 3)
- `GET /cart/` — current cart (guest session or user) with server-computed totals
- `POST /cart/items/` — add variant to cart (stock checked)
- `PATCH /cart/items/<id>/` — update quantity
- `DELETE /cart/items/<id>/` — remove item
- `DELETE /cart/clear/` — clear cart
- `GET / POST /wishlist/` — list/add wishlist items
- `DELETE /wishlist/<product_id>/` — remove wishlist item
- `POST /checkout/preview/` — validate coupon & calculate server-side totals
- `POST /checkout/orders/` — create order inside atomic transaction with conditional `F()` stock update (COD or Razorpay order creation)
- `POST /payments/razorpay/verify/` — verify Razorpay HMAC signature server-side
- `GET /orders/` — current user's order history (paginated)
- `GET /orders/<order_number>/` — order detail and status history
- `POST /orders/<order_number>/cancel/` — cancel eligible order and restore stock
- `POST /orders/<order_number>/return/` — submit return request
- `GET /orders/<order_number>/invoice/` — download invoice PDF
- `GET /catalog/products/<slug>/reviews/` — approved reviews for a product
- `POST /catalog/products/<slug>/reviews/` — create review (verified buyers only)
- `PATCH / DELETE /reviews/<id>/` — edit/delete own review

### Admin Dashboard (Phase 4, admin/staff permission enforced in API)
- `GET /dashboard/overview/` — KPIs, sales chart series, low stock alerts
- `CRUD /dashboard/products/` (+ variants & images upload)
- `CRUD /dashboard/categories/`
- `CRUD /dashboard/brands/`
- `GET / PATCH /dashboard/orders/` (+ status update, tracking number, CSV export)
- `GET / PATCH /dashboard/returns/` (approve/reject/refund)
- `GET / PATCH /dashboard/users/` (active flag, role assignment)
- `CRUD /dashboard/coupons/`
- `GET / PATCH / DELETE /dashboard/reviews/` (moderation)
- `CRUD /dashboard/banners/`
- `GET / PUT /dashboard/settings/`
- `GET /dashboard/audit-logs/` (paginated, filterable, CSV export)

### AI Shopping Agent (Phase 5, authenticated user session)
- `GET /agent/status/` — whether Ollama is reachable and active model name
- `GET / POST /agent/sessions/` — list/create user's chat sessions
- `GET / DELETE /agent/sessions/<id>/` — load messages or delete own session
- `POST /agent/sessions/<id>/messages/` — stream reply (SSE) with fixed Django tool calling filtered by `request.user`
- `POST /agent/actions/<id>/confirm/` — execute a pending mutation (`add_to_cart`, `cancel_order`) owned by `request.user`
- `POST /agent/actions/<id>/cancel/` — cancel a pending mutation owned by `request.user`

## Frontend Page List

### Storefront & Public
- `/` — Home (hero banners, featured categories, featured/new products)
- `/products` — Product listing (search, filters, sorting, pagination)
- `/products/:slug` — Product detail (gallery, variant picker, stock, add to cart/wishlist, reviews)

### Auth
- `/login` — Login (conditional Google button)
- `/register` — Register
- `/verify-email` — Email verification confirmation
- `/forgot-password` — Request password reset
- `/reset-password` — Set new password

### Account & Shopping (authenticated)
- `/cart` — Cart (also accessible to guests; merges on login)
- `/checkout` — Address selection, coupon, COD/Razorpay payment
- `/account` — Profile edit, avatar upload, password change, deactivate account
- `/account/addresses` — Address book
- `/account/wishlist` — Wishlist
- `/account/orders` — Order history
- `/account/orders/:orderNumber` — Order detail, tracking timeline, cancel/return, invoice PDF download

### Admin Dashboard (staff/admin guarded in UI + enforced by API)
- `/admin` — Overview (sales charts, KPI cards, low stock alerts)
- `/admin/products` — Product, variant, and image management
- `/admin/categories` — Categories and brands
- `/admin/orders` — Orders, status updates, CSV export
- `/admin/returns` — Return requests
- `/admin/users` — Users and role management
- `/admin/coupons` — Coupon management
- `/admin/reviews` — Review moderation
- `/admin/banners` — Storefront banners
- `/admin/settings` — Site settings
- `/admin/audit-logs` — Audit log viewer and CSV export

### Global UI
- Floating AI Shopping Assistant chat widget (available on storefront/account pages)
- 404 Not Found page
