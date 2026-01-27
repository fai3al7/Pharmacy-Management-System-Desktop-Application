import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import os
import traceback
import database
import bill

# ============== Theme ==============
FONT = ("Segoe UI", 10)
ACCENT = "#2aa876"
BG_APP = "#ffffff"
BG_CARD = "#fafafa"
BG_SIDE = "#e0e0e0"  # Darker sidebar
FG_TEXT = "#1f2937"
FG_MUTED = "#4b5563"
BORDER = "#e5e7eb"

def _apply_theme(root):
    style = ttk.Style(root)
    try:
        style.theme_use("vista")
    except tk.TclError:
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
    style.configure(".", font=FONT)
    style.configure("TButton", padding=6, relief="flat")
    style.configure("Accent.TButton", foreground="#ffffff", background=ACCENT)
    style.configure("Treeview", background="#ffffff", fieldbackground="#ffffff", foreground=FG_TEXT, bordercolor=BORDER)
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), foreground=FG_TEXT)
    style.map("Accent.TButton", background=[("active", ACCENT)])

def _safe_generate_bill(*args):
    try:
        bill.generate_bill(*args)
    except Exception as e:
        messagebox.showerror("Bill Error", f"Failed to generate bill: {e}")
        traceback.print_exc()

# ============== App Entrypoint ==============
def login_window():
    root = tk.Tk()
    _apply_theme(root)
    root.title("INSAF PHARMACY — Login")
    root.configure(bg=BG_APP)

    container = tk.Frame(root, bg=BG_APP)
    container.pack(expand=True)

    card = tk.Frame(container, bg=BG_CARD, bd=1, relief="solid", highlightbackground=BORDER, highlightthickness=1)
    card.pack(padx=30, pady=30)

    tk.Label(card, text="INSAF PHARMACY", font=("Segoe UI", 18, "bold"), bg=BG_CARD, fg=FG_TEXT).grid(row=0, column=0, columnspan=2, pady=(16, 8))
    tk.Label(card, text="Username", bg=BG_CARD, fg=FG_MUTED).grid(row=1, column=0, sticky="w", padx=12, pady=(8, 2))
    email = ttk.Entry(card, width=32); email.grid(row=1, column=1, padx=12, pady=(8, 2))

    tk.Label(card, text="Password", bg=BG_CARD, fg=FG_MUTED).grid(row=2, column=0, sticky="w", padx=12, pady=(2, 8))
    pw = ttk.Entry(card, show="*", width=32); pw.grid(row=2, column=1, padx=12, pady=(2, 8))

    def try_login():
        # Get values BEFORE destroying widgets
        username = email.get()
        password = pw.get()

        ok, role = database.check_credentials(username, password)
        if ok:
            root.unbind("<Return>") # Unbind the Enter key
            for w in root.winfo_children():
                w.destroy()
            PharmacyGUI(root, user_role=role, user_name=username)
        else:
            messagebox.showerror("Login Failed", "Invalid credentials.")

    ttk.Button(card, text="Login", command=try_login).grid(row=3, column=0, columnspan=2, pady=16, ipadx=8)
    root.bind("<Return>", lambda e: try_login())
    root.mainloop()

