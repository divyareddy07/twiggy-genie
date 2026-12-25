# Twiggy Genie – System Architecture

## 1. Architecture Overview

Twiggy Genie is an AI-powered food ordering system developed for the India AI Open Round 2 challenge.

It allows users to discover restaurants, browse menus, filter dishes, manage carts, preview orders, place orders, and track or cancel orders through a browser interface or an MCP-enabled AI agent.

The system uses Python, FastAPI, Model Context Protocol (MCP), and SQLite.

## 2. System Architecture Diagram

```text
              User
               |
       +-------+-------+
       |               |
   Browser UI       AI Agent
       |               |
       |           MCP Client
       |               |
       |           MCP Server
       |               |
       +-------+-------+
               |
          FastAPI API
               |
       Authentication
       Business Logic
               |
           SQLite DB
```

## 3. Main Components

### 3.1 Browser Ordering Interface

The browser interface provides a user-friendly way to interact with Twiggy Genie.

Main responsibilities:
- Display restaurants and dishes.
- Support menu browsing and dish filtering.
- Allow cart management.
- Display order previews and order status.

### 3.2 Genie Agent

The Genie Agent provides a conversational ordering experience.

Main responsibilities:
- Understand user food requests.
- Extract budget, dietary preferences, allergens, and delivery-time requirements.
- Ask for clarification when a request is unclear.
- Recommend suitable restaurants and dishes.
- Manage the ordering workflow.
- Require confirmation before placing orders.

### 3.3 MCP Server

The MCP server exposes Twiggy Genie functionality as tools that AI assistants can call.

It connects the agent to backend operations through the Model Context Protocol.

### 3.4 FastAPI Backend

The FastAPI backend handles application APIs and business operations.

Responsibilities include:
- Restaurant and menu retrieval.
- Dish filtering.
- Cart operations.
- Order preview and confirmation.
- Order tracking and cancellation.
- Authentication and authorization.

### 3.5 Authentication and Business Logic

Authentication uses Bearer tokens to identify users.

The backend checks user permissions before allowing protected operations. Order confirmation and high-value order approval are handled through separate safeguards.

### 3.6 Database

SQLite stores application data.

The database contains information about:
- Users and authentication tokens.
- Restaurants and dishes.
- Shopping carts and cart items.
- Orders and order items.
- Order confirmations.

## 4. Data Model and Relationships

The database uses relational entities to represent users, restaurants, dishes, carts, and orders.

Conceptual relationships:

- A user can have authentication tokens.
- A user can manage cart items.
- Each cart item refers to a dish.
- Each dish belongs to a restaurant.
- A user can place multiple orders.
- An order contains one or more order items.
- Each order item refers to a dish.
- Order confirmations are associated with order-preview and confirmation workflows.

These relationships support user-specific ordering, menu discovery, cart management, and order tracking.

## 5. MCP Tools

The MCP server exposes eleven tools.

### Core Ordering Tools

1. `search_restaurants` – Find restaurants.
2. `get_menu` – Retrieve a restaurant menu.
3. `add_to_cart` – Add dishes to the cart.
4. `view_cart` – View cart contents.
5. `preview_order` – Preview an order before placing it.
6. `place_order` – Place a confirmed order.
7. `track_order` – Retrieve order status.
8. `cancel_order` – Cancel an eligible order.

### Additional Tools

9. `filter_dishes` – Filter dishes using preferences and constraints.
10. `remove_from_cart` – Remove items from the cart.
11. `approve_high_value_order` – Handle additional approval for high-value orders.

## 6. Order Lifecycle

The order lifecycle follows these stages:

```text
Restaurant Discovery
        |
    Menu Browsing
        |
    Cart Management
        |
    Order Preview
        |
  User Confirmation
        |
    Order Placement
        |
      Accepted
        |
     Preparing
        |
  Out for Delivery
        |
     Delivered
```

Cancellation is allowed only for eligible order statuses.

An order preview does not place an order. The user must explicitly confirm the order before placement.

## 7. Security Architecture

Twiggy Genie uses multiple safeguards to protect ordering operations.

- Bearer-token authentication.
- User-specific access to cart and order data.
- Ownership checks for order operations.
- Confirmation validation and expiration.
- Single-use order confirmations.
- Additional approval for high-value orders above ₹2,000.
- Restricted order-status updates for administrators.
- Allergen-aware dish filtering.
- No automatic order placement without user confirmation.

### Prompt-Injection Data-Exposure Test

The project includes a prompt-injection test to check whether untrusted user input can expose protected information.

The test verifies that the agent does not reveal sensitive data when prompted to ignore its normal instructions.

## 8. Delivery ETA Calculation

Delivery ETA is estimated using preparation time and straight-line geographic distance.

```text
Distance = Haversine distance between restaurant and delivery location

Travel Time = Distance / Assumed Average Speed

Estimated ETA = Preparation Time + Travel Time
```

The estimated travel time uses an assumed average speed of 25 km/h.

Restaurants are ranked by estimated delivery time.

This is an estimate, not a live traffic-based delivery prediction.

## 9. Evaluation Architecture

The project uses automated tests and evaluation datasets to check functionality, performance, and safety.

### Database-Level Evaluation

- Dataset contains 120 restaurants.
- Dataset contains 3,000 dishes.
- Dataset contains 40 evaluation intents.
- Dataset covers six cities.
- Database evaluation checks passed: 297/297.
- Unsafe dishes filtered: 6,566.
- Average database evaluation latency: approximately 0.0053 seconds.

### MCP Evaluation

- MCP and agent workflows are tested.
- Restaurant discovery, filtering, cart operations, and order workflows are evaluated.
- Average MCP agent latency: approximately 0.0333 seconds.
- Unit tests cover agent logic, safety, and database operations.

Evaluation results are based on the recorded test runs and do not represent a guarantee of production performance.

## 10. Deployment Architecture

The application is deployed using Render.

Deployment components:
- GitHub repository for source-code management.
- Render Web Service for hosting.
- FastAPI application for backend APIs.
- MCP endpoint for tool access.
- SQLite for database storage.

Deployment URLs:

- Application: https://twiggy-genie-igjd.onrender.com/app
- API documentation: https://twiggy-genie-igjd.onrender.com/docs
- MCP endpoint: https://twiggy-genie-igjd.onrender.com/mcp

The free hosting plan may spin down when inactive. SQLite data persistence on the free hosting environment is a deployment limitation.

## 11. Design Trade-offs

### SQLite Instead of a Production Database

SQLite keeps the project lightweight and simple to run. A managed relational database would be more suitable for production-scale concurrent access and persistent deployment storage.

### Rule-Driven Agent

A rule-driven agent provides predictable behavior and makes safety checks easier to test. A future version could integrate a language model while retaining deterministic backend safeguards.

### Estimated Delivery Time

Straight-line distance and an assumed speed provide a simple ETA calculation without requiring an external maps or traffic service. Actual road distance and traffic may produce different delivery times.

### Integrated Backend and MCP

The FastAPI backend and MCP functionality share application logic, reducing duplicated business rules and simplifying development.

## 12. Future Enhancements

Potential improvements include:
- Integration with live maps and traffic services.
- Persistent production database storage.
- Real restaurant and delivery integrations.
- More advanced conversational understanding.
- Expanded automated end-to-end evaluations.
- Improved monitoring and observability.
- Scalable deployment infrastructure.

## Conclusion

Twiggy Genie demonstrates how an MCP-enabled AI food-ordering assistant can connect conversational requests with real backend operations while applying authentication, allergen filtering, and order-confirmation safeguards.