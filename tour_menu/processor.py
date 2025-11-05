# tour_menu/processor.py
import os
import shutil
from typing import List, Dict, Any
from datetime import datetime
from collections import defaultdict

def associate_followup_attachments(messages: List[Dict[str, Any]], max_followups: int = 10, time_tolerance_minutes: int = 5, debug: bool = False) -> List[Dict[str, Any]]:
    """
    Post-process: For messages with destination keywords (non-empty text), append attachments from subsequent same-sender att-only messages
    that are close in time. Skips adding the followup att msgs to the final list.
    """
    processed = []
    i = 0
    while i < len(messages):
        msg = messages[i]
        processed.append(msg)
        
        # Skip if no destination (att-only or other)
        if msg.get('destination') == 'Other' or not msg['message'].strip():
            i += 1
            continue
        
        # Parse timestamp
        try:
            dt = datetime.strptime(f"{msg['date']} {msg['time']}", '%m/%d/%y %H:%M')
        except ValueError:
            i += 1
            continue
        
        # Look ahead for followups
        j = i + 1
        while j < len(messages) and j < i + max_followups:
            next_msg = messages[j]
            if next_msg['sender'] == msg['sender'] and next_msg['attachments'] and not next_msg['message'].strip():
                try:
                    next_dt = datetime.strptime(f"{next_msg['date']} {next_msg['time']}", '%m/%d/%y %H:%M')
                    time_diff = (next_dt - dt).total_seconds() / 60
                    if time_diff <= time_tolerance_minutes:
                        msg['attachments'].extend(next_msg['attachments'])
                        if debug:
                            print(f"Associated followup atts from {j} to {i}: {next_msg['attachments']} (time diff: {time_diff:.1f} min)")
                        j += 1
                        continue
                except ValueError:
                    pass
            break  # Stop if not matching
        i = j  # Skip to after last associated
    
    if debug:
        print(f"=== DEBUG: Association summary ===")
        for msg in processed:
            if len(msg['attachments']) > 1 or (len(msg['attachments']) == 1 and not msg['message'].strip()):
                print(f"Msg {msg['date']} {msg['time']}: {len(msg['attachments'])} atts {'(associated)' if len(msg['attachments']) > 1 else '(single)'}")
    
    return processed

def dedupe_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove exact duplicate messages within same destination to reduce chat-like repetition."""
    seen = set()
    unique = []
    for msg in messages:
        key = (msg['destination'], msg['message'])
        if key not in seen:
            seen.add(key)
            unique.append(msg)
    return unique

def copy_media_to_menu_dir(tour_messages: List[Dict[str, Any]], misc_messages: List[Dict[str, Any]], extract_dir: str, output_dir: str = '.', media_dir: str = 'tour_media', debug: bool = False):
    """Copy all unique attachments from tour + misc to a media subdir."""
    media_dir = os.path.join(output_dir, media_dir)
    if os.path.exists(media_dir):
        shutil.rmtree(media_dir)
    os.makedirs(media_dir)
    
    all_atts = set()
    for msg in tour_messages + misc_messages:
        for att in msg['attachments']:
            all_atts.add(att)
    
    if debug:
        print(f"\n=== DEBUG: Unique attachments to copy ({len(all_atts)} total) ===")
        for att in sorted(all_atts):
            print(f"  - {att}")
    
    copied = {}
    copied_count = 0
    for att in all_atts:
        # Try to find and copy from extract_dir
        src_found = None
        for root, _, files in os.walk(extract_dir):
            if att in files:
                src_found = os.path.join(root, att)
                break
        
        if src_found and os.path.exists(src_found):
            # Flatten to media_dir (no subdirs for simplicity)
            flat_dest = os.path.join(media_dir, os.path.basename(att))
            shutil.copy2(src_found, flat_dest)
            rel_path = f"tour_media/{os.path.basename(att)}"
            copied[att] = rel_path
            copied_count += 1
            if debug:
                print(f"  Copied: {att} -> {rel_path} (from {src_found})")
        else:
            if debug:
                print(f"  Warning: Could not find or copy {att}")
    
    if debug:
        print(f"\n=== DEBUG: Copy summary ===")
        print(f"  Successfully copied: {copied_count}/{len(all_atts)} files")
        if copied:
            print(f"  Copied files: {list(copied.values())}")
    
    return copied  # Dict of original att name -> relative path