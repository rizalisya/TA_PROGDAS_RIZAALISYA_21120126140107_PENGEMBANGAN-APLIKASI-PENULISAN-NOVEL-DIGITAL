"""
AUV​ERSE — Desktop Novel Writing App
Python Tkinter | Local JSON storage | No database / No internet required

Install:
    pip install pillow

Run:
    python auverse.py

Data disimpan di:
    Windows: %APPDATA%/Auverse/
    macOS:   ~/Library/Application Support/Auverse/
    Linux:   ~/.local/share/Auverse/

Struktur:
    auverse_data/
        users.json
        novels.json
        covers/
"""

import os
import json
import uuid
import shutil
import hashlib
import secrets
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

APP_NAME = "Auverse"
BG = "#F8F7F4"
PANEL = "#FFFFFF"
BEIGE = "#D4A373"
MOCHA = "#2B2D42"
BROWN = "#6C757D"
MUTED = "#7C9A92"
WHITE = "#E5E3DC"

if os.name == "nt":
    DATA_DIR = Path(os.getenv("APPDATA", Path.home())) / "Auverse"
elif os.sys.platform == "darwin":
    DATA_DIR = Path.home() / "Library" / "Application Support" / "Auverse"
else:
    DATA_DIR = Path.home() / ".local" / "share" / "Auverse"

COVER_DIR = DATA_DIR / "covers"
USERS_FILE = DATA_DIR / "users.json"
NOVELS_FILE = DATA_DIR / "novels.json"


def read_json(path, default):
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    temp.replace(path)


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        bytes.fromhex(salt), 200_000
    ).hex()
    return salt, digest


class AuverseApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auverse — Your Stories, Your Universe")
        self.root.geometry("1120x740")
        self.root.minsize(850, 600)
        self.root.configure(bg=BG)

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        COVER_DIR.mkdir(parents=True, exist_ok=True)
        if not USERS_FILE.exists():
            write_json(USERS_FILE, {})
        if not NOVELS_FILE.exists():
            write_json(NOVELS_FILE, [])

        self.users = read_json(USERS_FILE, {})
        self.novels = read_json(NOVELS_FILE, [])
        self.current_email = None
        self.current_novel_id = None
        self.current_chapter_id = None
        self.selected_cover = None
        self.cover_image_ref = None
        self._autosave_job = None
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.genre_var = tk.StringVar(value="All Genres")
        self.show_auth()

    # ---------- General UI ----------
    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def button(self, parent, text, command, primary=True, **kwargs):
        return tk.Button(
            parent, text=text, command=command,
            bg=BROWN if primary else BEIGE,
            fg=WHITE if primary else BROWN,
            activebackground=MOCHA, activeforeground=WHITE,
            relief="flat", bd=0, padx=15, pady=9,
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            **kwargs
        )

    def label(self, parent, text, size=11, color=BROWN,
              family="Segoe UI", bold=False, bg=BG, **kwargs):
        return tk.Label(
            parent, text=text, bg=bg, fg=color,
            font=(family, size, "bold" if bold else "normal"),
            **kwargs
        )

    def save_users(self):
        write_json(USERS_FILE, self.users)

    def save_novels(self):
        write_json(NOVELS_FILE, self.novels)

    def user_novels(self):
        return [n for n in self.novels
                if n.get("owner") == self.current_email]

    def get_novel(self):
        return next((n for n in self.novels
                     if n["id"] == self.current_novel_id
                     and n.get("owner") == self.current_email), None)
    

    # ---------- Login / Sign up ----------
    def show_auth(self):
        self.clear()
        wrap = tk.Frame(self.root, bg=BG)
        wrap.place(relx=.5, rely=.5, anchor="center", width=430)

        self.label(wrap, "Auverse", 36, BROWN, "Georgia", True).pack()
        self.label(wrap, "YOUR STORIES, YOUR UNIVERSE", 9, MUTED,
                   bold=True).pack(pady=(3, 24))

        card = tk.Frame(wrap, bg=PANEL, padx=30, pady=28,
                        highlightbackground=BEIGE, highlightthickness=1)
        card.pack(fill="x")
        self.label(card, "Welcome, Writer", 21, BROWN,
                   "Georgia", True, bg=PANEL).pack(anchor="w", pady=(0, 18))

        self.label(card, "Email", 10, bg=PANEL, bold=True).pack(anchor="w")
        self.email_entry = tk.Entry(card, font=("Segoe UI", 11),
                                    relief="solid", bd=1)
        self.email_entry.pack(fill="x", ipady=8, pady=(5, 13))

        self.label(card, "Password", 10, bg=PANEL, bold=True).pack(anchor="w")
        self.password_entry = tk.Entry(card, show="•", font=("Segoe UI", 11),
                                       relief="solid", bd=1)
        self.password_entry.pack(fill="x", ipady=8, pady=(5, 18))
        self.password_entry.bind("<Return>", lambda _e: self.login())

        self.button(card, "Log In", self.login).pack(fill="x", pady=4)
        self.button(card, "Create Account / Sign Up",
                    self.signup, primary=False).pack(fill="x", pady=4)

        self.label(wrap, "A quiet place for the stories only you can tell.",
                   10, MUTED, "Georgia").pack(pady=18)
        self.label(wrap, f"Local storage: {DATA_DIR}", 8, MUTED).pack()

    def login(self):
        email = self.email_entry.get().strip().lower()
        password = self.password_entry.get()
        if not email or not password:
            messagebox.showwarning("Data belum lengkap",
                                   "Masukkan email dan password.")
            return
        user = self.users.get(email)
        if not user:
            messagebox.showerror("Login gagal",
                                 "Akun tidak ditemukan. Silakan Sign Up.")
            return
        salt, expected = user["salt"], user["password_hash"]
        _, actual = hash_password(password, salt)
        if not secrets.compare_digest(actual, expected):
            messagebox.showerror("Login gagal", "Password tidak sesuai.")
            return
        self.current_email = email
        self.show_library()

    def signup(self):
        email = self.email_entry.get().strip().lower()
        password = self.password_entry.get()
        if not email or "@" not in email:
            messagebox.showwarning("Email tidak valid",
                                   "Masukkan alamat email yang valid.")
            return
        if len(password) < 6:
            messagebox.showwarning("Password terlalu pendek",
                                   "Password minimal 6 karakter.")
            return
        if email in self.users:
            messagebox.showerror("Akun sudah ada",
                                 "Email ini sudah terdaftar. Silakan login.")
            return
        salt, digest = hash_password(password)
        self.users[email] = {"salt": salt, "password_hash": digest}
        self.save_users()
        self.current_email = email
        self.show_library()
        messagebox.showinfo("Selamat datang",
                            "Akun Auverse berhasil dibuat di laptop ini.")

    def logout(self):
        self.cancel_autosave()
        self.write_current_chapter()
        self.current_email = None
        self.current_novel_id = None
        self.current_chapter_id = None
        self.show_auth()


    # ---------- Library ----------
    def show_library(self):
        self.clear()
        top = tk.Frame(self.root, bg=BG, padx=34, pady=22)
        top.pack(fill="x")
        self.label(top, "Auverse.", 28, BROWN, "Georgia", True).pack(side="left")
        self.button(top, "Log Out", self.logout, primary=False).pack(side="right")

        body = tk.Frame(self.root, bg=BG, padx=38, pady=10)
        body.pack(fill="both", expand=True)
        self.label(body, "My Library", 28, BROWN, "Georgia", True).pack(anchor="w")
        self.label(body, "Every story begins with a blank page.",
                   11, MUTED, "Georgia").pack(anchor="w", pady=(3, 20))

        bar = tk.Frame(body, bg=BG)
        bar.pack(fill="x", pady=(0, 15))
        self.count_label = self.label(bar, "", 11, BROWN, bold=True)
        self.count_label.pack(side="left")
        self.button(bar, "+ New Story", self.create_novel).pack(side="right")

        options = self.genre_options()
        if self.genre_var.get().casefold() not in [o.casefold() for o in options]:
            self.genre_var.set("All Genres")   # genre sudah tidak ada
        self.make_menu(bar, self.genre_var, options).pack(side="right", padx=(0, 8))
        self.library_area = tk.Frame(body, bg=BG)
        self.library_area.pack(fill="both", expand=True)
        self.render_library()
    def genre_of(self, novel):
        return (novel.get("genre") or "").strip() or "Novel"

    def genre_options(self):
        seen = {}
        for n in self.user_novels():
            g = self.genre_of(n)
            seen.setdefault(g.casefold(), g)   # "fantasy" dan "Fantasy" dianggap sama
        return ["All Genres"] + sorted(seen.values(), key=str.casefold)

    def make_menu(self, parent, var, options):
        menu = tk.OptionMenu(parent, var, *options,
                             command=lambda _v: self.render_library())
        menu.config(bg=BEIGE, fg=BROWN, activebackground=MOCHA,
                    activeforeground=WHITE, relief="flat", bd=0,
                    highlightthickness=0, font=("Segoe UI", 10, "bold"),
                    padx=10, pady=6, cursor="hand2")
        menu["menu"].config(bg=PANEL, fg=BROWN, font=("Segoe UI", 10))
        return menu

    def render_library(self):
        for w in self.library_area.winfo_children():
            w.destroy()

        all_novels = self.user_novels()
        genre = self.genre_var.get()

        if genre == "All Genres":
            novels = list(all_novels)
        else:
            novels = [n for n in all_novels
                      if self.genre_of(n).casefold() == genre.casefold()]

        novels.sort(key=lambda n: n.get("updated_at", ""), reverse=True)

        if len(novels) == len(all_novels):
            self.count_label.config(text=f"My Stories ({len(all_novels)})")
        else:
            self.count_label.config(
                text=f"My Stories ({len(novels)} of {len(all_novels)})")

        if not all_novels:
            empty = tk.Frame(self.library_area, bg=PANEL, padx=30, pady=45,
                             highlightbackground=BEIGE, highlightthickness=1)
            empty.pack(fill="x", pady=12)
            self.label(empty, "♧", 42, MOCHA, "Georgia", bg=PANEL).pack()
            self.label(empty, "Your library is empty", 20, BROWN,
                       "Georgia", True, bg=PANEL).pack(pady=5)
            self.label(empty, "Create your first story and give it a universe.",
                       10, MUTED, bg=PANEL).pack(pady=(0, 15))
            self.button(empty, "+ Create Your First Story",
                        self.create_novel).pack()
            return

        if not novels:
            self.label(self.library_area,
                       f"No stories in the genre \"{genre}\".",
                       11, MUTED).pack(pady=30)
            return

        for index, novel in enumerate(novels):
            COVER_MAX = (180, 270)
            card = tk.Frame(self.library_area, bg=PANEL, padx=12, pady=12,
                            highlightbackground=BEIGE, highlightthickness=1)
            card.grid(row=index // 4, column=index % 4,
                      padx=8, pady=8, sticky="nsew")
            cover_path = novel.get("cover_path")
            photo = None

            if cover_path and Path(cover_path).exists() and Image:
                try:
                    img = Image.open(cover_path).convert("RGB")
                    img.thumbnail(COVER_MAX)
                    photo = ImageTk.PhotoImage(img)
                except Exception as exc:
                    print("Gagal memuat cover:", exc)   # lihat di terminal

            if photo:
                # Label tanpa width/height: ukurannya otomatis mengikuti gambar
                cover = tk.Label(card, image=photo, bg=PANEL, bd=0)
                cover.image = photo        # wajib, supaya tidak dihapus Python
                cover.pack()
            else:
                # Placeholder dengan ukuran tetap
                box = tk.Frame(card, bg=BEIGE,
                               width=COVER_MAX[0], height=COVER_MAX[1])
                box.pack()
                box.pack_propagate(False)
                tk.Label(box, text="A", bg=BEIGE, fg=BROWN,
                         font=("Georgia", 42)).pack(expand=True)
            self.label(card, novel.get("title", "Untitled"), 12, BROWN,
                       "Georgia", True, bg=PANEL,
                       wraplength=170, justify="left").pack(anchor="w", pady=(9, 3))
            chapter_count = len(novel.get("chapters", []))
            self.label(card, f"{novel.get('genre') or 'Novel'} · {chapter_count} Chapters",
                       9, MUTED, bg=PANEL).pack(anchor="w")
            self.button(card, "Open Story",
                        lambda nid=novel["id"]: self.open_novel(nid),
                        primary=False).pack(anchor="w", pady=(10, 0))
        for col in range(4):
            self.library_area.grid_columnconfigure(col, weight=1)

    # ---------- Create / edit novel ----------
    def create_novel(self):
        self.selected_cover = None
        win = tk.Toplevel(self.root)
        win.title("Create New Story")
        win.geometry("500x610")
        win.configure(bg=BG)
        win.transient(self.root)
        win.grab_set()

        self.label(win, "Create New Story", 23, BROWN,
                   "Georgia", True).pack(anchor="w", padx=26, pady=(22, 16))
        form = tk.Frame(win, bg=BG, padx=26)
        form.pack(fill="both", expand=True)

        def add_field(caption):
            self.label(form, caption, 10, BROWN, bold=True).pack(anchor="w", pady=(8, 4))
            entry = tk.Entry(form, font=("Segoe UI", 11), relief="solid", bd=1)
            entry.pack(fill="x", ipady=7)
            return entry

        title_entry = add_field("Book Title")
        genre_entry = add_field("Genre")
        self.label(form, "Synopsis", 10, BROWN, bold=True).pack(anchor="w", pady=(9, 4))
        synopsis = tk.Text(form, height=5, font=("Segoe UI", 10),
                           relief="solid", bd=1, wrap="word")
        synopsis.pack(fill="x")
        cover_label = self.label(form, "No cover selected", 9, MUTED)
        cover_label.pack(anchor="w", pady=8)

        def choose_cover():
            path = filedialog.askopenfilename(
                title="Choose book cover",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp")]
            )
            if path:
                self.selected_cover = path
                cover_label.config(text=Path(path).name)

        self.button(form, "Upload Cover", choose_cover,
                    primary=False).pack(anchor="w", pady=4)

        def save():
            title = title_entry.get().strip()
            if not title:
                messagebox.showwarning("Judul diperlukan",
                                       "Masukkan judul novel.", parent=win)
                return
            novel_id = str(uuid.uuid4())
            saved_cover = None
            if self.selected_cover:
                src = Path(self.selected_cover)
                ext = src.suffix.lower() or ".jpg"
                dest = COVER_DIR / f"{novel_id}{ext}"
                try:
                    shutil.copy2(src, dest)
                    saved_cover = str(dest)
                except OSError as exc:
                    messagebox.showerror("Cover gagal disalin", str(exc), parent=win)
                    return

            from datetime import datetime, timezone
            self.novels.append({
                "id": novel_id,
                "owner": self.current_email,
                "title": title,
                "genre": genre_entry.get().strip(),
                "synopsis": synopsis.get("1.0", "end-1c").strip(),
                "cover_path": saved_cover,
                "chapters": [],
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat()
            })
            self.save_novels()
            win.destroy()
            self.show_library()

        self.button(form, "Create Story", save).pack(fill="x", pady=16)

    def open_novel(self, novel_id):
        self.current_novel_id = novel_id
        self.current_chapter_id = None
        self.show_workspace()

    # ---------- Novel workspace ----------
    def show_workspace(self):
        novel = self.get_novel()
        if not novel:
            self.show_library()
            return
        self.clear()

        top = tk.Frame(self.root, bg=BG, padx=24, pady=15)
        top.pack(fill="x")
        self.button(top, "← Library", self.leave_workspace,
                    primary=False).pack(side="left")
        self.label(top, novel["title"], 19, BROWN,
                   "Georgia", True).pack(side="left", padx=17)
        self.button(top, "Edit Details", self.edit_novel,
                    primary=False).pack(side="right")

        content = tk.Frame(self.root, bg=BG)
        content.pack(fill="both", expand=True, padx=22, pady=(5, 20))

        sidebar = tk.Frame(content, bg=PANEL, width=250,
                           highlightbackground=BEIGE, highlightthickness=1)
        sidebar.pack(side="left", fill="y", padx=(0, 12))
        sidebar.pack_propagate(False)
        self.label(sidebar, "CHAPTERS", 9, MUTED, bold=True,
                   bg=PANEL).pack(anchor="w", padx=15, pady=(18, 10))

        self.chapter_list = tk.Listbox(
            sidebar, bg=PANEL, fg=BROWN, selectbackground=BEIGE,
            selectforeground=BROWN, relief="flat", font=("Segoe UI", 10),
            activestyle="none", highlightthickness=0
        )
        self.chapter_list.pack(fill="both", expand=True, padx=8)
        self.chapter_list.bind("<<ListboxSelect>>", self.select_chapter)
        self.button(sidebar, "+ Add Chapter", self.add_chapter).pack(
            fill="x", padx=12, pady=(8, 5))
        self.button(sidebar, "Delete Selected Chapter",
                    self.delete_chapter, primary=False).pack(
            fill="x", padx=12, pady=(0, 12))

        editor = tk.Frame(content, bg=PANEL, padx=25, pady=20,
                          highlightbackground=BEIGE, highlightthickness=1)
        editor.pack(side="left", fill="both", expand=True)
        self.chapter_title = tk.Entry(
            editor, font=("Georgia", 20, "bold"), bg=PANEL,
            fg=BROWN, relief="flat", insertbackground=BROWN
        )
        self.chapter_title.pack(fill="x", pady=(0, 12))
        tk.Frame(editor, bg=BEIGE, height=1).pack(fill="x", pady=(0, 12))
        self.chapter_text = tk.Text(
            editor, wrap="word", undo=True, bg=PANEL, fg=BROWN,
            insertbackground=BROWN, relief="flat",
            font=("Georgia", 12), padx=5, pady=5,
            spacing1=4, spacing3=8
        )
        self.chapter_text.pack(fill="both", expand=True)
        footer = tk.Frame(editor, bg=PANEL)
        footer.pack(fill="x", pady=(10, 0))
        self.status_label = self.label(footer, "Ready to write", 9, MUTED, bg=PANEL)
        self.status_label.pack(side="left")
        self.word_label = self.label(footer, "0 words", 9, MUTED, bg=PANEL)
        self.word_label.pack(side="left", padx=14)
        self.chapter_text.bind("<KeyRelease>", self.schedule_autosave)
        self.chapter_title.bind("<KeyRelease>", self.schedule_autosave)
        self.chapter_text.bind("<Control-s>",
                               lambda e: (self.save_chapter(), "break")[1])
        self.button(footer, "Save Chapter", self.save_chapter).pack(side="right")
        self.refresh_chapters()

    def refresh_chapters(self):
        novel = self.get_novel()
        self.chapters = novel.get("chapters", [])
        self.chapter_list.delete(0, "end")
        for i, chapter in enumerate(self.chapters, 1):
            self.chapter_list.insert("end", f"{i:02d}. {chapter['title']}")
        if self.chapters:
            index = 0
            if self.current_chapter_id:
                for i, ch in enumerate(self.chapters):
                    if ch["id"] == self.current_chapter_id:
                        index = i
                        break
            self.chapter_list.selection_clear(0, "end")
            self.chapter_list.selection_set(index)
            self.display_chapter(self.chapters[index])
        else:
            self.current_chapter_id = None
            self.chapter_title.delete(0, "end")
            self.chapter_title.insert(0, "Chapter Title")
            self.chapter_text.delete("1.0", "end")
            self.status_label.config(text="Create your first chapter")
            self.update_word_count()

    def select_chapter(self, _event=None):
        selection = self.chapter_list.curselection()
        if selection:
            self.cancel_autosave()
            self.write_current_chapter()   # simpan chapter yang sedang dibuka
            self.display_chapter(self.chapters[selection[0]])

    def display_chapter(self, chapter):
        self.current_chapter_id = chapter["id"]
        self.chapter_title.delete(0, "end")
        self.chapter_title.insert(0, chapter["title"])
        self.chapter_text.delete("1.0", "end")
        self.chapter_text.insert("1.0", chapter.get("content", ""))
        self.status_label.config(text="Loaded from this laptop")
        self.update_word_count()

    def add_chapter(self):
        novel = self.get_novel()
        if not novel:
            return
        self.cancel_autosave()
        self.write_current_chapter()
        from datetime import datetime, timezone
        number = len(novel["chapters"]) + 1
        chapter = {
            "id": str(uuid.uuid4()),
            "title": f"Chapter {number}",
            "content": "",
            "order": number,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        novel["chapters"].append(chapter)
        novel["updated_at"] = chapter["updated_at"]
        self.current_chapter_id = chapter["id"]
        self.save_novels()
        self.refresh_chapters()

    def write_current_chapter(self):
        """Simpan isi editor ke data tanpa popup. Return True jika berhasil."""
        if not self.current_chapter_id:
            return False
        if not hasattr(self, "chapter_text") or not self.chapter_text.winfo_exists():
            return False
        novel = self.get_novel()
        if not novel:
            return False
        chapter = next((c for c in novel["chapters"]
                        if c["id"] == self.current_chapter_id), None)
        if not chapter:
            return False

        title = self.chapter_title.get().strip() or "Untitled Chapter"
        content = self.chapter_text.get("1.0", "end-1c")
        if chapter["title"] == title and chapter.get("content", "") == content:
            return True   # tidak ada perubahan

        from datetime import datetime, timezone
        chapter["title"] = title
        chapter["content"] = content
        chapter["updated_at"] = datetime.now(timezone.utc).isoformat()
        novel["updated_at"] = chapter["updated_at"]
        self.save_novels()
        return True

    def cancel_autosave(self):
        if self._autosave_job:
            self.root.after_cancel(self._autosave_job)
            self._autosave_job = None

    def schedule_autosave(self, _event=None):
        self.update_word_count()
        if self.status_label.winfo_exists():
            self.status_label.config(text="Writing…")
        self.cancel_autosave()
        self._autosave_job = self.root.after(1500, self.autosave)

    def autosave(self):
        self._autosave_job = None
        if self.write_current_chapter() and self.status_label.winfo_exists():
            self.status_label.config(text="Saved on this laptop ✓")

    def leave_workspace(self):
        self.cancel_autosave()
        self.write_current_chapter()
        self.show_library()

    def on_close(self):
        self.cancel_autosave()
        self.write_current_chapter()
        self.root.destroy()

    def save_chapter(self):
        novel = self.get_novel()
        if not novel or not self.current_chapter_id:
            messagebox.showinfo("Belum ada bab",
                                "Tambahkan bab terlebih dahulu.")
            return
        from datetime import datetime, timezone
        chapter = next((c for c in novel["chapters"]
                        if c["id"] == self.current_chapter_id), None)
        if not chapter:
            return
        chapter["title"] = self.chapter_title.get().strip() or "Untitled Chapter"
        chapter["content"] = self.chapter_text.get("1.0", "end-1c")
        chapter["updated_at"] = datetime.now(timezone.utc).isoformat()
        novel["updated_at"] = chapter["updated_at"]
        self.save_novels()
        self.status_label.config(text="Saved on this laptop ✓")
        self.refresh_chapters()
        self.status_label.config(text="Saved on this laptop ✓")

    def delete_chapter(self):
        novel = self.get_novel()
        if not novel or not self.current_chapter_id:
            messagebox.showinfo("Pilih bab", "Pilih bab yang ingin dihapus.")
            return
        if not messagebox.askyesno("Hapus bab",
                                   "Yakin ingin menghapus bab ini?"):
            return
        novel["chapters"] = [
            c for c in novel["chapters"]
            if c["id"] != self.current_chapter_id
        ]
        self.current_chapter_id = None
        self.save_novels()
        self.refresh_chapters()

    def update_word_count(self, _event=None):
        if not hasattr(self, "word_label") or not self.word_label.winfo_exists():
            return
        text = self.chapter_text.get("1.0", "end-1c")
        count = len(text.split())
        self.word_label.config(text=f"{count:,} words")

    # ---------- Novel details ----------
    def edit_novel(self):
        novel = self.get_novel()
        if not novel:
            return
        win = tk.Toplevel(self.root)
        win.title("Edit Story Details")
        win.geometry("480x540")
        win.configure(bg=BG)
        win.transient(self.root)
        win.grab_set()
        self.label(win, "Edit Story Details", 22, BROWN,
                   "Georgia", True).pack(anchor="w", padx=24, pady=20)
        form = tk.Frame(win, bg=BG, padx=24)
        form.pack(fill="both", expand=True)

        def add_entry(caption, value):
            self.label(form, caption, 10, BROWN, bold=True).pack(anchor="w", pady=(8, 4))
            e = tk.Entry(form, font=("Segoe UI", 11), relief="solid", bd=1)
            e.pack(fill="x", ipady=7)
            e.insert(0, value or "")
            return e

        title_e = add_entry("Book Title", novel.get("title"))
        genre_e = add_entry("Genre", novel.get("genre"))
        self.label(form, "Synopsis", 10, BROWN, bold=True).pack(anchor="w", pady=(9, 4))
        synopsis = tk.Text(form, height=6, font=("Segoe UI", 10),
                           relief="solid", bd=1, wrap="word")
        synopsis.pack(fill="x")
        synopsis.insert("1.0", novel.get("synopsis", ""))
        cover_info = self.label(form, "Keep current cover or choose another",
                                9, MUTED)
        cover_info.pack(anchor="w", pady=8)
        new_cover = {"path": None}

        def choose():
            path = filedialog.askopenfilename(
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp")])
            if path:
                new_cover["path"] = path
                cover_info.config(text=Path(path).name)

        self.button(form, "Change Cover", choose,
                    primary=False).pack(anchor="w")

        def save():
            title = title_e.get().strip()
            if not title:
                messagebox.showwarning("Judul diperlukan",
                                       "Judul novel tidak boleh kosong.", parent=win)
                return
            novel["title"] = title
            novel["genre"] = genre_e.get().strip()
            novel["synopsis"] = synopsis.get("1.0", "end-1c").strip()
            if new_cover["path"]:
                src = Path(new_cover["path"])
                dest = COVER_DIR / f"{novel['id']}{src.suffix.lower()}"
                try:
                    shutil.copy2(src, dest)
                    old = novel.get("cover_path")
                    novel["cover_path"] = str(dest)
                    if old and Path(old).exists() and Path(old) != dest:
                        Path(old).unlink()
                except OSError as exc:
                    messagebox.showerror("Cover gagal disalin", str(exc), parent=win)
                    return
            from datetime import datetime, timezone
            novel["updated_at"] = datetime.now(timezone.utc).isoformat()
            self.save_novels()
            win.destroy()
            self.show_workspace()

        self.button(form, "Save Changes", save).pack(fill="x", pady=16)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    root = tk.Tk()
    app = AuverseApp(root)
    app.run()
