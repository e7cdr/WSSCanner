# tour_menu/renderer.py
import os
import webbrowser
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any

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
    
    # Prepare tab buttons (tour + Misc if exists)
    tab_buttons = []
    for dest in destinations:
        tab_id = dest.lower().replace(' ', '_')
        tab_buttons.append(f'<button class="tab-button" onclick="openTab(\'{tab_id}\')">{dest.upper()}</button>')
    
    has_misc = bool(misc_messages)
    misc_tab_id = 'misc'
    if has_misc:
        tab_buttons.append(f'<button class="tab-button" onclick="openTab(\'{misc_tab_id}\')">MISC</button>')
    
    html_path = os.path.join(output_dir, html_path)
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
    html.append(f'<h1>Daily Tour Menu ({datetime.now().strftime("%Y-%m-%d")})</h1>')
    html.append('<div class="note"><strong>Note:</strong> Open this HTML file from the script\'s folder to view embedded media. Click attachments to open/download!</div>')
    
    # Tab container
    html.append('<div class="tab-container">')
    html.append('<div class="tab-buttons">')
    html.append(''.join(tab_buttons))  # All buttons including Misc
    html.append('</div>')
    
    # Tab contents (tour + Misc)
    for dest in destinations:
        tab_id = dest.lower().replace(' ', '_')
        html.append(f'<div id="{tab_id}" class="tab-content destination">')
        html.append(f'<h2>📍 {dest.upper()}</h2>')
        seen_texts = set()
        for msg in grouped[dest]:
            msg_text = msg['message']
            if msg_text in seen_texts:
                continue  # Skip exact duplicates
            seen_texts.add(msg_text)
            
            replaced = msg_text.replace("\n", "<br>")
            html.append('<div class="message-card">')
            html.append(f'<div class="message-header">🕒 {msg["date"]} {msg["time"]} | 👤 {msg["sender"]}</div>')
            html.append(f'<div class="message-text">{replaced}</div>')
            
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
    
    # Misc Tab
    if has_misc:
        html.append(f'<div id="{misc_tab_id}" class="tab-content misc-section">')
        html.append('<h2>📂 MISC (Non-keyword Messages)</h2>')
        seen_texts = set()
        for msg in sorted(misc_messages, key=lambda m: (m['date'], m['time'])):
            msg_text = msg['message']
            if msg_text in seen_texts:
                continue
            seen_texts.add(msg_text)
            
            replaced = msg_text.replace("\n", "<br>")
            html.append('<div class="message-card">')
            html.append(f'<div class="message-header">🕒 {msg["date"]} {msg["time"]} | 👤 {msg["sender"]}</div>')
            html.append(f'<div class="message-text">{replaced}</div>')
            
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
    html.append('</body></html>')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(html))
    
    print(f"Improved HTML menu generated: {html_path} (with tabs for destinations + Misc, direct media links in ./tour_media/)")
    
    if auto_open:
        webbrowser.open('file://' + os.path.abspath(html_path))
        print("Opened HTML in default browser!")
