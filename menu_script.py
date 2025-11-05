import re
import os
import json
import base64
import shutil
from datetime import datetime, timedelta
from typing import List, Dict, Any
import zipfile
from pathlib import Path
from collections import defaultdict
import webbrowser  # For optional auto-open HTML

# Hardcoded destinations (edit as needed)
DESTINATIONS = {
    'Mexico': ['MEXICO', '🇲🇽', 'CANCÚN', 'RIVIERA MAYA', 'CIUDAD DE MÉXICO', 'OAXACA', 'CHIAPAS', 'GUADALAJARA'],
    'Buenos Aires': ['BUENOS AIRES', '🇦🇷', 'EL CALAFATE', 'PATAGONIA', 'GLACIAR PERITO MORENO'],
    'Punta Cana': ['PUNTA CANA', 'REPÚBLICA DOMINICANA', '🇩🇴', 'CARIBE'],
    'Cusco': ['CUSCO', 'OLLANTAYTAMBO', '🇵🇪', 'MACHU PICCHU', 'PERÚ EXPERTS'],
    'Galapagos': ['GALÁPAGOS', '🐢', 'ISLAS GALÁPAGOS', 'PARQUE NACIONAL GALÁPAGOS'],
    'Medellin': ['MEDELLÍN', '🇨🇴', 'COLOMBIA', 'QUÉ CHIMBA'],
    'Brasil': ['BRASIL', '🇧🇷', 'PLAYAS PARADISÍACAS'],
    'Eje Cafetero': ['EJE CAFETERO', 'SALENTO', 'VALLE DE COCORA', 'PARQUE DEL CAFÉ'],
    'Panama': ['PANAMÁ', '🇵🇦', 'SERVICIOS EN PRIVADA'],
    'Paracas': ['PARACAS', 'ISLAS BALLESTAS', 'RESERVA NACIONAL DE PARACAS'],
    'Lima Ica': ['LIMA', 'ICA', 'HUACACHINA', 'LIMA&ICA'],
}

