from sqlalchemy.orm import Session
from backend.app.database.models import MockOrder, RefundDecisionRecord

class RefundAgent:
    def __init__(self, db: Session):
        self.db = db

    def check_eligibility(self, order_id: str) -> dict:
        order = self.db.query(MockOrder).filter(MockOrder.order_id == order_id).first()
        if not order:
            return {"error": "Order not found"}

        # Mock logic: Eligible if status is 'delivered' and within 30 days
        # (This would integrate with the Gateway)
        return {
            "order_id": order.order_id,
            "eligible": order.refund_eligibility,
            "can_request_refund": order.order_status == "delivered"
        }
