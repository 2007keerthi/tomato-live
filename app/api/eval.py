
"""Create temporary actors for evaluation."""

import secrets
import uuid

from fastapi import APIRouter

from app.api.deps import DbSession
from app.config import settings
from app.errors import ApiError
from app.models.user import Restaurant, Rider, User, UserRole
from app.schemas.eval import EvalActorsRequest, EvalActorsResponse
from app.security import hash_password
from app.services.riders import update_rider_location

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post("/actors", status_code=201, response_model=EvalActorsResponse)
def create_eval_actors(body: EvalActorsRequest, db: DbSession):
    if not settings.eval_enabled:
        raise ApiError(404, "NOT_FOUND", "Evaluation endpoint is disabled")

    actors = []
    rider_ids = []
    password_hash = hash_password(secrets.token_urlsafe(32))

    try:
        for role, count in (
            ("customer", body.customers),
            ("restaurant", body.restaurants),
            ("rider", body.riders),
        ):
            for _ in range(count):
                actor_id = uuid.uuid4()
                suffix = uuid.uuid4().hex[:12]
                email = f"eval-{role}-{suffix}@tomato.local"

                user = User(
                    id=actor_id,
                    role=UserRole(role),
                    name=f"Evaluation {role.title()} {suffix}",
                    email=email,
                    password_hash=password_hash,
                )

                db.add(user)
                db.flush()

                if role == "restaurant":
                    db.add(Restaurant(
                        id=actor_id,
                        lat=body.near.lat,
                        lng=body.near.lng,
                        prep_minutes=15,
                    ))

                if role == "rider":
                    db.add(Rider(
                        id=actor_id,
                        capacity=body.rider_capacity,
                        slots_used=0,
                    ))
                    rider_ids.append(actor_id)

                actors.append({
                    "id": str(actor_id),
                    "role": role,
                    "email": email,
                })

        db.commit()

    except Exception:
        db.rollback()
        raise

    for rider_id in rider_ids:
        update_rider_location(
            db,
            rider_id,
            body.near.lat,
            body.near.lng,
        )

    return {"actors": actors}
