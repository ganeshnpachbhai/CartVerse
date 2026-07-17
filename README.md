# CartVerse
### A production-ready, secure RESTful e-commerce API backend built with Django & Django REST Framework.

## Project Overview
CartVerse is a robust, RESTful e-commerce backend API engineered to power modern digital storefronts. Built using Django and Django REST Framework (DRF), it provides secure token-based JWT authentication, a flexible product catalog with advanced search and category filtering, interactive shopping carts, and transactional order checkout workflows. Designed with reliability in mind, CartVerse implements strict stock checks, atomic order state transitions, and automatic stock deduction to ensure catalog integrity.

---

## Key Features

*   **Authentication & Security**: Secure user registration, JWT login, token refreshes, and stateless logout using token blacklisting. Read-only endpoints are public, while cart actions and ordering are strictly authenticated.
*   **Product Catalog**: Hierarchical classification using categories. Publicly searchable by product name and filterable by category slug with real-time stock availability.
*   **Cart Management**: User-linked shopping carts where duplicate item additions automatically increment quantities. Implements real-time stock checks to prevent adding or updating items beyond available stock.
*   **Order Processing**: Transacts carts into pending orders. Provides atomic stock validation at checkout, stock deduction when orders are changed to `confirmed`, and stock restoration if a confirmed order is transitioned to `cancelled`.
*   **Seeding Mechanism**: Contains a custom Django management command that leverages `Faker` (configured for the `en_IN` locale) to generate realistic Indian context mock data for users, products, carts, and order history.

---

## Technology Stack

*   **Backend**: Django 6.0.7 & Django REST Framework (DRF)
*   **Authentication**: `djangorestframework-simplejwt` (JSON Web Tokens)
*   **Database**: SQLite (relational development database)
*   **Data Seeding**: `faker` (mock dataset generator)
*   **Testing**: Django REST Framework APITestCase (automated unit testing) & Postman (manual integration testing)

---

## Project Architecture

*   **API & Routing Layer**: Uses DRF ViewSets and generic views for standardized REST representation. Routes are managed via default routers for modular and clean URLs under the `/api/` prefix.
*   **Authentication Layer**: Secures write endpoints by verifying bearer tokens. Outlines custom user validation to enforce email uniqueness and password match confirmation.
*   **Business Logic Layer**: Enforces constraints around stock levels. Prevents overselling during additions, updates, and checkouts. Features transactional operations so stock adjustments succeed or rollback cleanly.
*   **Database Layer**: Manages relations between Categories, Products, Carts, CartItems, Orders, and OrderItems, with custom SQL constraints and indexes to optimize lookup speeds.

---

## Project Structure

```text
CartVerse/
│
├── cartverse_proj/             # Project Configuration
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py             # App registration, REST & Simple JWT configurations
│   ├── urls.py                 # Core routing, includes api/ path
│   └── wsgi.py
│
├── core/                       # Core Application
│   ├── management/
│   │   └── commands/
│   │       └── seed_data.py    # Faker database seeder
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py               # DB Schema & Stock Deduction triggers
│   ├── serializers.py          # Custom serializers (Auth, Cart, Orders)
│   ├── tests.py                # Automated APITestCases
│   ├── urls.py                 # Endpoint route definitions
│   └── views.py                # ViewSets & APIViews containing transaction logic
│
├── manage.py
├── db.sqlite3                  # Auto-generated SQLite Database
└── README.md                   # Project Documentation
```

---

## Installation & Setup

Follow these steps to set up and run the CartVerse backend locally:

### 1. Clone & Enter the Project Directory
```bash
git clone <repository-url>
cd CartVerse
```

### 2. Set Up a Python Virtual Environment
**Windows (PowerShell/CMD):**
```powershell
python -m venv venv
.\venv\Scripts\activate
```
**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install django djangorestframework djangorestframework-simplejwt faker
```

### 4. Run Migrations
```bash
python manage.py makemigrations core
python manage.py migrate
```

### 5. Seed Realistic Demo Data
Populate the database with 15 users, 6 categories, 50 products, active shopping carts, and 20 historical orders:
```bash
python manage.py seed_data
```

### 6. Run the Development Server
```bash
python manage.py runserver
```
The server will start at `http://127.0.0.1:8000/`.

---

## API Endpoints

All API endpoints are prefixed with `/api/`.

