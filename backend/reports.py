from fastapi import APIRouter, Depends, Request

from .auth import admin
from .inventory import iso, present

router = APIRouter(prefix="/api/admin", tags=["Reports"], dependencies=[Depends(admin)])


@router.get("/events")
def overview(request: Request, q: str = ""):
    """Read balances in a single snapshot. Never expose attendee identities."""
    sql = """
       SELECT e.*, COALESCE(SUM(b.tickets),0) AS confirmed_tickets,
              COALESCE(SUM(b.total_paise),0) AS booked_paise
         FROM events e LEFT JOIN bookings b
           ON e.id=b.event_id AND b.status='confirmed'
        WHERE e.archived=0 AND e.starts_at>?
          AND instr(fold(e.name||' '||e.venue||' '||e.category||' '||e.code),fold(?))
        GROUP BY e.id
        ORDER BY e.starts_at,e.id
    """
    with request.app.state.db.connection() as db:
        return [
            present(row) for row in db.execute(sql, (iso(request.app.state.clock()), q.strip()))
        ]
