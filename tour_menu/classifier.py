# tour_menu/classifier.py
from typing import List, Dict, Any, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import re  # For date parsing if needed

def classify_destination(message: str, upper_keywords: Dict[str, List[str]]) -> str:
    msg_upper = message.upper()
    for dest, keywords in upper_keywords.items():
        if any(kw in msg_upper for kw in keywords):
            return dest
    return 'Other'

def parse_date(date_str: str) -> datetime:
    """Parse 'MM/DD/YY' to full datetime (assume current century for YY < 50)."""
    try:
        month, day, year = map(int, date_str.split('/'))
        if year < 50:
            year += 2000
        else:
            year += 1900
        return datetime(year, month, day)
    except ValueError:
        return datetime.min  # Invalid date fallback

def filter_tour_messages(messages: List[Dict[str, Any]], upper_keywords: Dict[str, List[str]], recent_days: int, debug: bool = False) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    today = datetime(2025, 10, 7)  # Hardcoded as per context; or use datetime.now() for dynamic
    cutoff = today - timedelta(days=recent_days)
    tour_msgs = []
    misc_msgs = []
    for msg in messages:
        msg_date = parse_date(msg['date'])
        if msg_date < cutoff:
            continue  # Skip old messages
        dest = classify_destination(msg['message'], upper_keywords)
        if dest != 'Other':
            msg_copy = msg.copy()
            msg_copy['destination'] = dest
            tour_msgs.append(msg_copy)
        elif msg['date'] >= cutoff.strftime('%m/%d/%y') and (msg['message'].strip() or msg['attachments']):  # Fallback string for misc
            msg_copy = msg.copy()
            msg_copy['destination'] = 'Misc'
            misc_msgs.append(msg_copy)
    if debug:
        print(f"=== DEBUG: Filtered {len(tour_msgs)} tour msgs + {len(misc_msgs)} misc msgs (cutoff: {cutoff.strftime('%Y-%m-%d')}) ===")
    return tour_msgs, misc_msgs