### Authentication Endpoints
| Method | Endpoint | Description | Sample Payload | Expected Response |
| :--- | :--- | :--- | :--- | :--- |
| **POST** | `/api/auth/register/` | Register new user + auto-create cart | `{"username": "intern", "email": "intern@mail.com", "password": "pass", "password_confirm": "pass"}` | `21 Created` - User details |
| **POST** | `/api/auth/login/` | Obtain Access & Refresh JWT tokens | `{"username": "intern", "password": "pass"}` | `200 OK` - `{"access": "...", "refresh": "..."}` |
| **POST** | `/api/auth/refresh/` | Refresh expired access token | `{"refresh": "REFRESH_TOKEN"}` | `200 OK` - `{"access": "..."}` |
| **GET** | `/api/auth/me/` | Fetch details of logged-in user | *None (Requires Bearer Token)* | `200 OK` - User profile info |
| **POST** | `/api/auth/logout/` | Blacklist refresh token (stateless logout) | `{"refresh": "REFRESH_TOKEN"}` | `200 OK` - `{"detail": "Successfully logged out."}` |

### Product Catalog Endpoints (Public Reads, Admin-only Writes)
| Method | Endpoint | Description | Query Parameters | Expected Response |
| :--- | :--- | :--- | :--- | :--- |
| **GET** | `/api/categories/` | List all product categories | *None* | `200 OK` - Category list |
| **POST** | `/api/categories/` | Create a new category *(Admin Only)* | *None* | `201 Created` |
| **GET** | `/api/products/` | List and filter all products | `category=<slug>`, `search=<name>` | `200 OK` - Product list |
| **GET** | `/api/products/<id>/` | Fetch details of a single product | *None* | `200 OK` |
| **POST** | `/api/products/` | Create a new product *(Admin Only)* | *None* | `201 Created` |

### Shopping Cart Endpoints (Authenticated Only)
| Method | Endpoint | Description | Sample Payload | Expected Response |
| :--- | :--- | :--- | :--- | :--- |
| **GET** | `/api/cart/` | View current user's cart and totals | *None* | `200 OK` - Cart contents |
| **POST** | `/api/cart/add_item/` | Add/increment items in cart | `{"product": 1, "quantity": 2}` | `201 Created` - Cart item details |
| **PATCH** | `/api/cart/items/<id>/` | Edit quantity of item in cart | `{"quantity": 5}` | `200 OK` - Updated item |
| **DELETE** | `/api/cart/items/<id>/` | Remove item from user's cart | *None* | `204 No Content` |
| **POST** | `/api/cart/clear/` | Empty user's shopping cart | *None* | `204 No Content` |

### Order Endpoints (Authenticated Only)
| Method | Endpoint | Description | Sample Payload | Expected Response |
| :--- | :--- | :--- | :--- | :--- |
| **GET** | `/api/orders/` | List user's orders (Admin lists all) | *None* | `200 OK` - List of orders |
| **POST** | `/api/orders/` | Checkout current cart to pending order | *None* | `201 Created` - Created Order details |
| **GET** | `/api/orders/<id>/` | Retrieve details of a specific order | *None* | `200 OK` |
| **PATCH** | `/api/orders/<id>/` | Update status of order *(Admin Only)* | `{"status": "confirmed"}` | `200 OK` *(Triggers stock deduction)* |
| **POST** | `/api/orders/<id>/cancel/` | Cancel a pending or confirmed order | *None* | `200 OK` *(Restores stock if confirmed)* |

---

## Future Enhancements

*   **Payment Gateway Integration**: Hook up Stripe or Razorpay to transition orders from pending to confirmed upon successful webhook events.
*   **Order Tracking & Notifications**: Provide status update emails (using SMTP backends) to notify users when orders are shipped/delivered.
*   **Product Reviews & Ratings**: Allow customers to submit ratings and feedback text on purchased products.
*   **PostgreSQL Migration**: Ready to transition the database from SQLite to PostgreSQL for multi-user production loads.
*   **Docker Containerization**: Build Dockerfiles and Docker Compose files to package the application with Gunicorn, Nginx, and Redis for background task workers.

---

## Learning Outcomes

*   **RESTful API Design**: Understood best practices in structuring URL resources and using standard HTTP verbs.
*   **JWT Token Architecture**: Implemented secure token lifetimes, authorization checks, and stateless blacklisted logouts.
*   **Business Logic & Relational Design**: Constructed database triggers within model overrides to enforce stock levels atomically under race conditions.
*   **Seeding Mock Datasets**: Built custom admin commands harnessing the Faker library with locale variations.
*   **Automated Testing**: Designed test assertions using Django Rest Framework's `APITestCase` testing library.

---

## Developed By

*   **Name**: Ganesh Nandkishor Pachbhai
*    **ID:**  CITS2523 
*   **Role**: Python Devloper | Backend Developer (Django REST Framework)
*   **Project**: CartVerse E-Commerce Backend
*   **Year**: 2026
*   **Internship**: CodTech IT Solutions E-Commerce Internship

