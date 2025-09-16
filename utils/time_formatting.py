from datetime import datetime, date, timedelta
import re
from typing import Tuple

def format_hour_12(hour: int) -> str:
    """Convert 24hr to 12hr format: 14 -> '2pm', 0 -> '12am'"""
    if hour == 0:
        return "12am"
    elif hour < 12:
        return f"{hour}am"
    elif hour == 12:
        return "12pm"
    else:
        return f"{hour-12}pm"

def format_time_range(start_hour: int, end_hour: int) -> str:
    """Format time range: (14, 16) -> '2–4pm'"""
    start = format_hour_12(start_hour)
    end = format_hour_12(end_hour)
    return f"{start}–{end}"

def format_session_display(session_date: date, start_hour: int, end_hour: int) -> str:
    """Standard session display format: 'Tuesday 6/27 | 2–4pm'"""
    date_str = session_date.strftime("%A %-m/%-d")  # Tuesday 6/27 (no leading zeros)
    time_str = format_time_range(start_hour, end_hour)
    return f"{date_str} | {time_str}"

def format_date_short(session_date: date) -> str:
    """Short date format for buttons: '6/27'"""
    return session_date.strftime("%-m/%-d")

def format_date_long(session_date: date) -> str:
    """Long date format: 'Tuesday, June 27'"""
    return session_date.strftime("%A, %B %-d")

def parse_day_to_date(day_str: str) -> date:
    """Parse 'tuesday' or 'tue' or '6/27' to actual date"""
    day_str = day_str.lower().strip()
    today = date.today()
    
    # Handle date format like "6/27" or "06/27"
    if '/' in day_str:
        try:
            month, day = map(int, day_str.split('/'))
            target_date = date(today.year, month, day)
            # If date is in the past, assume next year
            if target_date < today:
                target_date = date(today.year + 1, month, day)
            return target_date
        except ValueError:
            raise ValueError("Invalid date format. Use MM/DD or day name.")
    
    # Handle day names
    day_names = {
        'monday': 0, 'mon': 0,
        'tuesday': 1, 'tue': 1, 'tues': 1,
        'wednesday': 2, 'wed': 2,
        'thursday': 3, 'thu': 3, 'thurs': 3,
        'friday': 4, 'fri': 4,
        'saturday': 5, 'sat': 5,
        'sunday': 6, 'sun': 6
    }
    
    if day_str in day_names:
        target_weekday = day_names[day_str]
        days_ahead = target_weekday - today.weekday()
        if days_ahead <= 0:  # Target day is today or in the past
            days_ahead += 7  # Next week
        return today + timedelta(days=days_ahead)
    
    raise ValueError("Invalid day. Use day name (tuesday) or date (6/27).")

def parse_time_range(time_str: str) -> Tuple[int, int]:
    """Parse '2pm-6pm' or '14:00-18:00' to (14, 18)"""
    time_str = time_str.lower().strip()
    
    # Handle formats like "2pm-6pm" or "2-6pm"
    if 'pm' in time_str or 'am' in time_str:
        # Extract times - more flexible regex
        match = re.match(r'(\d+)(?:am|pm)?[-–](\d+)(am|pm)', time_str)
        if not match:
            raise ValueError("Invalid time format. Use '2pm-6pm' or '14:00-18:00'")
        
        start_num = int(match.group(1))
        end_num = int(match.group(2))
        period = match.group(3)
        
        # Convert to 24hr
        if period == 'pm' and end_num != 12:
            end_hour = end_num + 12
        elif period == 'am' and end_num == 12:
            end_hour = 0
        else:
            end_hour = end_num
            
        # Handle start time (assume same period unless specified)
        if 'am' in time_str and time_str.index('am') < time_str.index('-'):
            start_hour = start_num if start_num != 12 else 0
        elif period == 'pm':
            start_hour = start_num + 12 if start_num != 12 else 12
        else:
            start_hour = start_num
            
        return start_hour, end_hour
    
    # Handle 24hr format like "14:00-18:00" or "14-18"
    match = re.match(r'(\d+)(?::\d+)?[-–](\d+)(?::\d+)?', time_str)
    if match:
        return int(match.group(1)), int(match.group(2))
    
    raise ValueError("Invalid time format. Use '2pm-6pm' or '14:00-18:00'")

def validate_time_range(start_hour: int, end_hour: int, max_duration: int = 8) -> None:
    """Validate time range constraints"""
    if not (0 <= start_hour <= 23) or not (0 <= end_hour <= 23):
        raise ValueError("Hours must be between 0 and 23")
    
    if start_hour >= end_hour:
        raise ValueError("Start time must be before end time")
        
    if end_hour - start_hour > max_duration:
        raise ValueError(f"Maximum duration is {max_duration} hours")

def is_within_booking_window(target_date: date, max_days_ahead: int = 1) -> bool:
    """Check if date is within allowed booking window"""
    today = date.today()
    max_date = today + timedelta(days=max_days_ahead)
    return today <= target_date <= max_date

# For JavaScript/Vue frontend - generate as JSON endpoint
def get_time_formatting_config():
    """Configuration object for frontend time formatting consistency"""
    return {
        "dateFormats": {
            "display": "%A %-m/%-d",  # Tuesday 6/27
            "short": "%-m/%-d",       # 6/27  
            "long": "%A, %B %-d"      # Tuesday, June 27
        },
        "timeFormats": {
            "12hour": True,
            "separator": "–"  # en dash, not hyphen
        }
    }

# Test cases (optional - could be in separate test file)
if __name__ == "__main__":
    # Test formatting functions
    assert format_hour_12(0) == "12am"
    assert format_hour_12(12) == "12pm" 
    assert format_hour_12(14) == "2pm"
    assert format_hour_12(23) == "11pm"
    
    assert format_time_range(14, 16) == "2pm–4pm"
    assert format_time_range(9, 12) == "9am–12pm"
    
    # Test parsing
    assert parse_time_range("2pm-6pm") == (14, 18)
    assert parse_time_range("9am-12pm") == (9, 12)
    assert parse_time_range("14:00-18:00") == (14, 18)
    
    print("✅ All time formatting tests passed!")