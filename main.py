from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession
from datetime import datetime, date, timedelta
from typing import List, Dict, Any
import database
from config import settings

app = FastAPI()

def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/api/sessions")
async def get_upcoming_sessions(db: DBSession = Depends(get_db)):
    """Get all upcoming sessions (booked) and available windows"""
    today = date.today()
    max_date = today + timedelta(days=settings.max_booking_days_ahead)
    
    # Get booked sessions
    booked_sessions = db.query(database.Session).filter(
        database.Session.date >= today,
        database.Session.date <= max_date,
        database.Session.status == database.SessionStatus.BOOKED
    ).all()
    
    # Get available windows that don't have sessions
    available_windows = db.query(database.HostWindow).filter(
        database.HostWindow.date >= today,
        database.HostWindow.date <= max_date
    ).all()
    
    # Format for frontend
    sessions = []
    
    # Add booked sessions
    for session in booked_sessions:
        sessions.append({
            "id": f"session-{session.id}",
            "date": session.date.isoformat(),
            "start_hour": session.start_hour,
            "end_hour": session.end_hour,
            "host_name": session.host_name,
            "participants": session.participants,
            "hasParticipants": len(session.participants) > 0,
            "type": "booked"
        })
    
    # Add available windows (that don't overlap with booked sessions)
    for window in available_windows:
        # Check if this window has any booked sessions
        overlapping_session = next(
            (s for s in booked_sessions 
             if s.host_id == window.host_id and s.date == window.date), 
            None
        )
        
        if not overlapping_session:
            sessions.append({
                "id": f"window-{window.id}",
                "date": window.date.isoformat(),
                "start_hour": window.start_hour,
                "end_hour": window.end_hour,
                "host_name": window.host_name,
                "participants": [],
                "hasParticipants": False,
                "type": "available"
            })
    
    # Sort by date, then by start time
    sessions.sort(key=lambda x: (x["date"], x["start_hour"]))
    
    return {"sessions": sessions}

@app.post("/api/sessions/cleanup")
async def cleanup_old_sessions(db: DBSession = Depends(get_db)):
    """Mark past sessions as completed (called by scheduled job)"""
    yesterday = date.today() - timedelta(days=1)
    
    db.query(database.Session).filter(
        database.Session.date < yesterday,
        database.Session.status == database.SessionStatus.BOOKED
    ).update({"status": database.SessionStatus.COMPLETED})
    
    db.commit()
    return {"cleaned_up": True}