import os
import re
import shutil
import zipfile
from typing import List, Dict, Any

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