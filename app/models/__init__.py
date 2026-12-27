"""Import models so Alembic and the app see every table."""
from app.models.base import Base
from app.models.user import Restaurant, Rider, User, UserRole
from app.models.order import Order, OrderStatus
from app.models.rider_offer import RiderOffer, OfferStatus
from app.models.dispatch_job import DispatchJob, DispatchStatus
from app.models.payment import Payment
__all__ = [
    "Base",
    "Restaurant",
    "Rider",
    "User",
    "UserRole",
    "Order",
    "OrderStatus",
    "RiderOffer",
    "OfferStatus",
    "DispatchJob",
    "DispatchStatus",
    "Payment",
]
