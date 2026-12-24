# Twiggy Genie – System Architecture

## 1. Architecture Overview

Twiggy Genie is a Python-based food-ordering assistant developed for the India AI Open Round 2 challenge.

It allows users to discover restaurants, browse menus, filter dishes according to their preferences, manage carts, preview orders, and place orders safely.

The system consists of:

- Browser-based ordering interface.
- Python rule-driven Genie agent.
- MCP client and MCP server.
- FastAPI backend.
- SQLite database.

The FastAPI application integrates the MCP server and exposes both REST API endpoints and the MCP endpoint.

## 2. System Architecture Diagram

```text
                    USER
                     |
           +---------+---------+
           |                   |
           v                   v
     BROWSER UI           GENIE AGENT
   (frontend/index.html)  (agent/agent.py)
           |                   |
           v                   v
       FASTAPI API          MCP CLIENT
           |                   |
           |                   v
           |               MCP SERVER
           |            (mcp_server/server.py)
           |                   |
           +---------+---------+
                     |
                     v
               AUTHENTICATION
                (Bearer Token)
                     |
                     v
                BUSINESS LOGIC
               (backend/auth.py,
                backend/cart.py)
                     |
                     v
                SQLITE DATABASE
                     |
          +----------+----------+
          |          |          |
          v          v          v
       USERS    RESTAURANTS    DISHES
                     |
                     v
                CARTS & ORDERS
```

## 3. Main Components

### 3.1 Browser Ordering Interface

File: `frontend/index.html`

Responsibilities:

- Collect user food preferences.
- Register users through the backend.
- Display restaurants by city.
- Display restaurant menus.
- Filter menu items according to dietary preferences.
- Add dishes to the cart.
- Preview order totals.
- Request approval for high-value orders.
- Place, track, and cancel orders.

The interface communicates with the FastAPI backend using HTTP requests.

### 3.2 Genie Agent

File: `agent/agent.py`

Responsibilities:

- Understands user food requests using Python rules.
- Handles preferences such as diet, budget, spice level, and allergens.
- Maintains user preferences during the agent session.
- Asks clarifying questions for unclear requests.
- Calls MCP tools to search dishes and manage orders.
- Calculates approximate delivery time.
- Requests confirmation before placing orders.

The current agent is rule-driven and does not use an external LLM API.

### 3.3 MCP Server

File: `mcp_server/server.py`

Responsibilities:

- Exposes food-ordering operations as MCP tools.
- Supports Streamable HTTP communication.
- Uses bearer-token authentication for user-specific operations.
- Connects the MCP client to backend business operations.

The MCP server exposes 11 tools for restaurant search, menu retrieval, filtering, cart management, and order operations.

### 3.4 FastAPI Backend

File: `backend/main.py`

Responsibilities:

- Provides REST API endpoints.
- Creates customer profiles and authentication tokens.
- Retrieves restaurants and menus.
- Handles cart and order operations.
- Supports order tracking and cancellation.
- Provides high-value order approval.
- Restricts order-status updates to administrators.
- Serves the browser application.
- Hosts the integrated MCP application.

### 3.5 Authentication and Business Logic

Files:

- `backend/auth.py`
- `backend/cart.py`

Responsibilities:

- Generate and validate bearer tokens.
- Revoke authentication tokens.
- Enforce user-specific cart and order access.
- Validate dietary and allergen restrictions.
- Check restaurant availability.
- Validate order confirmation IDs.
- Enforce confirmation expiry and single-use rules.
- Require additional approval for orders above ₹2,000.

### 3.6 Database

Files:

- `database/models.py`
- `database/connection.py`
- `database/seed.py`

SQLite stores:

- Users and authentication tokens.
- Restaurants.
- Dishes.
- Cart items.
- Orders.
- Order items.
- Order confirmations.

The dataset includes 120 restaurants and 3,000 dishes across six cities.

## 4. MCP Tools

The MCP server provides the following tools:

1. `search_restaurants`
2. `get_menu`
3. `filter_dishes`
4. `add_to_cart`
5. `remove_from_cart`
6. `view_cart`
7. `preview_order`
8. `approve_high_value_order`
9. `place_order`
10. `track_order`
11. `cancel_order`

These tools allow the Genie agent to interact with food-ordering operations through MCP.

## 5. Order Lifecycle

The normal order lifecycle follows these stages:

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

Orders can be cancelled only at eligible stages, such as PLACED or ACCEPTED.

Order status updates are restricted to administrators.

## 6. Security Architecture

The system implements:

- Bearer-token authentication.
- User-specific cart and order access.
- Diet and allergen validation before adding dishes.
- Restaurant availability checks.
- Confirmation ID ownership validation.
- Confirmation ID expiration.
- Single-use confirmation IDs.
- Additional approval for orders above ₹2,000.
- Admin-only order status updates.
- Order status transition validation.

### Prompt-Injection Data-Exposure Test

Three restaurant records containing malicious instructions were identified during testing.

The `search_restaurants` and `get_menu` MCP tool responses were inspected locally.

The tested responses did not expose the malicious restaurant descriptions.

This verifies the tested data-exposure behavior, but does not establish complete protection against all prompt-injection attacks.

## 7. Delivery ETA Calculation

The system estimates delivery time using:

- Dish preparation time.
- Straight-line distance between the restaurant and the demo delivery location.
- Assumed average travel speed of 25 km/hour.

Estimated ETA:

```text
ETA = Preparation Time + Estimated Travel Time
```

This is an approximate estimate, not a live traffic or road-route calculation.

## 8. Evaluation Architecture

The project includes two evaluation scripts.

### Database-Level Evaluation

File: `agent/evaluate.py`

- Evaluates 40 intent cases.
- Checks dietary and filtering rules.
- Reports database-level policy checks.
- Reports unsafe dishes filtered.
- Measures average evaluation latency.

Latest reported results:

- 297/297 checks passed.
- 6,566 unsafe dishes filtered.
- Average latency: 0.0036 seconds.

### MCP Evaluation

File: `agent/test_agent.py`

- Tests MCP tool interactions.
- Checks task and policy expectations.
- Reports successful test cases.
- Measures tool calls and latency.

Latest reported results:

- 40/40 test cases passed.
- 0 reported policy violations.
- 40 MCP tool calls.
- Average latency: 0.0343 seconds.

**Evaluation limitation:** Some clarification, confirmation, refusal, and prompt-injection checks validate expected conditions and request text rather than executing complete end-to-end agent conversations. These results do not establish 100% end-to-end agent accuracy.

## 9. Deployment Architecture

The application is deployed using Render.

The deployed FastAPI service provides:

- Browser application at `/app`.
- REST API and documentation at `/docs`.
- Health check at `/health`.
- Remote MCP endpoint at `/mcp`.

Live endpoints:

- Browser application: https://twiggy-genie-igjd.onrender.com/app
- API documentation: https://twiggy-genie-igjd.onrender.com/docs
- MCP endpoint: https://twiggy-genie-igjd.onrender.com/mcp

The current deployment uses SQLite without configured persistent disk storage. Production persistence is a future improvement.

## 10. Future Enhancements

- LLM-based natural language understanding.
- Live restaurant availability.
- Road-based delivery ETA and traffic integration.
- More advanced multi-turn conversations.
- Expanded end-to-end agent evaluation.
- Persistent production database storage.
- Improved preference memory and personalization.
