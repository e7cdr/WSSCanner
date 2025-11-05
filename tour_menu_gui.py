import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import json
from tour_menu.main import generate_on_the_go_menu, load_keywords, save_keywords  # Updated imports

class TourMenuGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("WhatsApp Tour Menu Generator")
        self.root.geometry("700x700")
        self.root.configure(bg='#f0f0f0')
        
        # Modern theme
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Title.TLabel', font=('Arial', 14, 'bold'), background='#f0f0f0')
        style.configure('TButton', font=('Arial', 10))
        style.map('TButton', background=[('active', '#0056b3')])
        
        # Title
        title_label = ttk.Label(root, text="WhatsApp Tour Menu Generator", style='Title.TLabel')
        title_label.pack(pady=20)
        
        # Main Frame
        main_frame = ttk.Frame(root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ZIP Path Section
        zip_frame = ttk.LabelFrame(main_frame, text="ZIP File", padding="10")
        zip_frame.pack(fill=tk.X, pady=5)
        self.zip_path = tk.StringVar()
        ttk.Entry(zip_frame, textvariable=self.zip_path, width=50).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        ttk.Button(zip_frame, text="Browse", command=self.browse_zip).pack(side=tk.RIGHT)
        
        # Output Folder Section
        output_frame = ttk.LabelFrame(main_frame, text="Output Folder", padding="10")
        output_frame.pack(fill=tk.X, pady=5)
        self.output_dir = tk.StringVar(value=os.path.dirname(__file__) or os.getcwd())
        ttk.Entry(output_frame, textvariable=self.output_dir, width=50).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        ttk.Button(output_frame, text="Browse", command=self.browse_output).pack(side=tk.RIGHT)
        
        # Keywords Section
        keywords_frame = ttk.LabelFrame(main_frame, text="Keywords", padding="10")
        keywords_frame.pack(fill=tk.X, pady=5)
        ttk.Button(keywords_frame, text="Edit Keywords", command=self.edit_keywords).pack()
        self.keywords_var = None  # Will load on edit
        
        # Settings Section
        settings_frame = ttk.LabelFrame(main_frame, text="Settings", padding="10")
        settings_frame.pack(fill=tk.X, pady=5)
        
        # Recent Days
        ttk.Label(settings_frame, text="Recent Days:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.recent_days = tk.IntVar(value=7)
        ttk.Spinbox(settings_frame, from_=1, to=30, textvariable=self.recent_days, width=10).grid(row=0, column=1, padx=10, pady=2)
        
        # Checkboxes
        self.generate_html = tk.BooleanVar(value=True)
        ttk.Checkbutton(settings_frame, text="Generate HTML", variable=self.generate_html).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=2)
        
        self.auto_open = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings_frame, text="Auto-Open HTML", variable=self.auto_open).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=2)
        
        self.debug = tk.BooleanVar(value=False)
        ttk.Checkbutton(settings_frame, text="Debug Mode", variable=self.debug).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=2)
        
        # Generate Button
        ttk.Button(main_frame, text="Generate Menu", command=self.run_generator, style='Accent.TButton').pack(pady=20)
        
        # Status
        self.status = ttk.Label(main_frame, text="Ready", foreground="green")
        self.status.pack(pady=5)
    
    def browse_zip(self):
        filename = filedialog.askopenfilename(title="Select ZIP", filetypes=[("ZIP files", "*.zip")])
        if filename:
            self.zip_path.set(filename)
    
    def browse_output(self):
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.output_dir.set(folder)
            # Reload keywords if folder changed
            self.keywords_var = None
    
    def edit_keywords(self):
        output_dir = self.output_dir.get()
        if not os.path.exists(output_dir):
            messagebox.showerror("Error", "Select output folder first.")
            return
        
        # Load keywords
        self.keywords_var = load_keywords(output_dir)
        
        # Toplevel window
        edit_win = tk.Toplevel(self.root)
        edit_win.title("Edit Keywords")
        edit_win.geometry("500x400")
        edit_win.configure(bg='#f0f0f0')
        
        # Listbox for current keywords
        list_frame = ttk.Frame(edit_win, padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(list_frame, text="Current Keywords:").pack(anchor=tk.W)
        self.kw_listbox = tk.Listbox(list_frame, height=10)
        self.kw_listbox.pack(fill=tk.BOTH, expand=True, pady=(5,0))
        for dest, kws in self.keywords_var.items():
            self.kw_listbox.insert(tk.END, f"{dest}: {', '.join(kws)}")
        
        # Controls
        control_frame = ttk.Frame(edit_win, padding="10")
        control_frame.pack(fill=tk.X)
        
        ttk.Label(control_frame, text="Destination:").grid(row=0, column=0, sticky=tk.W, padx=(0,5))
        self.dest_entry = ttk.Entry(control_frame, width=15)
        self.dest_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(control_frame, text="Keyword:").grid(row=0, column=2, sticky=tk.W, padx=(10,5))
        self.kw_entry = ttk.Entry(control_frame, width=15)
        self.kw_entry.grid(row=0, column=3, padx=5)
        
        ttk.Button(control_frame, text="Add", command=self.add_keyword).grid(row=1, column=0, columnspan=2, pady=5)
        ttk.Button(control_frame, text="Remove Selected", command=self.remove_keyword).grid(row=1, column=2, columnspan=2, pady=5)
        
        ttk.Button(control_frame, text="Save & Close", command=lambda: self.save_keywords_and_close(edit_win)).grid(row=2, column=0, columnspan=4, pady=10)
    
    def add_keyword(self):
        dest = self.dest_entry.get().strip()
        kw = self.kw_entry.get().strip().upper()
        if dest and kw:
            if dest not in self.keywords_var:
                self.keywords_var[dest] = []
            if kw not in self.keywords_var[dest]:
                self.keywords_var[dest].append(kw)
                self.kw_listbox.insert(tk.END, f"{dest}: {', '.join(self.keywords_var[dest])}")
                self.dest_entry.delete(0, tk.END)
                self.kw_entry.delete(0, tk.END)
    
    def remove_keyword(self):
        selection = self.kw_listbox.curselection()
        if selection:
            line = self.kw_listbox.get(selection[0])
            # Parse dest (simple split)
            dest = line.split(':')[0].strip()
            if dest in self.keywords_var and self.keywords_var[dest]:
                del self.keywords_var[dest][-1]  # Remove last kw for simplicity; or prompt
                if not self.keywords_var[dest]:
                    del self.keywords_var[dest]
                self.kw_listbox.delete(selection[0])
    
    def save_keywords_and_close(self, win):
        output_dir = self.output_dir.get()
        save_keywords(self.keywords_var, output_dir)
        win.destroy()
    
    def run_generator(self):
        zip_path = self.zip_path.get()
        output_dir = self.output_dir.get()
        if not zip_path or not os.path.exists(zip_path):
            messagebox.showerror("Error", "Please select a valid ZIP file.")
            return
        if not os.path.exists(output_dir):
            messagebox.showerror("Error", "Please select a valid output folder.")
            return
        
        self.status.config(text="Generating...", foreground="orange")
        self.root.update()
        
        try:
            # Load keywords (use edited if available, else from dir)
            keywords = self.keywords_var if self.keywords_var else load_keywords(output_dir)
            generate_on_the_go_menu(
                zip_path=zip_path,
                output_dir=output_dir,
                keywords=keywords,  # Pass loaded/edited keywords
                output_html=self.generate_html.get(),
                recent_days=self.recent_days.get(),
                auto_open=self.auto_open.get(),
                debug=self.debug.get()
            )
            self.status.config(text="Done! Check output folder.", foreground="green")
            messagebox.showinfo("Success", "Menu generated! Files saved to selected folder.")
            
            # Optional: Open folder (cross-platform)
            if os.name == 'nt':  # Windows
                os.startfile(output_dir)
            elif os.name == 'posix':  # Mac/Linux
                os.system(f'open "{output_dir}"' if sys.platform == 'darwin' else f'xdg-open "{output_dir}"')
            
        except Exception as e:
            self.status.config(text=f"Error: {str(e)}", foreground="red")
            messagebox.showerror("Error", str(e))

if __name__ == "__main__":
    root = tk.Tk()
    app = TourMenuGUI(root)
    root.mainloop()