def unzip_chat_export(zip_path: str, output_dir: str = '.', extract_to: str = 'extracted_chat_temp', debug: bool = False) -> tuple[str, str]:
    extract_to = os.path.join(output_dir, extract_to)
    if os.path.exists(extract_to):
        shutil.rmtree(extract_to)
    os.makedirs(extract_to)
    
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)
    
    if debug:
        print(f"\n=== DEBUG: Extracted ZIP contents in {extract_to} ===")
        for root, dirs, files in os.walk(extract_to):
            level = root.replace(extract_to, '').count(os.sep)
            indent = ' ' * 2 * level
            print(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 2 * (level + 1)
            for file in files:
                print(f"{subindent}{file}")
    
    txt_files = [f for f in os.listdir(extract_to) if f.endswith('.txt')]
    if not txt_files:
        raise ValueError("No TXT file found in ZIP.")
    
    txt_path = os.path.join(extract_to, txt_files[0])
    return txt_path, extract_to

def parse_whatsapp_chat(txt_path: str, extract_dir: str, debug: bool = False) -> List[Dict[str, Any]]:
    messages = []
    with open(txt_path, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        match = re.match(r'^(\d{1,2}/\d{1,2}/\d{2}), (\d{2}:\d{2}) - (.+?): (.*)$', line)
        if match:
            date_str, time_str, sender, msg = match.groups()
            attachments = []
            # Check if this is an attachment line
            if '(file attached)' in msg:
                clean_filename = msg.split('(file attached)')[0].strip()
                attachments = [clean_filename]
                msg = ''  # Empty text for att-only
            messages.append({
                'date': date_str,
                'time': time_str,
                'sender': sender,
                'message': msg.strip(),
                'attachments': attachments
            })
            i += 1
        else:
            i += 1
    
    if debug:
        print(f"\n=== DEBUG: All parsed messages with attachments ===")
        for idx, msg in enumerate(messages):
            if msg['attachments']:
                print(f"Message {idx} ({msg['date']} {msg['time']}, {msg['sender']}): attachments={msg['attachments']}, text='{msg['message'][:50]}...'")
    
    return messages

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

def classify_destination(message: str, upper_keywords: Dict[str, List[str]]) -> str:
    msg_upper = message.upper()
    for dest, keywords in upper_keywords.items():
        if any(kw in msg_upper for kw in keywords):
            return dest
    return 'Other'

def filter_tour_messages(messages: List[Dict[str, Any]], upper_keywords: Dict[str, List[str]], recent_days: int, debug: bool = False) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    cutoff_date = (datetime.now() - timedelta(days=recent_days)).strftime('%m/%d/%y')
    tour_msgs = []
    misc_msgs = []
    for msg in messages:
        dest = classify_destination(msg['message'], upper_keywords)
        if dest != 'Other' and msg['date'] >= cutoff_date:
            msg_copy = msg.copy()
            msg_copy['destination'] = dest
            tour_msgs.append(msg_copy)
        elif dest == 'Other' and msg['date'] >= cutoff_date and (msg['message'].strip() or msg['attachments']):
            msg_copy = msg.copy()
            msg_copy['destination'] = 'Misc'
            misc_msgs.append(msg_copy)
    if debug:
        print(f"=== DEBUG: Filtered {len(tour_msgs)} tour msgs + {len(misc_msgs)} misc msgs ===")
    return tour_msgs, misc_msgs

def dedupe_messages(tour_messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove exact duplicate messages within same destination to reduce chat-like repetition."""
    seen = set()
    unique = []
    for msg in tour_messages:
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

def print_console_menu(tour_messages: List[Dict[str, Any]], misc_messages: List[Dict[str, Any]], extract_dir: str):
    if not tour_messages and not misc_messages:
        print("No recent messages found.")
        return
    
    # Tour Menu
    grouped = defaultdict(list)
    for msg in sorted(tour_messages, key=lambda m: (m['destination'], m['date'], m['time'])):
        grouped[msg['destination']].append(msg)
    
    print(f"\n=== DAILY TOUR MENU ({datetime.now().strftime('%Y-%m-%d')}) ===\n")
    for dest, msgs in grouped.items():
        print(f"📍 {dest.upper()}")
        print("-" * 50)
        for msg in msgs:
            print(f"🕒 {msg['date']} {msg['time']} | 👤 {msg['sender']}")
            print(f"   {msg['message'][:120]}..." if len(msg['message']) > 120 else f"   {msg['message']}")
            if msg['attachments']:
                print("   📎 Attachments:")
                for att in msg['attachments']:
                    full_path = os.path.join(extract_dir, att)
                    print(f"      - {att} (path: {full_path})")
            print()
        print()
    
    # Misc Section
    if misc_messages:
        print("=== MISC MESSAGES (Non-keyword, recent) ===")
        print("-" * 50)
        for msg in sorted(misc_messages, key=lambda m: (m['date'], m['time'])):
            print(f"🕒 {msg['date']} {msg['time']} | 👤 {msg['sender']}")
            print(f"   {msg['message'][:120]}..." if len(msg['message']) > 120 else f"   {msg['message']}")
            if msg['attachments']:
                print("   📎 Attachments:")
                for att in msg['attachments']:
                    full_path = os.path.join(extract_dir, att)
                    print(f"      - {att} (path: {full_path})")
            print()

def generate_improved_html_menu(tour_messages: List[Dict[str, Any]], misc_messages: List[Dict[str, Any]], extract_dir: str, media_paths: Dict[str, str], output_dir: str = '.', html_path: str = 'tour_menu.html', auto_open: bool = False):
    """
    Enhanced HTML: Menu-card style with tabs for destinations (keywords) + Misc. Deduped, relative links for all media.
    Includes clickable links for every attachment to open/download directly.
    """
    # Group messages by destination for tabs
    grouped = defaultdict(list)
    destinations = []
    for msg in sorted(tour_messages, key=lambda m: (m['destination'], m['date'], m['time'])):
        grouped[msg['destination']].append(msg)
        if msg['destination'] not in destinations:
            destinations.append(msg['destination'])
    
    html = [
        '''<!DOCTYPE html>
        <html><head><title>Daily Tour Menu</title>
        <meta charset="UTF-8">
        <style>
            body { font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; line-height: 1.5; }
            h1 { text-align: center; color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
            .note { background: #fff3cd; border: 1px solid #ffeaa7; padding: 10px; border-radius: 5px; margin-bottom: 20px; font-size: 0.9em; }
            .tab-container { margin-bottom: 20px; }
            .tab-buttons { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 10px; }
            .tab-button { background: #007bff; color: white; border: none; padding: 10px 15px; border-radius: 5px 5px 0 0; cursor: pointer; font-size: 14px; }
            .tab-button.active { background: #0056b3; }
            .tab-button:hover { background: #0056b3; }
            .tab-content { display: none; }
            .tab-content.active { display: block; }
            .destination { margin: 30px 0; padding: 20px; border: 2px solid #007bff; border-radius: 10px; background: #f8f9fa; }
            .destination h2 { color: #007bff; margin-top: 0; font-size: 1.5em; }
            .misc-section { margin: 30px 0; padding: 20px; border: 2px solid #6c757d; border-radius: 10px; background: #f8f9fa; }
            .misc-section h2 { color: #6c757d; margin-top: 0; font-size: 1.5em; }
            .message-card { background: white; margin: 15px 0; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .message-header { font-size: 0.9em; color: #666; margin-bottom: 10px; border-bottom: 1px solid #eee; padding-bottom: 5px; }
            .message-text { line-height: 1.4; margin-bottom: 10px; }
            .attachments { margin-top: 10px; padding: 10px; background: #e9ecef; border-radius: 5px; }
            .attachments h4 { margin: 0 0 10px 0; color: #495057; }
            .att-item { display: inline-block; margin: 5px; padding: 5px; background: white; border-radius: 3px; border: 1px solid #dee2e6; }
            img, video { max-width: 300px; height: auto; margin: 5px; border-radius: 5px; display: block; }
            .doc-link { color: #007bff; text-decoration: none; font-weight: bold; }
            .doc-link:hover { text-decoration: underline; }
            .repeat-note { font-style: italic; color: #999; font-size: 0.8em; }
        </style>
        <script>
            function openTab(tabName) {
                var i, tabContent, tabButtons;
                tabContent = document.getElementsByClassName("tab-content");
                for (i = 0; i < tabContent.length; i++) {
                    tabContent[i].style.display = "none";
                }
                tabButtons = document.getElementsByClassName("tab-button");
                for (i = 0; i < tabButtons.length; i++) {
                    tabButtons[i].className = tabButtons[i].className.replace(" active", "");
                }
                document.getElementById(tabName).style.display = "block";
                event.currentTarget.className += " active";
            }
            // Open first tab by default
            document.addEventListener('DOMContentLoaded', function() {
                if (document.getElementsByClassName('tab-button').length > 0) {
                    document.getElementsByClassName('tab-button')[0].click();
                }
            });
        </script></head><body>'''
    ]
    html_path = os.path.join(output_dir, html_path)
    html.append(f'<h1>Daily Tour Menu ({datetime.now().strftime("%Y-%m-%d")})</h1>')
    html.append('<div class="note"><strong>Note:</strong> Open this HTML file from the script\'s folder to view embedded media. Click attachments to open/download!</div>')
    
    # Tab buttons (tour destinations only)
    html.append('<div class="tab-container">')
    html.append('<div class="tab-buttons">')
    for dest in destinations:
        tab_id = dest.lower().replace(' ', '_')
        html.append(f'<button class="tab-button" onclick="openTab(\'{tab_id}\')">{dest.upper()}</button>')
    html.append('</div>')
    
    # Tab contents (tour)
    for dest in destinations:
        tab_id = dest.lower().replace(' ', '_')
        html.append(f'<div id="{tab_id}" class="tab-content">')
        seen_texts = set()
        for msg in grouped[dest]:
            msg_text = msg['message']
            if msg_text in seen_texts:
                continue  # Skip exact duplicates
            seen_texts.add(msg_text)
            
            html.append('<div class="message-card">')
            html.append(f'<div class="message-header">🕒 {msg["date"]} {msg["time"]} | 👤 {msg["sender"]}</div>')
            html.append(f'<div class="message-text">{msg["message"].replace("\n", "<br>")}</div>')
            
            if msg['attachments']:
                html.append('<div class="attachments">')
                html.append('<h4>📎 Attachments:</h4>')
                for att in msg['attachments']:
                    media_rel = media_paths.get(att, f"tour_media/{os.path.basename(att)}")
                    ext = os.path.splitext(att)[1].lower()
                    if ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
                        html.append(f'<div class="att-item"><img src="{media_rel}" alt="{att}" onerror="this.style.display=\'none\'; this.nextElementSibling.style.display=\'block\'"><br><small>(Image: {att})</small></div>')
                    elif ext in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
                        html.append(f'<div class="att-item"><video controls width="300"><source src="{media_rel}" type="video/{ext[1:]}"></video><br><small>(Video: <a href="{media_rel}" class="doc-link">Open {att}</a>)</small></div>')
                    else:
                        html.append(f'<div class="att-item"><a href="{media_rel}" class="doc-link" download>{att}</a><br><small>(Download: {att})</small></div>')
                html.append('</div>')
            html.append('</div>')
        html.append('</div>')
    
    html.append('</div>')  # Close tab-container
    
    # Misc Section (outside tabs)
    if misc_messages:
        html.append('<div class="misc-section">')
        html.append('<h2>📂 MISC (Non-keyword Messages)</h2>')
        seen_texts = set()
        for msg in sorted(misc_messages, key=lambda m: (m['date'], m['time'])):
            msg_text = msg['message']
            if msg_text in seen_texts:
                continue
            seen_texts.add(msg_text)
            
            html.append('<div class="message-card">')
            html.append(f'<div class="message-header">🕒 {msg["date"]} {msg["time"]} | 👤 {msg["sender"]}</div>')
            html.append(f'<div class="message-text">{msg["message"].replace("\n", "<br>")}</div>')
            
            if msg['attachments']:
                html.append('<div class="attachments">')
                html.append('<h4>📎 Attachments:</h4>')
                for att in msg['attachments']:
                    media_rel = media_paths.get(att, f"tour_media/{os.path.basename(att)}")
                    ext = os.path.splitext(att)[1].lower()
                    if ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
                        html.append(f'<div class="att-item"><img src="{media_rel}" alt="{att}" onerror="this.style.display=\'none\'; this.nextElementSibling.style.display=\'block\'"><br><small>(Image: {att})</small></div>')
                    elif ext in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
                        html.append(f'<div class="att-item"><video controls width="300"><source src="{media_rel}" type="video/{ext[1:]}"></video><br><small>(Video: <a href="{media_rel}" class="doc-link">Open {att}</a>)</small></div>')
                    else:
                        html.append(f'<div class="att-item"><a href="{media_rel}" class="doc-link" download>{att}</a><br><small>(Download: {att})</small></div>')
                html.append('</div>')
            html.append('</div>')
        html.append('</div>')
    
    html.append('</body></html>')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(html))
    
    print(f"Improved HTML menu generated: {html_path} (with tabs for destinations + Misc, direct media links in ./tour_media/)")
    
    if auto_open:
        webbrowser.open('file://' + os.path.abspath(html_path))
        print("Opened HTML in default browser!")

def get_user_inputs():
    """
    Interactive prompts for user input if no CLI args provided.
    Returns (zip_path, output_dir, output_html, recent_days, auto_open, debug)
    """
    print("=== WhatsApp Tour Menu Generator ===")
    print("Welcome! This script will process your WhatsApp chat export ZIP to create a tour menu.")
    
    # ZIP path
    if len(sys.argv) > 1:
        zip_path = sys.argv[1]
    else:
        zip_path = input("Enter the full path to your WhatsApp ZIP export (e.g., C:\\path\\to\\chat.zip): ").strip()
        if not zip_path:
            raise ValueError("ZIP path is required.")
        if not os.path.exists(zip_path):
            raise ValueError(f"ZIP file not found: {zip_path}")
    
    # Output dir
    if len(sys.argv) > 2:
        output_dir = sys.argv[2]
    else:
        output_dir = input("Enter output folder path (default: current dir): ").strip()
        if not output_dir:
            output_dir = '.'
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
    
    # Recent days
    if len(sys.argv) > 3:
        try:
            recent_days = int(sys.argv[3])
        except:
            recent_days = 7
    else:
        recent_days_input = input("How many recent days to include in the menu? (default: 7): ").strip()
        recent_days = int(recent_days_input) if recent_days_input.isdigit() else 7
    
    # HTML output
    if len(sys.argv) > 4:
        output_html = sys.argv[4].lower() in ['true', 'yes', '1']
    else:
        html_input = input("Generate HTML menu with embedded media? (y/n, default: y): ").strip().lower()
        output_html = html_input in ['y', 'yes', '1'] or not html_input
    
    # Auto-open HTML
    if len(sys.argv) > 5:
        auto_open = sys.argv[5].lower() in ['true', 'yes', '1']
    else:
        auto_input = input("Auto-open the HTML in your browser after generation? (y/n, default: n): ").strip().lower()
        auto_open = auto_input in ['y', 'yes', '1']
    
    # Debug mode
    if len(sys.argv) > 6:
        debug = sys.argv[6].lower() in ['true', 'yes', '1']
    else:
        debug_input = input("Enable debug mode (shows file search/copy details)? (y/n, default: n): ").strip().lower()
        debug = debug_input in ['y', 'yes', '1']
    
    print(f"\nSettings: ZIP={zip_path}, Output={output_dir}, Recent Days={recent_days}, HTML={output_html}, Auto-Open={auto_open}, Debug={debug}")
    confirm = input("Proceed? (y/n): ").strip().lower()
    if confirm not in ['y', 'yes']:
        print("Cancelled.")
        sys.exit(0)
    
    return zip_path, output_dir, output_html, recent_days, auto_open, debug

def generate_on_the_go_menu(zip_path: str, output_dir: str = '.', output_html: bool = True, recent_days: int = 7, auto_open: bool = False, debug: bool = False):
    upper_keywords = {k: [kw.upper() for kw in v] for k, v in DESTINATIONS.items()}
    
    txt_path, extract_dir = unzip_chat_export(zip_path, output_dir, debug=debug)
    all_messages = parse_whatsapp_chat(txt_path, extract_dir, debug=debug)
    print(f"Parsed {len(all_messages)} total messages.")
    
    # Classify destinations for all
    for msg in all_messages:
        msg['destination'] = classify_destination(msg['message'], upper_keywords)
    
    # Associate followups before filtering
    all_messages = associate_followup_attachments(all_messages, debug=debug)
    
    tour_messages, misc_messages = filter_tour_messages(all_messages, upper_keywords, recent_days, debug=debug)
    print(f"Found {len(tour_messages)} recent tour messages (last {recent_days} days).")
    
    # Dedupe and copy media (now includes misc)
    unique_tours = dedupe_messages(tour_messages)
    unique_misc = dedupe_messages(misc_messages)
    media_paths = copy_media_to_menu_dir(unique_tours, unique_misc, extract_dir, output_dir, debug=debug)
    
    print_console_menu(unique_tours, unique_misc, extract_dir)
    
    if output_html:
        generate_improved_html_menu(unique_tours, unique_misc, extract_dir, media_paths, output_dir, auto_open=auto_open)
    
    # Optional cleanup
    # shutil.rmtree(extract_dir)
    
    print(f"\nDone! Check console output and {os.path.join(output_dir, 'tour_menu.html')} (if generated). Media files are in {os.path.join(output_dir, 'tour_media/')}")

if __name__ == "__main__":
    import sys
    try:
        zip_path, output_dir, output_html, recent_days, auto_open, debug = get_user_inputs()
        generate_on_the_go_menu(zip_path, output_dir, output_html, recent_days, auto_open, debug)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)