# ============== Main GUI ==============
class PharmacyGUI:

    def _print_last_bill(self):
        try:
            # Get the last sale ID
            sales = database.get_all_sales()
            if not sales:
                messagebox.showinfo("Print", "No sales found to print.")
                return

            last_sale_id = sales[0][0] # First sale in the list is the most recent

            # Get sale details
            sale_details = database.get_sale_details(last_sale_id)
            if not sale_details:
                messagebox.showerror("Print", "Could not find sale details.")
                return

            # Generate bill
            _safe_generate_bill(*sale_details)

            # Open the bill file and attempt to print
            filename = f"bills/bill_{last_sale_id}.txt"
            if os.path.exists(filename):
                # For Windows
                if os.name == 'nt':
                    os.startfile(filename, "print")
                # For macOS
                elif os.name == 'posix':
                    os.system(f"lpr {filename}")
                else:
                    # For other systems, just open the file
                    os.system(f"xdg-open {filename}")

                messagebox.showinfo("Print", "Bill sent to printer.")
            else:
                messagebox.showerror("Print", "Bill file not found.")
        except Exception as e:
            messagebox.showerror("Print Error", f"Failed to print: {e}")
            traceback.print_exc()

    def _dashboard_card(self, parent, title, value, row, col):
        card = tk.Frame(parent, bg=BG_CARD, bd=1, relief="solid",
                   highlightbackground=BORDER, highlightthickness=1,
                   padx=18, pady=12, width=200, height=100)
        card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        card.grid_propagate(False)

        tk.Label(card, text=title, font=("Segoe UI", 11, "bold"),
             bg=BG_CARD, fg=FG_MUTED).pack(anchor="w")
        tk.Label(card, text=value, font=("Segoe UI", 16, "bold"),
             bg=BG_CARD, fg=ACCENT).pack(anchor="w")

        # Configure grid weights for proper scaling
        parent.grid_columnconfigure(col, weight=1)
        parent.grid_rowconfigure(row, weight=1)

    def __init__(self, root, user_role='admin', user_name='admin'):
        self.root = root
        self.user_role = user_role
        self.user_name = user_name
        self.root.title("INSAF PHARMACY — Management")
        self.root.configure(bg=BG_APP)
        self.root.geometry("1220x780")
        self.root.minsize(1100, 720)
        _apply_theme(self.root)

        self.sidebar = tk.Frame(self.root, bg=BG_SIDE, width=230)
        self.sidebar.pack(side="left", fill="y")
        self.topbar = tk.Frame(self.root, bg=BG_APP, height=56)
        self.topbar.pack(side="top", fill="x")
        self.content = tk.Frame(self.root, bg=BG_APP)
        self.content.pack(side="right", fill="both", expand=True)

        self.selected_medicine_id = None
        self._create_topbar()
        self._create_sidebar()
        self.show_dashboard()

    # ---------- Topbar / Sidebar ----------
    def _create_topbar(self):
        bar = self.topbar

        # Logo + Name (logo.png optional)
        logo_path = "IP.jpg"
        if os.path.exists(logo_path):
            try:
                from PIL import Image, ImageTk
                # Resize the logo to a larger size
                img = Image.open(logo_path).resize((60, 60))
                self.logo_img = ImageTk.PhotoImage(img)
                tk.Label(bar, image=self.logo_img, bg=BG_APP).pack(side="left", padx=(20, 10), pady=8)
            except Exception:
                pass

        # Centered Pharmacy Name
        # Increased font size and used accent color
        tk.Label(bar, text="INSAF PHARMACY", font=("Segoe UI", 32, "bold"), bg=BG_APP, fg=ACCENT).pack(side="left", expand=True)

        # User Info at the end
        tk.Label(bar, text=f"Logged in as: {self.user_role.capitalize()}", bg=BG_APP, fg=FG_MUTED).pack(side="right", padx=12)

        self._create_user_menu()

    def _create_sidebar(self):
        for w in self.sidebar.winfo_children(): w.destroy()

        sections = [("🏠  Dashboard", self.show_dashboard), ("🛒  Sales", self.show_sales)]
        if self.user_role == "admin":
            sections.extend([
                ("💊  Medicine", self.show_medicine),
                ("📊  Sales Report", self.show_sales_report),
                ("🔥  Trending Stock", self.show_trending),
                ("⚠️  Low Stock", self.show_low_stock),
                ("📅  Expiring Soon", self.show_expiring),
                ("🧑  Customers", self.show_customers),
                ("📦  Suppliers", self.show_suppliers),
                ("👤  User Management", self.show_users),
            ])

        tk.Label(self.sidebar, text="Navigation", bg=BG_SIDE, fg=FG_MUTED, padx=16, pady=12).pack(anchor="w")
        for text, action in sections:
            btn = tk.Button(self.sidebar, text=text, anchor="w",
                            bg=BG_SIDE, fg=FG_TEXT, relief="flat", bd=0,
                            activebackground="#5e7ba0", activeforeground=FG_TEXT,
                            padx=16, pady=10, command=action)
            btn.pack(fill="x")

    def clear_content(self):
        for w in self.content.winfo_children(): w.destroy()

    def _create_user_menu(self):
        menu_btn = ttk.Menubutton(self.topbar, text="👤 Options", direction="below", style="TButton")
        menu_btn.pack(side="right", padx=12)
        menu = tk.Menu(menu_btn, tearoff=False)
        menu_btn["menu"] = menu
        menu.add_command(label="Change Password", command=self._change_password_popup)
        if self.user_role == "admin":
            menu.add_command(label="Add User", command=self._add_user)
        menu.add_command(label="Logout", command=self._logout)

    def _change_password_popup(self):
        win = tk.Toplevel(self.root)
        win.title("Change Password")
        win.configure(bg=BG_APP)
        win.grab_set()
        frame = tk.Frame(win, bg=BG_CARD, padx=20, pady=20)
        frame.pack(padx=20, pady=20)
        
        tk.Label(frame, text="Old Password:", bg=BG_CARD).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        old_pw = ttk.Entry(frame, width=30, show="*"); old_pw.grid(row=0, column=1, padx=5, pady=5)
        tk.Label(frame, text="New Password:", bg=BG_CARD).grid(row=1, column=0, sticky="w", padx=5, pady=5)
        new_pw = ttk.Entry(frame, width=30, show="*"); new_pw.grid(row=1, column=1, padx=5, pady=5)
        tk.Label(frame, text="Confirm New Password:", bg=BG_CARD).grid(row=2, column=0, sticky="w", padx=5, pady=5)
        confirm_pw = ttk.Entry(frame, width=30, show="*"); confirm_pw.grid(row=2, column=1, padx=5, pady=5)

        def save_password():
            if not old_pw.get() or not new_pw.get() or not confirm_pw.get():
                messagebox.showerror("Error", "All fields are required.", parent=win)
                return
            if new_pw.get() != confirm_pw.get():
                messagebox.showerror("Error", "New passwords do not match.", parent=win)
                return
            
            # Check old password first
            ok, _ = database.check_credentials(self.user_name, old_pw.get())
            if not ok:
                messagebox.showerror("Error", "Incorrect old password.", parent=win)
                return
                
            try:
                database.update_password(self.user_name, new_pw.get())
                messagebox.showinfo("Success", "Password changed successfully.", parent=win)
                win.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to change password: {e}", parent=win)
        
        ttk.Button(frame, text="Change Password", command=save_password).grid(row=3, columnspan=2, pady=10)

    def _add_user(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to add users.")
            return

        win = tk.Toplevel(self.root)
        win.title("Add New User")
        win.configure(bg=BG_APP)
        win.grab_set()

        frame = tk.Frame(win, bg=BG_CARD, padx=20, pady=20)
        frame.pack(padx=20, pady=20)

        tk.Label(frame, text="Username:", bg=BG_CARD).grid(row=0, column=0, sticky="w")
        username_entry = ttk.Entry(frame, width=30)
        username_entry.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(frame, text="Password:", bg=BG_CARD).grid(row=1, column=0, sticky="w")
        password_entry = ttk.Entry(frame, width=30, show="*")
        password_entry.grid(row=1, column=1, padx=5, pady=5)

        def save_user():
            username = username_entry.get()
            password = password_entry.get()
            if not username or not password:
                messagebox.showerror("Error", "Username and password cannot be empty.")
                return

            try:
                database.add_user(username, password)
                messagebox.showinfo("Success", "User added successfully.", parent=win)
                win.destroy()
                self.load_users_table()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to add user: {e}", parent=win)

        ttk.Button(frame, text="Add User", command=save_user).grid(row=2, columnspan=2, pady=10)

    def _logout(self):
        self.root.destroy()
        login_window()

    # ---------- Dashboard ----------
    def show_dashboard(self):
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP)
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Header
        tk.Label(frame, text="Home", font=("Segoe UI", 18, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        if self.user_role == "admin":
            # Stats cards
            stats_frame = tk.Frame(frame, bg=BG_APP)
            stats_frame.pack(fill="x", pady=12)

            # Get data for the stats
            total_customers = len(database.get_all_customers())
            total_medicines = len(database.get_all_medicines())
            total_suppliers = len(database.get_all_suppliers())
            total_sales = len(database.get_all_sales())
            total_stock = database.get_total_stock()
            total_stock_value = database.get_total_stock_value()

            # Create cards
            self._dashboard_card(stats_frame, "Total Customer", f"{total_customers}", 0, 0)
            self._dashboard_card(stats_frame, "Total Medicine", f"{total_medicines}", 0, 1)
            self._dashboard_card(stats_frame, "Total Supplier", f"{total_suppliers}", 0, 2)
            self._dashboard_card(stats_frame, "Total Sales", f"{total_sales}", 1, 0)
            self._dashboard_card(stats_frame, "Total Stock", f"{total_stock}", 1, 1)
            # Handle the case where total_stock_value might be None to avoid error
            stock_value_str = f"Rs. {total_stock_value:,.2f}" if total_stock_value is not None else "Rs. 0.00"
            self._dashboard_card(stats_frame, "Total Stock Price", stock_value_str, 1, 2)

        # Separator
        ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=20)

        # Create POS Invoice section
        invoice_frame = tk.Frame(frame, bg=BG_APP)
        invoice_frame.pack(fill="x", pady=10)

        tk.Label(invoice_frame, text="Create POS Invoice", font=("Segoe UI", 14, "bold"),
                 bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        # Invoice buttons
        btn_frame = tk.Frame(invoice_frame, bg=BG_APP)
        btn_frame.pack(fill="x", pady=10)

        ttk.Button(btn_frame, text="Create New Invoice",
                   command=self.show_sales).pack(side="left", padx=5)

        # Only show other buttons for admin
        if self.user_role == "admin":
            ttk.Button(btn_frame, text="Add Medicine",
                       command=self.show_medicine).pack(side="left", padx=5)
            ttk.Button(btn_frame, text="Add Customer",
                       command=self.show_customers).pack(side="left", padx=5)

        # Separator
        ttk.Separator(frame, orient="horizontal").pack(fill="x", pady=20)

        if self.user_role == "admin":
            # Reports section
            reports_frame = tk.Frame(frame, bg=BG_APP)
            reports_frame.pack(fill="x", pady=10)

            tk.Label(reports_frame, text="Sales Report", font=("Segoe UI", 14, "bold"),
                     bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

            # Report buttons
            report_btn_frame = tk.Frame(reports_frame, bg=BG_APP)
            report_btn_frame.pack(fill="x", pady=10)

            ttk.Button(report_btn_frame, text="Purchase Report",
                       command=lambda: messagebox.showinfo("Info", "Purchase Report feature coming soon")).pack(side="left", padx=5)
            ttk.Button(report_btn_frame, text="Stock Report",
                       command=self.show_low_stock).pack(side="left", padx=5)
            ttk.Button(report_btn_frame, text="Account Summary",
                       command=lambda: messagebox.showinfo("Info", "Account Summary feature coming soon")).pack(side="left", padx=5)


    # ---------- Medicine ----------
    def show_medicine(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return

        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)

        header = tk.Frame(frame, bg=BG_APP); header.pack(fill="x")
        tk.Label(header, text="Medicine Management", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(side="left")

        # Search bar
        search_box = tk.Frame(header, bg=BG_APP); search_box.pack(side="right")
        tk.Label(search_box, text="Search:", bg=BG_APP, fg=FG_MUTED).pack(side="left", padx=(0,6))
        self.meds_search = ttk.Entry(search_box, width=28); self.meds_search.pack(side="left")
        self.meds_search.bind("<KeyRelease>", lambda e: self.load_medicine_table(self.meds_search.get()))
        ttk.Button(search_box, text="Clear", command=lambda: (self.meds_search.delete(0, tk.END), self.load_medicine_table(""))).pack(side="left", padx=6)

        form = tk.Frame(frame, bg=BG_CARD, bd=1, relief="solid", highlightbackground=BORDER, highlightthickness=1, padx=12, pady=12)
        form.pack(fill="x", pady=10)

        # Form entries (Company, Generic, Type, Expiry, Quantity, Purchase, Selling, Reorder, Supplier)
        labels = [
            ("Company Name", 32),
            ("Generic Name", 32),
            ("Type (bottle/piece/vial/box)", 24),
            ("Expiry (YYYY-MM-DD)", 20),
            ("Quantity", 10),
            ("Purchase Price", 12),
            ("Selling Price", 12),
            ("Reorder Point", 10),
        ]
        self.medicine_entries = {}
        for i, (label, width) in enumerate(labels):
            tk.Label(form, text=label+":", bg=BG_CARD, fg=FG_MUTED).grid(row=i, column=0, sticky="w", pady=3)
            entry = ttk.Entry(form, width=width)
            entry.grid(row=i, column=1, padx=8, pady=3, sticky="w")
            self.medicine_entries[label] = entry

        # Supplier dropdown
        tk.Label(form, text="Supplier:", bg=BG_CARD, fg=FG_MUTED).grid(row=len(labels), column=0, sticky="w", pady=3)
        self.supplier_var = tk.StringVar()
        self.supplier_combo = ttk.Combobox(form, textvariable=self.supplier_var, state="readonly", width=30)
        self.supplier_combo.grid(row=len(labels), column=1, padx=8, pady=3, sticky="w")
        self._load_suppliers_into_combo()

        btns = tk.Frame(form, bg=BG_CARD); btns.grid(row=len(labels)+1, column=0, columnspan=2, pady=(8, 0), sticky="w")
        ttk.Button(btns, text="Add Medicine", command=self._add_medicine).pack(side="left", padx=5)
        ttk.Button(btns, text="Update Selected", command=self._update_medicine).pack(side="left", padx=5)
        ttk.Button(btns, text="Delete Selected", command=self._delete_medicine).pack(side="left", padx=5)
        ttk.Button(btns, text="Export CSV", command=self.export_medicines_csv).pack(side="left", padx=5)
        ttk.Button(btns, text="Import CSV", command=self.import_medicines_csv).pack(side="left", padx=5)

        cols = ("ID","Company","Generic","Type","Expiry","Quantity","Reorder","Purchase","Selling","Supplier")
        self.meds_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.meds_tree.heading(c, text=c, anchor=tk.CENTER)
            self.meds_tree.column(c, width=120, anchor=tk.CENTER)

        # Overwrite the width for specific columns
        self.meds_tree.column("Purchase", width=90)
        self.meds_tree.column("Selling", width=90)


        self.meds_tree.pack(fill="both", expand=True, pady=10)
        self.meds_tree.bind("<<TreeviewSelect>>", self._fill_form_from_selection)

        self.load_medicine_table()

    def _load_suppliers_into_combo(self):
        suppliers = database.get_all_suppliers()
        # Display "id - name" in dropdown for clarity
        items = ["0 - (No Supplier)"] + [f"{s[0]} - {s[1]}" for s in suppliers]
        self.supplier_combo["values"] = items
        if items: self.supplier_combo.current(0)

    def _supplier_id_from_combo(self):
        val = (self.supplier_var.get() or "0 -").split(" - ")[0].strip()
        try: return int(val)
        except: return 0

    def _fill_form_from_selection(self, event=None):
        item = self.meds_tree.focus()
        if not item: return
        vals = self.meds_tree.item(item, "values")
        if not vals: return
        _, company, generic, mtype, expiry, qty, reorder, purchase, selling, supplier = vals
        self.medicine_entries["Company Name"].delete(0, tk.END); self.medicine_entries["Company Name"].insert(0, company)
        self.medicine_entries["Generic Name"].delete(0, tk.END); self.medicine_entries["Generic Name"].insert(0, generic)
        self.medicine_entries["Type (bottle/piece/vial/box)"].delete(0, tk.END); self.medicine_entries["Type (bottle/piece/vial/box)"].insert(0, mtype)
        self.medicine_entries["Expiry (YYYY-MM-DD)"].delete(0, tk.END); self.medicine_entries["Expiry (YYYY-MM-DD)"].insert(0, expiry)
        self.medicine_entries["Quantity"].delete(0, tk.END); self.medicine_entries["Quantity"].insert(0, qty)
        self.medicine_entries["Reorder Point"].delete(0, tk.END); self.medicine_entries["Reorder Point"].insert(0, reorder)
        self.medicine_entries["Purchase Price"].delete(0, tk.END); self.medicine_entries["Purchase Price"].insert(0, purchase)
        self.medicine_entries["Selling Price"].delete(0, tk.END); self.medicine_entries["Selling Price"].insert(0, selling)
        # set supplier combo if present
        for i, v in enumerate(self.supplier_combo["values"]):
            if v.endswith(f" - {supplier}") or v == supplier:
                self.supplier_combo.current(i); break

    def _add_medicine(self):
        try:
            company = self.medicine_entries["Company Name"].get().strip()
            generic = self.medicine_entries["Generic Name"].get().strip()
            mtype = (self.medicine_entries["Type (bottle/piece/vial/box)"].get() or "piece").strip()
            expiry = self.medicine_entries["Expiry (YYYY-MM-DD)"].get().strip()
            qty = int(self.medicine_entries["Quantity"].get() or 0)
            pp = float(self.medicine_entries["Purchase Price"].get() or 0)
            sp = float(self.medicine_entries["Selling Price"].get() or 0)
            rp = int(self.medicine_entries["Reorder Point"].get() or 0)
            supplier_id = self._supplier_id_from_combo() or None

            if not company or not generic or not expiry:
                messagebox.showerror("Error", "Company, Generic and Expiry are required.")
                return

            database.add_medicine(company, generic, mtype, expiry, qty, pp, sp, rp, supplier_id)
            messagebox.showinfo("Success", "Medicine added/updated.")
            self.load_medicine_table(self.meds_search.get())
        except Exception as e:
            messagebox.showerror("Error", f"Failed to add: {e}")

    def _update_medicine(self):
        focus = self.meds_tree.focus()
        if not focus:
            messagebox.showerror("Error", "Select a medicine to update.")
            return
        med_id = int(self.meds_tree.item(focus, "values")[0])
        try:
            company = self.medicine_entries["Company Name"].get().strip()
            generic = self.medicine_entries["Generic Name"].get().strip()
            mtype = (self.medicine_entries["Type (bottle/piece/vial/box)"].get() or "piece").strip()
            expiry = self.medicine_entries["Expiry (YYYY-MM-DD)"].get().strip()
            qty = int(self.medicine_entries["Quantity"].get() or 0)
            pp = float(self.medicine_entries["Purchase Price"].get() or 0)
            sp = float(self.medicine_entries["Selling Price"].get() or 0)
            rp = int(self.medicine_entries["Reorder Point"].get() or 0)
            supplier_id = self._supplier_id_from_combo() or None

            database.update_medicine(med_id, company, generic, mtype, expiry, qty, pp, sp, rp, supplier_id)
            messagebox.showinfo("Success", "Medicine updated.")
            self.load_medicine_table(self.meds_search.get())
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update: {e}")

    def _delete_medicine(self):
        focus = self.meds_tree.focus()
        if not focus:
            messagebox.showerror("Error", "Select a medicine to delete.")
            return
        med_id = int(self.meds_tree.item(focus, "values")[0])
        if messagebox.askyesno("Confirm", "Delete this medicine?"):
            database.delete_medicine(med_id)
            self.load_medicine_table(self.meds_search.get())

    def load_medicine_table(self, term: str = ""):
        rows = database.search_medicines(term) if (term or term == "") else database.get_all_medicines()
        tree = getattr(self, "meds_tree", None)
        if not isinstance(tree, ttk.Treeview) or not tree.winfo_exists():
            return

        # Correctly configure the tag directly on the Treeview widget instance
        tree.tag_configure("expiring", foreground="red")

        for r in tree.get_children():
            tree.delete(r)

        today = datetime.now().date()
        for med in (rows or []):
            med_id, company, generic, mtype, expiry, qty, reorder, purchase, selling, supplier = med
            tags = ()
            try:
                expiry_date = datetime.strptime(expiry, "%Y-%m-%d").date()
                # Check if expiry is within 60 days
                if expiry_date < today + timedelta(days=60):
                    tags = ('expiring',)
            except ValueError:
                pass # Ignore if expiry date is invalid

            tree.insert("", "end", values=med, tags=tags)


    def export_medicines_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path: return
        database.export_medicines_to_csv(path)
        messagebox.showinfo("Export", f"Exported medicines to {path}")

    def import_medicines_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path: return
        inserted, updated = database.import_medicines_from_csv(path)
        messagebox.showinfo("Import", f"Inserted: {inserted}, Updated: {updated}")
        self.load_medicine_table(self.meds_search.get() if hasattr(self, "meds_search") else "")

    # ---------- Sales ----------
    def show_sales(self):
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text="Sales", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        form = tk.Frame(frame, bg=BG_CARD, bd=1, relief="solid", highlightbackground=BORDER, highlightthickness=1, pady=12, padx=12)
        form.pack(fill="x", pady=10)

        tk.Label(form, text="Company/Generic:", bg=BG_CARD, fg=FG_MUTED).grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.sale_name = ttk.Entry(form, width=30); self.sale_name.grid(row=0, column=1, padx=6, pady=6)
        
        # Autocomplete functionality
        self.autocomplete_listbox = None
        self.sale_name.bind("<KeyRelease>", self._show_autocomplete)
        self.root.bind("<Button-1>", self._hide_autocomplete, add=True)

        tk.Label(form, text="Quantity:", bg=BG_CARD, fg=FG_MUTED).grid(row=1, column=0, sticky="w", padx=6, pady=6)
        self.sale_qty = ttk.Entry(form, width=10); self.sale_qty.grid(row=1, column=1, sticky="w", padx=6, pady=6)

        self.return_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(form, text="Return / Refund", variable=self.return_var).grid(row=1, column=2, padx=6)

        tk.Label(form, text="Discount (%)", bg=BG_CARD, fg=FG_MUTED).grid(row=2, column=0, sticky="w", padx=6, pady=6)
        self.sale_discount = ttk.Entry(form, width=10); self.sale_discount.grid(row=2, column=1, sticky="w", padx=6, pady=6)

        tk.Label(form, text="Tax (%)", bg=BG_CARD, fg=FG_MUTED).grid(row=3, column=0, sticky="w", padx=6, pady=6)
        self.sale_tax = ttk.Entry(form, width=10); self.sale_tax.grid(row=3, column=1, sticky="w", padx=6, pady=6)

        ttk.Button(form, text="Process", style="TButton", command=self._process_sale).grid(row=4, column=0, columnspan=3, pady=10, ipadx=8)
        # Add Print button
        ttk.Button(form, text="Print Last Bill", style="TButton", command=self._print_last_bill).grid(row=4, column=2, columnspan=1, pady=10, ipadx=8, padx=(0, 10))

        cols = ("ID", "Medicine", "Qty", "Net", "Profit", "Date", "Type")
        self.sales_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.sales_tree.heading(c, text=c, anchor=tk.CENTER)
            if c in ("ID", "Qty", "Type"):
                self.sales_tree.column(c, width=70, anchor=tk.CENTER)
            elif c in ("Net", "Profit"):
                self.sales_tree.column(c, width=90, anchor=tk.E)
            else: # "Medicine" and "Date"
                self.sales_tree.column(c, width=110, anchor=tk.CENTER)
        self.sales_tree.pack(fill="both", expand=True, pady=10)
        self.load_sales_table()

    def _show_autocomplete(self, event):
        self._hide_autocomplete()
        search_term = self.sale_name.get()
        if not search_term: return

        matches = database.search_medicine_names(search_term)
        if not matches: return

        x, y, _, _ = self.sale_name.bbox("insert")
        x += self.sale_name.winfo_rootx()
        y += self.sale_name.winfo_rooty() + self.sale_name.winfo_height()

        self.autocomplete_listbox = tk.Toplevel(self.root)
        self.autocomplete_listbox.overrideredirect(True)
        self.autocomplete_listbox.geometry(f"+{x}+{y}")
        self.autocomplete_listbox.attributes("-topmost", True)
        
        lb = tk.Listbox(self.autocomplete_listbox, width=self.sale_name.winfo_width())
        lb.pack(fill="both", expand=True)
        lb.bind("<<ListboxSelect>>", self._select_from_autocomplete)
        
        for item in matches:
            lb.insert(tk.END, item)

    def _hide_autocomplete(self, event=None):
        if self.autocomplete_listbox and self.autocomplete_listbox.winfo_exists():
            self.autocomplete_listbox.destroy()
            self.autocomplete_listbox = None

    def _select_from_autocomplete(self, event):
        selection = event.widget.curselection()
        if not selection: return
        value = event.widget.get(selection[0])
        self.sale_name.delete(0, tk.END)
        self.sale_name.insert(0, value)
        self._hide_autocomplete()
        
    def _process_sale(self):
        try:
            name = (self.sale_name.get() or "").strip()
            qty = int(self.sale_qty.get() or 0)
            if not name or qty <= 0:
                messagebox.showerror("Error", "Enter name and valid quantity."); return

            med = database.get_medicine_for_sale_by_name(name)
            if not med:
                messagebox.showerror("Error", "Medicine not found."); return

            med_id, company, generic, mtype, expiry, current_qty, purchase_price, selling_price, reorder_point = med
            is_refund = bool(self.return_var.get())
            if not is_refund and qty > current_qty:
                messagebox.showerror("Error", f"Not enough stock. Available: {current_qty}"); return

            line_total = Decimal(str(selling_price)) * Decimal(qty) * (Decimal("-1") if is_refund else Decimal("1"))
            discount_pct = Decimal(self.sale_discount.get() or "0")
            discount_amt = (line_total * discount_pct / Decimal("100")).quantize(Decimal("0.01"), ROUND_HALF_UP)
            tax_pct = Decimal(self.sale_tax.get() or "0")
            tax_amt = ((line_total - discount_amt) * tax_pct / Decimal("100")).quantize(Decimal("0.01"), ROUND_HALF_UP)
            net_total = (line_total - discount_amt + tax_amt).quantize(Decimal("0.01"), ROUND_HALF_UP)

            # Update stock
            database.update_medicine_quantity(med_id, qty if is_refund else -qty)

            sale_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            sale_type = "return" if is_refund else "sale"
            subtotal = float(line_total)
            profit = float((Decimal(str(selling_price)) - Decimal(str(purchase_price))) * Decimal(qty) * (Decimal("-1") if is_refund else Decimal("1")))

            sale_id = database.record_sale(
                med_id, (-qty if is_refund else qty), float(subtotal),
                float(discount_pct), float(discount_amt), float(tax_pct), float(tax_amt),
                float(net_total), profit, sale_date, sale_type
            )
            
            # The bill is generated here, but we will not show the print prompt
            med_display = f"{company} ({generic})"
            _safe_generate_bill(sale_id, med_display, "N/A", qty, float(selling_price), float(subtotal),
                                float(discount_pct), float(discount_amt), float(tax_pct), float(tax_amt),
                                float(net_total), sale_date)
            
            messagebox.showinfo("Success", f"{'Return' if is_refund else 'Sale'} processed.", parent=self.root)

            self.load_sales_table()
            # only use meds_search if it exists and is alive
            if hasattr(self, "meds_search") and self.meds_search.winfo_exists():
                self.load_medicine_table(self.meds_search.get())
            else:
                self.load_medicine_table("")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to process sale: {e}")

    def load_sales_table(self):
        tree = getattr(self, "sales_tree", None)
        if not isinstance(tree, ttk.Treeview) or not tree.winfo_exists():
            return
        for r in tree.get_children():
            tree.delete(r)
        for sale in (database.get_all_sales() or []):
            tree.insert("", "end", values=sale)

    # ---------- Sales Report ----------
    def show_sales_report(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
            
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text="Sales Report", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        cols = ("Date", "Total Sales", "Transactions")
        self.report_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.report_tree.heading(c, text=c, anchor=tk.CENTER)
            self.report_tree.column(c, width=180 if c == "Date" else 140)
        self.report_tree.pack(fill="both", expand=True, pady=10)

        self._load_sales_report()

        btns = tk.Frame(frame, bg=BG_APP); btns.pack(anchor="e", pady=6)
        ttk.Button(btns, text="Export CSV", command=self._export_sales_report).pack(side="right")

    def _load_sales_report(self):
        tree = getattr(self, "report_tree", None)
        if not isinstance(tree, ttk.Treeview) or not tree.winfo_exists(): return
        for r in tree.get_children(): tree.delete(r)

        # Use DB helper if available; else simple daily grouping
        rows = database.get_sales_report()
        # rows returns list[(date, sum)] -> we add transactions count from get_all_sales
        from collections import Counter
        counts = Counter([str(s[-2])[:10] for s in database.get_all_sales()])
        rows_full = [(d, float(total), counts.get(d, 0)) for d, total in rows]
        for row in rows_full:
            tree.insert("", "end", values=row)

    def _export_sales_report(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path: return
        try:
            import csv
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Date", "Total Sales", "Transactions"])
                for iid in self.report_tree.get_children():
                    writer.writerow(self.report_tree.item(iid, "values"))
            messagebox.showinfo("Export", f"Report exported to {path}")
        except Exception as e:
                messagebox.showerror("Export", f"Failed to export: {e}")

    # ---------- Stock Insights ----------
    def show_trending(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
        self._simple_table_view("Trending Stock", database.get_trending_stock, ("Medicine", "Sold Qty"))

    def show_low_stock(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
        self._simple_table_view("Low Stock", database.get_low_stock, ("ID", "Medicine", "Qty", "Reorder Point"))

    def show_expiring(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
        self._simple_table_view("Expiring Soon", lambda: database.get_expiring_soon(days=60, details=True),
                                ("ID", "Medicine", "Expiry", "Days Left"))

    def _simple_table_view(self, title, fetch, columns):
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text=title, font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        for c in columns:
            tree.heading(c, text=c, anchor=tk.CENTER)
            tree.column(c, width=160, anchor=tk.CENTER)
        tree.pack(fill="both", expand=True, pady=10)
        for r in (fetch() or []):
            tree.insert("", "end", values=r)

    # ---------- Customers / Suppliers ----------
    def show_customers(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text="Customers", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        # Add form
        form = tk.Frame(frame, bg=BG_CARD, bd=1, relief="solid", highlightbackground=BORDER, highlightthickness=1, padx=12, pady=12)
        form.pack(fill="x", pady=10)

        self.cust_name = ttk.Entry(form, width=28); self.cust_phone = ttk.Entry(form, width=18)
        self.cust_addr = ttk.Entry(form, width=40)
        tk.Label(form, text="Name:", bg=BG_CARD, fg=FG_MUTED).grid(row=0, column=0, sticky="w"); self.cust_name.grid(row=0, column=1, padx=8, pady=4, sticky="w")
        tk.Label(form, text="Phone:", bg=BG_CARD, fg=FG_MUTED).grid(row=0, column=2, sticky="w"); self.cust_phone.grid(row=0, column=3, padx=8, pady=4, sticky="w")
        tk.Label(form, text="Address:", bg=BG_CARD, fg=FG_MUTED).grid(row=1, column=0, sticky="w"); self.cust_addr.grid(row=1, column=1, columnspan=3, padx=8, pady=4, sticky="we")

        def add_cust():
            cust_name = self.cust_name.get().strip()
            if not cust_name:
                messagebox.showerror("Error", "Customer name is required."); return
            try:
                database.add_customer(cust_name, self.cust_phone.get().strip(), self.cust_addr.get().strip())
                messagebox.showinfo("Customer", "Customer added.")
                self.show_customers()
            except Exception as e:
                messagebox.showerror("Error", f"Failed: {e}")

        def delete_cust():
            selected_item = tree.selection()
            if not selected_item:
                messagebox.showerror("Error", "Select a customer to delete.")
                return
            cust_id = tree.item(selected_item)["values"][0]
            if messagebox.askyesno("Confirm", "Are you sure you want to delete this customer?"):
                database.delete_customer(cust_id)
                messagebox.showinfo("Success", "Customer deleted.")
                self.show_customers()

        btn_frame = tk.Frame(form, bg=BG_CARD)
        btn_frame.grid(row=2, column=0, columnspan=4, pady=6)
        ttk.Button(btn_frame, text="Add Customer", command=add_cust).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Delete Selected", command=delete_cust).pack(side="left", padx=5)

        # Table
        cols = ("ID","Name","Phone","Address")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c, anchor=tk.CENTER);
            tree.column(c, width=160, anchor=tk.CENTER)

        tree.pack(fill="both", expand=True, pady=10)
        for r in (database.get_all_customers() or []):
            tree.insert("", "end", values=r)


    def show_suppliers(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text="Suppliers", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        # Simple add form
        form = tk.Frame(frame, bg=BG_CARD, bd=1, relief="solid", highlightbackground=BORDER, highlightthickness=1, padx=12, pady=12)
        form.pack(fill="x", pady=10)
        self.sup_name = ttk.Entry(form, width=28); self.sup_phone = ttk.Entry(form, width=18)
        self.sup_email = ttk.Entry(form, width=24); self.sup_addr = ttk.Entry(form, width=40)
        tk.Label(form, text="Name:", bg=BG_CARD, fg=FG_MUTED).grid(row=0, column=0, sticky="w"); self.sup_name.grid(row=0, column=1, padx=8, pady=4, sticky="w")
        tk.Label(form, text="Phone:", bg=BG_CARD, fg=FG_MUTED).grid(row=0, column=2, sticky="w"); self.sup_phone.grid(row=0, column=3, padx=8, pady=4, sticky="w")
        tk.Label(form, text="Email:", bg=BG_CARD, fg=FG_MUTED).grid(row=1, column=0, sticky="w"); self.sup_email.grid(row=1, column=1, padx=8, pady=4, sticky="w")
        tk.Label(form, text="Address:", bg=BG_CARD, fg=FG_MUTED).grid(row=1, column=2, sticky="w"); self.sup_addr.grid(row=1, column=3, padx=8, pady=4, sticky="w")

        def add_sup():
            sup_name = self.sup_name.get().strip()
            if not sup_name:
                messagebox.showerror("Error", "Supplier name is required."); return
            try:
                database.add_supplier(sup_name, self.sup_phone.get().strip(), self.sup_email.get().strip(), self.sup_addr.get().strip())
                messagebox.showinfo("Supplier", "Supplier added.")
                self.show_suppliers()
            except Exception as e:
                messagebox.showerror("Error", f"Failed: {e}")

        def delete_sup():
            selected_item = tree.selection()
            if not selected_item:
                messagebox.showerror("Error", "Select a supplier to delete.")
                return
            sup_id = tree.item(selected_item)["values"][0]
            if messagebox.askyesno("Confirm", "Are you sure you want to delete this supplier?"):
                database.delete_supplier(sup_id)
                messagebox.showinfo("Success", "Supplier deleted.")
                self.show_suppliers()

        btn_frame = tk.Frame(form, bg=BG_CARD)
        btn_frame.grid(row=2, column=0, columnspan=4, pady=6)
        ttk.Button(btn_frame, text="Add Supplier", command=add_sup).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Delete Selected", command=delete_sup).pack(side="left", padx=5)

        cols = ("ID","Name","Phone","Email","Address")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c, anchor=tk.CENTER);
            tree.column(c, width=150, anchor=tk.CENTER)

        tree.pack(fill="both", expand=True, pady=10)
        for r in database.get_all_suppliers():
            tree.insert("", "end", values=r)

    def _list_table_generic(self, title, fetch, columns):
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text=title, font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        for c in columns:
            tree.heading(c, text=c, anchor=tk.CENTER)
            tree.column(c, width=160, anchor=tk.CENTER)
        tree.pack(fill="both", expand=True, pady=10)
        for r in (fetch() or []):
            tree.insert("", "end", values=r)
            
    # ---------- User Management ----------
    def show_users(self):
        if self.user_role != "admin":
            messagebox.showerror("Permission Denied", "You do not have permission to access this page.")
            return
            
        self.clear_content()
        frame = tk.Frame(self.content, bg=BG_APP); frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(frame, text="User Management", font=("Segoe UI", 16, "bold"), bg=BG_APP, fg=FG_TEXT).pack(anchor="w")

        btn_frame = tk.Frame(frame, bg=BG_APP)
        btn_frame.pack(anchor="e", pady=10)
        ttk.Button(btn_frame, text="Add User", command=self._add_user).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Delete Selected User", command=self._delete_user).pack(side="left", padx=5)
        
        cols = ("ID", "Username", "Role")
        self.users_tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            self.users_tree.heading(c, text=c, anchor=tk.CENTER)
            self.users_tree.column(c, width=120, anchor=tk.CENTER)
        self.users_tree.pack(fill="both", expand=True, pady=10)
        self.load_users_table()

    def load_users_table(self):
        tree = getattr(self, "users_tree", None)
        if not isinstance(tree, ttk.Treeview) or not tree.winfo_exists():
            return
        for r in tree.get_children():
            tree.delete(r)
        for user in (database.get_all_users() or []):
            tree.insert("", "end", values=user)
    
    def _delete_user(self):
        focus = self.users_tree.focus()
        if not focus:
            messagebox.showerror("Error", "Select a user to delete.")
            return
        user_id, username, _ = self.users_tree.item(focus, "values")
        
        if username == "admin":
            messagebox.showerror("Error", "You cannot delete the 'admin' user.")
            return
            
        if messagebox.askyesno("Confirm", f"Are you sure you want to delete user '{username}'?"):
            database.delete_user(user_id)
            messagebox.showinfo("Success", "User deleted successfully.")
            self.load_users_table()

__all__ = ["login_window", "PharmacyGUI"]