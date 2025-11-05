# tour_menu/main.py
from typing import Tuple, Dict, List
import sys
import os
import json
from .parser import unzip_chat_export, parse_whatsapp_chat
from .classifier import classify_destination, filter_tour_messages
from .processor import associate_followup_attachments, dedupe_messages, copy_media_to_menu_dir
from .renderer import print_console_menu, generate_improved_html_menu

# Default destinations (loaded/saved to JSON)
DEFAULT_DESTINATIONS = {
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

def load_keywords(output_dir: str) -> Dict[str, List[str]]:
    """Load keywords from JSON in output_dir; fallback to defaults."""
    keywords_file = os.path.join(output_dir, 'keywords.json')
    if os.path.exists(keywords_file):
        with open(keywords_file, 'r', encoding='utf-8') as f:
            loaded = json.load(f)
            print(f"Loaded keywords from {keywords_file}")
            return loaded
    print("Using default keywords (no JSON found).")
    return DEFAULT_DESTINATIONS

def save_keywords(keywords: Dict[str, List[str]], output_dir: str):
    """Save keywords to JSON in output_dir."""
    keywords_file = os.path.join(output_dir, 'keywords.json')
    with open(keywords_file, 'w', encoding='utf-8') as f:
        json.dump(keywords, f, indent=4, ensure_ascii=False)
    print(f"Saved keywords to {keywords_file}")

def edit_keywords(keywords: Dict[str, List[str]]) -> Dict[str, List[str]]:
    """Prompt user to add/edit keywords."""
    print("\nCurrent keywords:")
    for dest, kws in keywords.items():
        print(f"{dest}: {', '.join(kws)}")
    
    while True:
        add = input("\nAdd keyword? (y/n): ").strip().lower()
        if add != 'y':
            break
        dest = input("Destination (or 'new' for new): ").strip()
        kw = input("Keyword: ").strip().upper()
        if dest == 'new':
            dest = input("New destination name: ").strip()
            keywords[dest] = [kw]
        elif dest in keywords:
            keywords[dest].append(kw)
        else:
            keywords[dest] = [kw]
        print(f"Added '{kw}' to {dest}.")
    
    return keywords

def get_user_inputs():
    """
    Interactive prompts for user input if no CLI args provided.
    Returns (zip_path, output_dir, keywords, output_html, recent_days, auto_open, debug)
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
        os.makedirs(output_dir, exist_ok=True)
    
    # Keywords
    keywords = load_keywords(output_dir)
    edit = input("Edit keywords? (y/n): ").strip().lower()
    if edit == 'y':
        keywords = edit_keywords(keywords)
        save_keywords(keywords, output_dir)
    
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
    
    return zip_path, output_dir, keywords, output_html, recent_days, auto_open, debug

def generate_on_the_go_menu(zip_path: str, output_dir: str = '.', keywords: Dict[str, List[str]] = None, output_html: bool = True, recent_days: int = 7, auto_open: bool = False, debug: bool = False):
    if keywords is None:
        keywords = DEFAULT_DESTINATIONS
    upper_keywords = {k: [kw.upper() for kw in v] for k, v in keywords.items()}
    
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
    try:
        zip_path, output_dir, keywords, output_html, recent_days, auto_open, debug = get_user_inputs()
        generate_on_the_go_menu(zip_path, output_dir, keywords, output_html, recent_days, auto_open, debug)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)