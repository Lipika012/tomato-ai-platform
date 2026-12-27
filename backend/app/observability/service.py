from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.app.database.models import UsageRecord

class ObservabilityService:
    def __init__(self, db: Session):
        self.db = db

    def get_platform_stats(self) -> dict:
        # Aggregate metrics
        query = self.db.query(
            func.count(UsageRecord.id).label("total_requests"),
            func.sum(UsageRecord.prompt_tokens).label("total_prompt_tokens"),
            func.sum(UsageRecord.completion_tokens).label("total_completion_tokens"),
            func.sum(UsageRecord.cost_inr).label("total_cost_inr"),
            func.avg(UsageRecord.latency_ms).label("avg_latency_ms")
        ).filter(UsageRecord.status == "success")

        result = query.one()

        return {
            "total_requests": result.total_requests or 0,
            "total_tokens": (result.total_prompt_tokens or 0) + (result.total_completion_tokens or 0),
            "total_spending_inr": float(result.total_cost_inr or 0),
            "avg_latency_ms": float(result.avg_latency_ms or 0)
        }
