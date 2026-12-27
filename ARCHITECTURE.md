# Tomato Live Architecture
## System Overview
Tomato Live is a real-time food ordering and delivery backend.
- FastAPI handles HTTP APIs and authentication.
- PostgreSQL stores users, orders, riders, offers, and dispatch jobs.
- Redis stores rider geolocation and supports tracking events.
- A background worker processes dispatch jobs asynchronously.
- Server-Sent Events (SSE) provides order tracking updates.
## Dispatch Flow
1. Customer creates an order.
2. Restaurant updates the order status to ready.
3. A dispatch job is queued.
4. Worker searches for nearby available riders.
5. Worker creates a time-limited rider offer.
6. Rider accepts the offer.
7. The system verifies capacity and prevents duplicate assignment.
8. Customer receives tracking updates and ETA information.
## Architecture Diagram
Customer / Restaurant / Rider
        |
        v
   FastAPI Application
        |
   +----+---------+
   |              |
PostgreSQL      Redis
   |              |
Dispatch Jobs   Rider GEO
   |              |
   +------ Worker+
          |
     Rider Offers
          |
    Rider Acceptance
          |
    Order Tracking (SSE)
## Data Model
- User: authentication and role information.
- Restaurant: restaurant account details.
- Rider: location, capacity, and current slots.
- Order: customer order and delivery status.
- RiderOffer: rider assignment offers and expiry.
- DispatchJob: asynchronous dispatch processing.
## Design Decisions
- Dispatch runs outside the HTTP request lifecycle.
- Database transactions and row locks protect assignment.
- Idempotency keys protect order creation.
- Rider capacity is checked again during acceptance.
- Redis GEO supports nearby-rider searches.
- Expired offers and failed jobs can be retried.
## Trade-offs
- Redis is used for fast location searches.
- PostgreSQL remains the persistent source of truth.
- The free deployment runs the worker alongside the API.
- A dedicated worker process would be more reliable at production scale.
