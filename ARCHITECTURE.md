# Twiggy Genie – System Architecture

## 1. Architecture Overview

Twiggy Genie is a Python-based food ordering agent. It connects users to restaurant and food-ordering services through an MCP server and a FastAPI backend.

The system uses SQLite to store restaurant information, dishes, user profiles, carts, and orders.

## 2. System Architecture Diagram

```text
                 USER
                   |
                   v
             GENIE AGENT
              (agent.py)
                   |
                   v
              MCP CLIENT
                   |
                   v
              MCP SERVER
              (server.py)
                   |
                   v
           AUTHENTICATION
                   |
                   v
             MCP TOOLS
     (Search, Menu, Cart, Orders)
                   |
                   v
            FASTAPI BACKEND
              (main.py)
                   |
                   v
            BUSINESS LOGIC
          (auth.py, cart.py)
                   |
                   v
              SQLITE DB
       (Users, Restaurants, Dishes,
          Carts, Orders)
```

## 3. Main Components

### 3.1 Genie Agent

File: `agent/agent.py`

Responsibilities:
- Understands user food requests using Python rules.
- Extracts food preferences such as diet, budget, spice level, and allergens.
- Asks clarifying questions for unclear requests.
- Calls MCP tools to search dishes and manage orders.
- Calculates approximate delivery time.
- Requests confirmation before placing orders.

### 3.2 MCP Server

File: `mcp_server/server.py`

Responsibilities:
- Exposes food-ordering functions as MCP tools.
- Authenticates users using bearer tokens.
- Connects the Genie agent to backend operations.

### 3.3 FastAPI Backend

File: `backend/main.py`

Responsibilities:
- Provides REST API endpoints.
- Handles user authentication.
- Manages restaurant and menu operations.
- Handles cart and order operations.
- Restricts order-status updates to administrators.

### 3.4 Database

Files: `database/models.py`, `database/connection.py`

SQLite stores:
- Restaurants
- Dishes
- Users
- Cart items
- Orders
- Order items
- Order confirmations

## 4. Order Lifecycle

The order workflow follows these stages:

```text
PLACED
   |
   v
ACCEPTED
   |
   v
PREPARING
   |
   v
OUT_FOR_DELIVERY
   |
   v
DELIVERED
```

Orders can be cancelled only at eligible stages.

## 5. Security Architecture

The system implements:

- Bearer-token authentication.
- User-specific cart and order access.
- Diet and allergen validation.
- Restaurant availability checks.
- Confirmation ID ownership validation.
- Confirmation ID expiration.
- Single-use confirmation IDs.
- Additional approval for orders above ₹2,000.
- Admin-only order status updates.

## 6. Delivery ETA Calculation

The system estimates delivery time using:

- Dish preparation time.
- Straight-line distance between the restaurant and demo delivery location.
- Assumed average travel speed of 25 km/hour.

Estimated ETA = Preparation Time + Estimated Travel Time.

This is an approximate estimate, not a live traffic or road-route calculation.

## 7. Evaluation Architecture

The project includes:

- `agent/evaluate.py` for database-level policy and intent checks.
- `agent/test_agent.py` for MCP-based dish filtering and evaluation checks.

The current evaluation reports 25 test cases and zero reported policy violations. Some checks validate expected conditions rather than executing complete end-to-end agent conversations.

## 8. Future Enhancements

- LLM-based natural language understanding.
- Live restaurant availability.
- Road-based delivery ETA.
- More complete end-to-end conversation testing.
- Advanced preference memory.