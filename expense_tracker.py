import csv
import os
import json
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
# Import PIL/Pillow for robust PNG handling in tkinter
from PIL import Image, ImageTk

# ---------------- CONFIG ----------------
CSV_FILE = "expenses.csv"
FIELDNAMES = ["ID", "Date", "Category", "Amount", "Notes", "RecurringID"]
CATEGORIES_FILE = "categories.json"
BUDGETS_FILE = "budgets.json"
RECURRING_FILE = "recurring.json"
REPORTS_FOLDER = "reports"

DEFAULT_CATEGORIES = ["Food", "Travel", "Shopping", "Bills", "Entertainment", "Others"]
FREQ_MAP = {"daily": 1, "weekly": 7, "monthly": 30}

# ---------------- Storage/Init ----------------
def initialize_files():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
    if not os.path.exists(CATEGORIES_FILE):
        with open(CATEGORIES_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CATEGORIES, f, ensure_ascii=False, indent=2)
    if not os.path.exists(BUDGETS_FILE):
        with open(BUDGETS_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=2)
    if not os.path.exists(RECURRING_FILE):
        with open(RECURRING_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=2)
    os.makedirs(REPORTS_FOLDER, exist_ok=True)

def read_all():
    initialize_files()
    with open(CSV_FILE, "r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def clean_row(row):
    return {k: (row.get(k, "") if row.get(k, "") is not None else "") for k in FIELDNAMES}

def get_next_id():
    initialize_files()
    rows = read_all()
    ids = []
    for r in rows:
        try:
            ids.append(int(r.get("ID", 0)))
        except Exception:
            continue
    return max(ids, default=0) + 1

# ---------------- Categories / Budgets ----------------
def load_categories():
    initialize_files()
    with open(CATEGORIES_FILE, "r", encoding="utf-8") as f:
        try:
            cats = json.load(f)
            if not isinstance(cats, list):
                raise ValueError
            return cats
        except Exception:
            return DEFAULT_CATEGORIES[:]

def save_categories(categories):
    with open(CATEGORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(categories, f, ensure_ascii=False, indent=2)

def load_budgets():
    initialize_files()
    with open(BUDGETS_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except:
            return {}

def save_budgets(budgets):
    with open(BUDGETS_FILE, "w", encoding="utf-8") as f:
        json.dump(budgets, f, ensure_ascii=False, indent=2)

# ---------------- Recurring ----------------
def load_recurring():
    initialize_files()
    with open(RECURRING_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except:
            return {}

def save_recurring(rec):
    with open(RECURRING_FILE, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=2)

def process_recurring():
    recs = load_recurring()
    rows = read_all()
    today = datetime.now().date()
    changed = False
    for rec_id, info in recs.items():
        try:
            next_dt = datetime.strptime(info.get("next_date"), "%Y-%m-%d").date()
        except Exception:
            continue
        freq = info.get("freq", "monthly")
        step = FREQ_MAP.get(freq, 30)
        while next_dt <= today:
            rec = {
                "ID": str(get_next_id()),
                "Date": next_dt.strftime("%Y-%m-%d"),
                "Category": info.get("category", "Others"),
                "Amount": f"{float(info.get('amount',0)):.2f}",
                "Notes": info.get("notes","") + " (Recurring)",
                "RecurringID": rec_id
            }
            rows.append(clean_row(rec))
            next_dt = next_dt + timedelta(days=step)
            changed = True
        recs[rec_id]["next_date"] = next_dt.strftime("%Y-%m-%d")
    if changed:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        save_recurring(recs)

# ---------------- Auto-category ----------------
AUTO_MAP = {
    "travel": ["bus", "train", "uber", "ola", "taxi", "metro", "flight", "ticket", "travel"],
    "food": ["pizza", "food", "lunch", "dinner", "breakfast", "snack", "coffee", "tea", "restaurant"],
    "shopping": ["shopping", "amazon", "flipkart", "dress", "shirt", "shoe", "mall", "shop"],
    "bills": ["bill", "electricity", "water", "internet", "phone", "rent"]
}
def auto_category_from_notes(notes: str):
    s = (notes or "").lower()
    for cat, keywords in AUTO_MAP.items():
        for kw in keywords:
            if kw in s:
                mapping = {"travel":"Travel","food":"Food","shopping":"Shopping","bills":"Bills"}
                return mapping.get(cat, "Others")
    return "Others"

# ---------------- AI Suggestions ----------------
def ai_spending_suggestions(month=None, year=None):
    rows = read_all()
    if not rows:
        return ["No data available for suggestions."]
    now = datetime.now()
    if month is None:
        month = now.month
    if year is None:
        year = now.year
    totals = {}
    monthly_total = 0.0
    for r in rows:
        try:
            d = datetime.strptime(r.get("Date", ""), "%Y-%m-%d")
        except Exception:
            continue
        if d.month == month and d.year == year:
            amt = float(r.get("Amount", 0) or 0)
            cat = r.get("Category", "Others")
            totals[cat] = totals.get(cat, 0) + amt
            monthly_total += amt
    suggestions = []
    if monthly_total == 0:
        return ["No expenses recorded this month to analyze."]
    sorted_cats = sorted(totals.items(), key=lambda x: x[1], reverse=True)
    top_cat, top_amt = sorted_cats[0]
    suggestions.append(f"Total spending this month: ₹{monthly_total:.2f}. Top category: {top_cat} (₹{top_amt:.2f}).")
    if top_amt / monthly_total > 0.40:
        suggestions.append(f"Consider reducing {top_cat} expenses — it makes up {top_amt / monthly_total:.0%} of your monthly spending.")
    for cat, amt in sorted_cats[:3]:
        if amt > 15000:
            suggestions.append(f"You spent ₹{amt:.2f} on {cat}. Check for recurring or high-ticket items.")
        elif amt > 7000:
            suggestions.append(f"{cat} spending ₹{amt:.2f} — consider small cuts to save.")
    counts = {}
    for r in rows:
        try:
            d = datetime.strptime(r.get("Date", ""), "%Y-%m-%d")
        except Exception:
            continue
        if d.month == month and d.year == year:
            cat = r.get("Category", "Others")
            counts[cat] = counts.get(cat, 0) + 1
    for cat, cnt in counts.items():
        if cnt >= 6 and totals.get(cat,0) < 1200:
            suggestions.append(f"Many small {cat} transactions ({cnt}). Try batching purchases.")
    if not suggestions:
        suggestions.append("No specific suggestions — good job! Keep tracking consistently.")
    return suggestions

# ---------------- Charts & Exports ----------------
def generate_charts(save_folder=REPORTS_FOLDER):
    os.makedirs(save_folder, exist_ok=True)
    rows = read_all()
    if not rows:
        return None, None
    df = pd.DataFrame(rows)
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce").fillna(0.0)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    cat_totals = df.groupby("Category")["Amount"].sum().to_dict()
    if len(cat_totals) == 0:
        return None, None

    # BAR CHART 
    bar_path = os.path.join(save_folder, "bar_category.png")
    fig_bar, ax_bar = plt.subplots(figsize=(7,4))
    series = pd.Series(cat_totals).sort_values(ascending=False)
    ax_bar.bar(series.index, series.values)
    ax_bar.set_title("Spending by Category")
    ax_bar.set_ylabel("Amount (₹)")
    plt.xticks(rotation=30, ha='right')
    plt.tight_layout()
    fig_bar.savefig(bar_path)
    plt.close(fig_bar)

    # PIE CHART (Ensures perfect circle and proper padding for saving)
    pie_path = os.path.join(save_folder, "pie_category.png")
    fig_pie, ax_pie = plt.subplots(figsize=(7,7))
    series = pd.Series(cat_totals).sort_values(ascending=False)
    ax_pie.pie(series.values, labels=series.index, autopct="%1.1f%%", startangle=90)
    ax_pie.set_title("Category Share", pad=20)
    # CRITICAL: Ensures the pie is a circle, not an oval
    ax_pie.set_aspect('equal', adjustable='box')   
    plt.tight_layout(pad=3.0)
    # CRITICAL: Adjusts subplots to prevent cropping of labels
    plt.subplots_adjust(top=0.92, bottom=0.05)
    fig_pie.savefig(pie_path)
    plt.close(fig_pie)

    return bar_path, pie_path

def export_excel_styled(file_path="expenses.xlsx"):
    try:
        df = pd.read_csv(CSV_FILE)
        df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce").fillna(0.0)
        with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Expenses")
            workbook = writer.book
            sheet = writer.sheets["Expenses"]
            column_widths = {"A": 6, "B": 14, "C": 18, "D": 12, "E": 30, "F": 12}
            for col, width in column_widths.items():
                sheet.column_dimensions[col].width = width
        return True, None
    except Exception as e:
        return False, str(e)

def generate_pdf_report(file_path="monthly_report.pdf", charts_folder=REPORTS_FOLDER):
    rows = read_all()
    if not rows:
        return False, "No data to generate report."
    bar, pie = generate_charts(save_folder=charts_folder)
    df = pd.DataFrame(rows)
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce").fillna(0.0)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    category_totals = df.groupby("Category")["Amount"].sum().to_dict()
    top3 = df.sort_values("Amount", ascending=False).head(3)
    suggestions = ai_spending_suggestions()
    c = canvas.Canvas(file_path, pagesize=A4)
    width, height = A4
    margin = 40
    y = height - margin
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, y, "Monthly Expense Report")
    y -= 20
    c.setFont("Helvetica", 9)
    c.drawString(margin, y, f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    y -= 20
    if bar and os.path.exists(bar):
        try:
            img = ImageReader(bar)
            c.drawImage(img, margin, y-180, width=260, height=160, preserveAspectRatio=True)
        except Exception:
            pass
    if pie and os.path.exists(pie):
        try:
            img2 = ImageReader(pie)
            c.drawImage(img2, margin+280, y-180, width=260, height=160, preserveAspectRatio=True)
        except Exception:
            pass
    y -= 200
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Category Totals:")
    y -= 16
    c.setFont("Helvetica", 10)
    for cat, amt in category_totals.items():
        c.drawString(margin, y, f"- {cat}: ₹{amt:.2f}")
        y -= 14
        if y < 120:
            c.showPage()
            y = height - margin
    y -= 8
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "Top 3 Single Expenses:")
    y -= 16
    c.setFont("Helvetica", 10)
    for _, row in top3.iterrows():
        c.drawString(margin, y, f"- {row.get('Date','')} | {row.get('Category','')} | ₹{row.get('Amount',0):.2f} | {row.get('Notes','')}")
        y -= 12
        if y < 120:
            c.showPage()
            y = height - margin
    y -= 8
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margin, y, "AI Suggestions:")
    y -= 16
    c.setFont("Helvetica", 10)
    for s in suggestions:
        c.drawString(margin, y, f"- {s}")
        y -= 12
        if y < 100:
            c.showPage()
            y = height - margin
    c.save()
    return True, None

# ---------------- GUI functions ----------------
def add_expense(dialog_owner, preset_category=None):
    try:
        cats = load_categories()
        use_auto = messagebox.askyesno("Auto Category", "Use automatic category detection from notes?")
        if use_auto:
            notes = simpledialog.askstring("Notes", "Enter notes/description (used to auto-detect category):", parent=dialog_owner) or ""
            category = auto_category_from_notes(notes)
        else:
            cat_win = tk.Toplevel(dialog_owner)
            cat_win.title("Choose Category")
            ttk.Label(cat_win, text="Choose category:").pack(padx=10, pady=6)
            cat_var = tk.StringVar(value=preset_category or (cats[0] if cats else "Others"))
            for c in cats:
                ttk.Radiobutton(cat_win, text=c, value=c, variable=cat_var).pack(anchor="w", padx=12)
            def confirm_cat():
                cat_win.destroy()
            ttk.Button(cat_win, text="OK", command=confirm_cat).pack(pady=8)
            dialog_owner.wait_window(cat_win)
            category = cat_var.get()
            notes = simpledialog.askstring("Notes", "Enter notes/description (optional):", parent=dialog_owner) or ""
        amount_str = simpledialog.askstring("Amount", "Enter amount (numeric):", parent=dialog_owner)
        if amount_str is None or amount_str.strip() == "":
            messagebox.showerror("Input Error", "Amount is required.")
            return
        try:
            amount = float(amount_str)
        except Exception:
            messagebox.showerror("Input Error", "Invalid amount value.")
            return
        is_rec = messagebox.askyesno("Recurring", "Is this a recurring expense?")
        recurring_id = ""
        if is_rec:
            freq = simpledialog.askstring("Frequency", "Enter frequency: daily / weekly / monthly", initialvalue="monthly", parent=dialog_owner) or "monthly"
            start_date = simpledialog.askstring("Start Date", "Enter start date (YYYY-MM-DD) or leave blank for today:", parent=dialog_owner) or ""
            if start_date.strip() == "":
                start_date = datetime.now().strftime("%Y-%m-%d")
            recs = load_recurring()
            rid = f"rec{int(datetime.now().timestamp())}"
            recs[rid] = {
                "category": category,
                "amount": float(amount),
                "notes": notes,
                "freq": freq if freq in FREQ_MAP else "monthly",
                "next_date": start_date
            }
            save_recurring(recs)
            recurring_id = rid
        date_str = datetime.now().strftime("%Y-%m-%d")
        rec = {
            "ID": str(get_next_id()),
            "Date": date_str,
            "Category": category,
            "Amount": f"{amount:.2f}",
            "Notes": notes,
            "RecurringID": recurring_id
        }
        rec = clean_row(rec)
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writerow(rec)
        budgets = load_budgets()
        if category in budgets:
            bud = float(budgets[category])
            rows = read_all()
            m_total = 0.0
            now = datetime.now()
            for r in rows:
                try:
                    d = datetime.strptime(r.get("Date", ""), "%Y-%m-%d")
                except:
                    continue
                if d.month == now.month and d.year == now.year and r.get("Category") == category:
                    m_total += float(r.get("Amount", 0) or 0)
            if m_total > bud:
                messagebox.showwarning("Budget Exceeded", f"Category '{category}' budget exceeded: ₹{m_total:.2f} > ₹{bud:.2f}")
            elif m_total > 0.8 * bud:
                messagebox.showinfo("Budget Warning", f"You're at {m_total:.2f} / ₹{bud:.2f} ({(m_total/bud):.0%}) for {category}.")
        messagebox.showinfo("Success", "Expense added successfully.")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to add expense: {e}")

def view_expenses(parent):
    rows = read_all()
    view_win = tk.Toplevel(parent)
    view_win.title("All Expenses")
    cols = FIELDNAMES.copy()
    tree = ttk.Treeview(view_win, columns=cols, show="headings", height=18)
    for c in cols:
        tree.heading(c, text=c)
        tree.column(c, width=110 if c!="Notes" else 220, anchor="w")
    vsb = ttk.Scrollbar(view_win, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    view_win.grid_rowconfigure(0, weight=1)
    view_win.grid_columnconfigure(0, weight=1)
    for r in rows:
        vals = [r.get(f, "") for f in FIELDNAMES]
        tree.insert("", "end", values=vals)
    btn_frame = ttk.Frame(view_win)
    btn_frame.grid(row=1, column=0, columnspan=2, pady=8)
    def delete_selected():
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Delete", "Please select a row to delete.")
            return
        item = tree.item(sel[0])
        id_to_delete = item["values"][0]
        confirm = messagebox.askyesno("Confirm", f"Delete ID {id_to_delete}?")
        if confirm:
            delete_by_id(id_to_delete)
            view_win.destroy()
            messagebox.showinfo("Deleted", "Record deleted. Re-open view to refresh.")
    ttk.Button(btn_frame, text="Delete Selected", command=delete_selected).pack(side="left", padx=6)
    def edit_selected():
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Edit", "Please select a row to edit.")
            return
        item = tree.item(sel[0])
        values = item["values"]
        idv = values[0]
        new_amount = simpledialog.askstring("Edit Amount", "Enter new amount:", parent=view_win, initialvalue=values[3])
        new_notes = simpledialog.askstring("Edit Notes", "Enter new notes:", parent=view_win, initialvalue=values[4])
        new_cat = simpledialog.askstring("Edit Category", "Enter new category:", parent=view_win, initialvalue=values[2])
        if new_amount is None and new_notes is None and new_cat is None:
            return
        rows = read_all()
        for r in rows:
            if r.get("ID") == str(idv):
                if new_amount:
                    try:
                        r["Amount"] = f"{float(new_amount):.2f}"
                    except:
                        pass
                if new_notes is not None:
                    r["Notes"] = new_notes
                if new_cat:
                    r["Category"] = new_cat
                break
        rows = [clean_row(r) for r in rows]
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        view_win.destroy()
        messagebox.showinfo("Updated", "Record updated. Re-open view to refresh.")
    ttk.Button(btn_frame, text="Edit Selected", command=edit_selected).pack(side="left", padx=6)

def delete_by_id(delete_id):
    rows = read_all()
    new_rows = [r for r in rows if r.get("ID") != str(delete_id)]
    new_rows = [clean_row(r) for r in new_rows]
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(new_rows)

def export_excel_gui():
    ok, err = export_excel_styled("expenses.xlsx")
    if ok:
        messagebox.showinfo("Excel Export", "expenses.xlsx created successfully.")
        if messagebox.askyesno("Open Excel?", "Open the generated Excel file?"):
            try:
                os.startfile("expenses.xlsx")
            except Exception:
                messagebox.showinfo("Open file", "Open expenses.xlsx manually from folder.")
    else:
        messagebox.showerror("Export Error", f"Failed to export Excel: {err}")

def generate_pdf_gui():
    ok, err = generate_pdf_report("monthly_report.pdf", charts_folder=REPORTS_FOLDER)
    if ok:
        messagebox.showinfo("PDF Report", "monthly_report.pdf created successfully.")
        if messagebox.askyesno("Open PDF?", "Open the generated PDF file?"):
            try:
                os.startfile("monthly_report.pdf")
            except Exception:
                messagebox.showinfo("Open file", "Open monthly_report.pdf manually from folder.")
    else:
        messagebox.showerror("PDF Error", f"Failed to create PDF: {err}")

def show_suggestions_gui(parent):
    suggestions = ai_spending_suggestions()
    text = "\n".join(f"- {s}" for s in suggestions)
    sug_win = tk.Toplevel(parent)
    sug_win.title("AI Suggestions")
    txt = tk.Text(sug_win, wrap="word", width=90, height=16)
    txt.insert("1.0", text)
    txt.config(state="disabled")
    txt.pack(padx=8, pady=8)

# ---------------- Individual Chart Display Functions (NEW) ----------------

# Helper function to display a single chart image
def display_single_chart(parent, chart_path, chart_title):
    # Ensure charts are generated if they haven't been already
    generate_charts(save_folder=REPORTS_FOLDER) 
    
    if not chart_path or not os.path.exists(chart_path):
        messagebox.showinfo("Chart", f"No data or file found for {chart_title}.")
        return

    charts_win = tk.Toplevel(parent)
    charts_win.title(chart_title)
    
    # CRITICAL: Store image reference to prevent garbage collection
    charts_win.img = None 
    
    try:
        # Use PIL to load the PNG image robustly
        pil_img = Image.open(chart_path)
        charts_win.img = ImageTk.PhotoImage(pil_img) # Store reference
        lbl = ttk.Label(charts_win, image=charts_win.img)
        lbl.pack(padx=10, pady=10)
            
    except Exception as e:
        charts_win.destroy()
        messagebox.showerror("Display Error", f"Could not display {chart_title} inside app: {e}")

def show_pie_chart_gui(parent):
    # Generates both, but we only need the pie_path
    bar_path, pie_path = generate_charts(save_folder=REPORTS_FOLDER) 
    display_single_chart(parent, pie_path, "Category Share (Pie Chart)")

def show_bar_chart_gui(parent):
    # Generates both, but we only need the bar_path
    bar_path, pie_path = generate_charts(save_folder=REPORTS_FOLDER) 
    display_single_chart(parent, bar_path, "Spending by Category (Bar Chart)")

# We keep the old show_charts_gui definition for dashboard/other uses if needed, 
# although the dashboard is now updated to call its own refresh/show logic.
def show_charts_gui(parent):
    # Full dual-chart display for internal use/fallback
    bar, pie = generate_charts(save_folder=REPORTS_FOLDER)
    if not bar and not pie:
        messagebox.showinfo("Charts", "No data to generate charts.")
        return
    charts_win = tk.Toplevel(parent)
    charts_win.title("Charts (Combined)")
    charts_win.img1 = None 
    charts_win.img2 = None
    try:
        if bar and os.path.exists(bar):
            pil_img1 = Image.open(bar)
            charts_win.img1 = ImageTk.PhotoImage(pil_img1)
            lbl1 = ttk.Label(charts_win, image=charts_win.img1)
            lbl1.pack(padx=6, pady=6)
        if pie and os.path.exists(pie):
            pil_img2 = Image.open(pie)
            charts_win.img2 = ImageTk.PhotoImage(pil_img2)
            lbl2 = ttk.Label(charts_win, image=charts_win.img2)
            lbl2.pack(padx=6, pady=6)
    except Exception as e:
        charts_win.destroy()
        messagebox.showerror("Display Error", f"Could not display charts: {e}")

# ---------------- Category & Budget GUI ----------------
def manage_categories(parent):
    cats = load_categories()
    win = tk.Toplevel(parent)
    win.title("Manage Categories")
    win.geometry("360x320")
    listbox = tk.Listbox(win)
    for c in cats:
        listbox.insert("end", c)
    listbox.pack(fill="both", expand=True, padx=8, pady=8)
    frm = ttk.Frame(win)
    frm.pack(fill="x", padx=8, pady=6)
    def add_cat():
        new = simpledialog.askstring("Add Category", "Enter category name:", parent=win)
        if new:
            if new in cats:
                messagebox.showwarning("Exists", "Category already exists.")
                return
            cats.append(new)
            save_categories(cats)
            listbox.insert("end", new)
    def remove_cat():
        sel = listbox.curselection()
        if not sel:
            messagebox.showwarning("Remove", "Select a category to remove.")
            return
        idx = sel[0]
        cat = listbox.get(idx)
        if messagebox.askyesno("Confirm", f"Remove category '{cat}'?"):
            cats.pop(idx)
            save_categories(cats)
            listbox.delete(idx)
    ttk.Button(frm, text="Add", command=add_cat).pack(side="left", padx=6)
    ttk.Button(frm, text="Remove", command=remove_cat).pack(side="left", padx=6)
    ttk.Button(frm, text="Close", command=win.destroy).pack(side="right", padx=6)

def set_budgets_gui(parent):
    budgets = load_budgets()
    cats = load_categories()
    win = tk.Toplevel(parent)
    win.title("Set Budgets per Category")
    frm = ttk.Frame(win, padding=8)
    frm.pack(fill="both", expand=True)
    entries = {}
    for i, c in enumerate(cats):
        ttk.Label(frm, text=c).grid(row=i, column=0, sticky="w", padx=4, pady=4)
        e = ttk.Entry(frm)
        e.grid(row=i, column=1, padx=4, pady=4)
        if c in budgets:
            e.insert(0, str(budgets[c]))
        entries[c] = e
    def save():
        nb = {}
        for c, ent in entries.items():
            v = ent.get().strip()
            if v == "":
                continue
            try:
                nb[c] = float(v)
            except:
                messagebox.showwarning("Invalid", f"Invalid budget for {c}. Skipping.")
        save_budgets(nb)
        messagebox.showinfo("Saved", "Budgets saved.")
        win.destroy()
    ttk.Button(win, text="Save Budgets", command=save).pack(pady=6)

# ---------------- Search / Filter ----------------
def search_filter_gui(parent):
    win = tk.Toplevel(parent)
    win.title("Search / Filter Expenses")
    win.geometry("760x480")
    frm = ttk.Frame(win, padding=8)
    frm.pack(fill="both", expand=True)
    ttk.Label(frm, text="Category (leave blank for all):").grid(row=0, column=0, sticky="w")
    cat_ent = ttk.Entry(frm); cat_ent.grid(row=0, column=1, sticky="w")
    ttk.Label(frm, text="From Date (YYYY-MM-DD):").grid(row=1, column=0, sticky="w")
    from_ent = ttk.Entry(frm); from_ent.grid(row=1, column=1, sticky="w")
    ttk.Label(frm, text="To Date (YYYY-MM-DD):").grid(row=2, column=0, sticky="w")
    to_ent = ttk.Entry(frm); to_ent.grid(row=2, column=1, sticky="w")
    ttk.Label(frm, text="Keyword in notes:").grid(row=3, column=0, sticky="w")
    kw_ent = ttk.Entry(frm); kw_ent.grid(row=3, column=1, sticky="w")
    cols = FIELDNAMES.copy()
    tree = ttk.Treeview(frm, columns=cols, show="headings", height=15)
    for c in cols:
        tree.heading(c, text=c)
        tree.column(c, width=110 if c!="Notes" else 260, anchor="w")
    tree.grid(row=5, column=0, columnspan=4, sticky="nsew", pady=8)
    frm.grid_rowconfigure(5, weight=1)
    frm.grid_columnconfigure(2, weight=1)
    def apply_filter():
        cat = cat_ent.get().strip()
        ffrom = from_ent.get().strip()
        tto = to_ent.get().strip()
        kw = kw_ent.get().strip().lower()
        rows = read_all()
        filtered = []
        for r in rows:
            try:
                rd = datetime.strptime(r.get("Date",""), "%Y-%m-%d").date()
            except:
                continue
            ok = True
            if cat and r.get("Category","").lower() != cat.lower():
                ok = False
            if ffrom:
                try:
                    d0 = datetime.strptime(ffrom, "%Y-%m-%d").date()
                    if rd < d0:
                        ok = False
                except:
                    pass
            if tto:
                try:
                    d1 = datetime.strptime(tto, "%Y-%m-%d").date()
                    if rd > d1:
                        ok = False
                except:
                    pass
            if kw and kw not in (r.get("Notes","").lower()):
                ok = False
            if ok:
                filtered.append(r)
        for i in tree.get_children():
            tree.delete(i)
        for r in filtered:
            tree.insert("", "end", values=[r.get(f,"") for f in FIELDNAMES])
    ttk.Button(frm, text="Apply Filter", command=apply_filter).grid(row=4, column=0, pady=6)
    ttk.Button(frm, text="Export Filtered to Excel", command=lambda: export_filtered_to_excel(tree)).grid(row=4, column=1, pady=6)

def export_filtered_to_excel(tree):
    rows = []
    for iid in tree.get_children():
        rows.append(tree.item(iid)["values"])
    if not rows:
        messagebox.showinfo("Export", "No rows to export.")
        return
    df = pd.DataFrame(rows, columns=FIELDNAMES)
    path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files","*.xlsx")])
    if not path:
        return
    try:
        df.to_excel(path, index=False)
        messagebox.showinfo("Exported", f"Saved to {path}")
    except Exception as e:
        messagebox.showerror("Export error", str(e))

# ---------------- Sample Data ----------------
def insert_sample_data():
    sample = [
        ("Food", 120.0, "Breakfast"),
        ("Food", 200.0, "Lunch"),
        ("Food", 150.0, "Snacks"),
        ("Food", 180.0, "Dinner"),
        ("Travel", 300.0, "Taxi ride"),
        ("Bills", 1200.0, "Electricity bill")
    ]
    for cat, amt, notes in sample:
        rec = {
            "ID": str(get_next_id()),
            "Date": datetime.now().strftime("%Y-%m-%d"),
            "Category": cat,
            "Amount": f"{amt:.2f}",
            "Notes": notes,
            "RecurringID": ""
        }
        with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writerow(clean_row(rec))
    messagebox.showinfo("Sample Data", "Inserted sample expenses (6 entries).")

# ---------------- Dashboard ----------------
def show_dashboard(parent):
    # we'll create UI and provide a refresh function that recalculates and repopulates breakdown
    win = tk.Toplevel(parent)
    win.title("Dashboard")
    win.geometry("700x480")
    frm = ttk.Frame(win, padding=10)
    frm.pack(fill="both", expand=True)

    title_lbl = ttk.Label(frm, text="", font=("Helvetica", 14, "bold"))
    title_lbl.pack(pady=6)
    total_lbl = ttk.Label(frm, text="", font=("Helvetica", 12))
    total_lbl.pack(pady=4)

    # breakdown area with scroll
    list_frame = ttk.Frame(frm)
    list_frame.pack(fill="both", expand=True, pady=6)
    canvas_inner = tk.Canvas(list_frame, height=300)
    scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=canvas_inner.yview)
    inner = ttk.Frame(canvas_inner)
    inner.bind("<Configure>", lambda e: canvas_inner.configure(scrollregion=canvas_inner.bbox("all")))
    canvas_inner.create_window((0,0), window=inner, anchor="nw")
    canvas_inner.configure(yscrollcommand=scrollbar.set)
    canvas_inner.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # helper to build breakdown UI
    def build_breakdown():
        # clear children
        for child in inner.winfo_children():
            child.destroy()
        # compute fresh data
        rows = read_all()
        df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=FIELDNAMES)
        df["Amount"] = pd.to_numeric(df.get("Amount", 0), errors="coerce").fillna(0.0)
        now = datetime.now()
        month_rows = df[df["Date"].str.startswith(now.strftime("%Y-%m"))] if not df.empty else df
        total = month_rows["Amount"].sum() if not month_rows.empty else 0.0
        cat_totals = month_rows.groupby("Category")["Amount"].sum().to_dict() if not month_rows.empty else {}
        budgets = load_budgets()

        title_lbl.config(text=f"Dashboard — {now.strftime('%B %Y')}")
        total_lbl.config(text=f"Total spent this month: ₹{total:.2f}")

        # populate breakdown
        row_idx = 0
        for cat, amt in sorted(cat_totals.items(), key=lambda x: -x[1]):
            lbl = ttk.Label(inner, text=f"{cat}: ₹{amt:.2f}", width=40)
            lbl.grid(row=row_idx, column=0, sticky="w", padx=6, pady=6)
            if cat in budgets:
                try:
                    bud = float(budgets[cat])
                    pct = min(1.0, amt / bud) if bud > 0 else 1.0
                except:
                    bud = 0.0
                    pct = 1.0
                pb = ttk.Progressbar(inner, orient="horizontal", length=280, mode="determinate")
                pb['value'] = pct * 100
                pb.grid(row=row_idx, column=1, sticky="w", padx=6)
                ttk.Label(inner, text=f"Budget: ₹{bud:.2f} ({(pct*100):.0f}%)").grid(row=row_idx+1, column=0, columnspan=2, sticky="w", padx=6)
                row_idx += 2
            else:
                ttk.Label(inner, text="No budget set").grid(row=row_idx, column=1, sticky="w", padx=6)
                row_idx += 1
        if not cat_totals:
            ttk.Label(inner, text="No expenses this month.").grid(row=0, column=0, padx=6, pady=6)

    # initial build
    build_breakdown()

    # Refresh: regenerate charts and rebuild breakdown
    def refresh_dashboard():
        generate_charts(save_folder=REPORTS_FOLDER)
        build_breakdown()
        messagebox.showinfo("Refreshed", "Charts regenerated and dashboard updated.")

    btn_frame = ttk.Frame(frm)
    btn_frame.pack(pady=8)
    ttk.Button(btn_frame, text="Refresh Charts & Dashboard", command=refresh_dashboard).pack(side="left", padx=6)
    # Changed to show combined charts using the original dual-chart logic
    ttk.Button(btn_frame, text="Open Combined Charts", command=lambda: show_charts_gui(win)).pack(side="left", padx=6)

# ---------------- Build Main GUI (Updated Buttons) ----------------
def build_main_gui():
    initialize_files()
    process_recurring()
    root = tk.Tk()
    root.title("Expense Tracker")
    root.geometry("900x560")

    # dark theme basics
    root.configure(bg="#2b2b2b")
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TLabel", background="#2b2b2b", foreground="#f1f1f1", font=("Helvetica", 12))
    style.configure("TButton", background="#444", foreground="#f1f1f1", font=("Helvetica", 11), padding=6)
    style.map("TButton", background=[("active", "#666")])
    style.configure("TFrame", background="#2b2b2b")

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)

    title = ttk.Label(frm, text="Expense Tracker ", font=("Helvetica", 18, "bold"))
    title.pack(pady=6)

    btn_frame = ttk.Frame(frm)
    btn_frame.pack(pady=8)

    ttk.Button(btn_frame, text="Add Expense", width=20, command=lambda: add_expense(root)).grid(row=0, column=0, padx=6, pady=6)
    ttk.Button(btn_frame, text="View Expenses", width=20, command=lambda: view_expenses(root)).grid(row=0, column=1, padx=6, pady=6)
    ttk.Button(btn_frame, text="Search / Filter", width=20, command=lambda: search_filter_gui(root)).grid(row=0, column=2, padx=6, pady=6)

    #  MODIFIED BUTTONS HERE: Separate buttons for Bar and Pie Charts
    ttk.Button(btn_frame, text="Show Bar Chart", width=20, command=lambda: show_bar_chart_gui(root)).grid(row=1, column=0, padx=6, pady=6)
    ttk.Button(btn_frame, text="Show Pie Chart", width=20, command=lambda: show_pie_chart_gui(root)).grid(row=1, column=1, padx=6, pady=6)
    
    ttk.Button(btn_frame, text="Export to Excel", width=20, command=export_excel_gui).grid(row=1, column=2, padx=6, pady=6)
    
    ttk.Button(btn_frame, text="Generate PDF Report", width=20, command=generate_pdf_gui).grid(row=2, column=0, padx=6, pady=6)
    ttk.Button(btn_frame, text="AI Suggestions", width=20, command=lambda: show_suggestions_gui(root)).grid(row=2, column=1, padx=6, pady=6)
    ttk.Button(btn_frame, text="Dashboard", width=20, command=lambda: show_dashboard(root)).grid(row=2, column=2, padx=6, pady=6)
    
    ttk.Button(btn_frame, text="Manage Categories", width=20, command=lambda: manage_categories(root)).grid(row=3, column=0, padx=6, pady=6)
    ttk.Button(btn_frame, text="Set Budgets", width=20, command=lambda: set_budgets_gui(root)).grid(row=3, column=1, padx=6, pady=6)
    ttk.Button(btn_frame, text="Insert Sample Data", width=20, command=insert_sample_data).grid(row=3, column=2, padx=6, pady=6)

    info = ttk.Label(frm, text="Notes: Categories and budgets persist in files.\nRecurring expenses are auto-inserted on app start.", wraplength=820)
    info.pack(pady=8)

    def on_close():
        if messagebox.askokcancel("Quit", "Exit the application?"):
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    return root

# ---------------- MAIN ----------------
if __name__ == "__main__":
    root = build_main_gui()
    root.mainloop()