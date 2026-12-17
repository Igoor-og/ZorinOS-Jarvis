"""Interface gráfica do Zorin J.A.R.V.I.S. 4.1.

Identidade visual preservada (azul escuro + ciano), porém com cartões modernos,
duas colunas, filtros, novo menu organizado e páginas adicionais.
"""
import json
import os
import threading
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from app.core.system_info import inspect_system
from app.core.diagnostics import inspect_diagnostics, desktop_environment
from app.core.security import ensure_not_root, safe_load_json
from app.core.paths import app_root, shortcuts_path, home, catalogo_dir
from app.services import (
    applications, catalog, config_rules, migration, migration_apps,
    migration_package, personalization, ai_config, jarvis_launcher,
    assisted_downloads,
)
from app.services.shortcuts import create_shortcut, create_shortcuts_bulk
from app.services.customization import set_wallpaper, current_theme
from app.services.wallpaper import process_image
from app.services.reports import save_report
from app.workers.task_runner import TaskRunner
from app.gui.dialogs import (
    AppEditorDialog, RulesEditorDialog, AIDialog, AIConfigDialog, ProfileEditorDialog,
)

BG = "#071321"
PANEL = "#0D2032"
PANEL2 = "#102A40"
CYAN = "#42D9F5"
TEXT = "#D9EDF7"
MUTED = "#88A9BA"
GREEN = "#63E6BE"
YELLOW = "#F5C66A"
RED = "#FF8585"

MENU = [
    ("INÍCIO", ["Painel inicial"]),
    ("GERENCIAMENTO", ["Aplicativos", "Assistente de IA", "Gerenciador de instalações"]),
    ("PERSONALIZAÇÃO", ["Aparência e temas", "Papéis de parede", "Perfis personalizados"]),
    ("MIGRAÇÃO", ["Migrar aplicativos", "Copiar configurações", "Restaurar perfil"]),
    ("FERRAMENTAS", ["Atalhos", "Diagnóstico", "Histórico e relatórios"]),
]

STATUS_LABELS = {
    "DISPONIVEL": "DISPONÍVEL", "NAO_INSTALADO": "NÃO INSTALADO",
    "SEM_CONFIGURACOES": "SEM CONFIGURAÇÕES", "NAO_SUPORTADO": "NÃO SUPORTADO",
}
STATUS_COLORS = {
    "DISPONIVEL": GREEN, "NAO_INSTALADO": MUTED,
    "SEM_CONFIGURACOES": YELLOW, "NAO_SUPORTADO": RED,
}


def selected_items(catalog, selected):
    """Itens do catálogo marcados pelo usuário (lógica pura, testável)."""
    return [item for item in catalog
            if selected.get(item.get("id")) and selected[item.get("id")].get()]


class JarvisApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Zorin J.A.R.V.I.S. 4.1")
        self.root.geometry("1240x800")
        self.root.minsize(940, 640)
        self.root.configure(bg=BG)
        self.root.report_callback_exception = self._show_callback_error
        self.icon_photo = self._load_icon()
        if self.icon_photo is not None:
            self.root.iconphoto(True, self.icon_photo)
        self.info = inspect_system()
        self.catalog = catalog.load_all()
        self.runner = TaskRunner()
        self.selected_apps = {}
        self.selected_config = {}
        self.selected_apps_filter = {}
        self.last_results = []
        self.last_config_records = None
        self.app_migration_data = None
        self.app_migration_vars = {}
        self.package_data = None
        self.package_vars = {}
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("Treeview", background=PANEL, foreground=TEXT, fieldbackground=PANEL, rowheight=30)
        self.style.configure("Treeview.Heading", background=PANEL2, foreground=CYAN)
        self.style.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=TEXT)
        self._layout()
        self.show_page("Painel inicial")
        self.root.after(150, self._poll)

    # --- Infraestrutura da janela -------------------------------------------
    @staticmethod
    def _load_icon():
        """Carrega o ícone PNG do projeto (Tk 8.6+) sem dependências extras."""
        try:
            path = catalogo_dir() / "jarvis_icon.png"
            if path.is_file():
                return tk.PhotoImage(file=str(path))
        except Exception:
            pass
        return None

    def _show_callback_error(self, exc_type, exc_value, exc_traceback):
        import traceback
        details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        messagebox.showerror("Erro inesperado do J.A.R.V.I.S.", str(exc_value) + "\n\nDetalhes:\n" + details[-2000:])
        self.last_results.append({"operation": "gui_error", "ok": False, "error": str(exc_value)})

    def _layout(self):
        # Menu lateral rolável: com 5 grupos e 13 páginas ele pode ultrapassar
        # a altura da janela, especialmente em telas pequenas.
        self.side = tk.Frame(self.root, bg="#081827", width=232)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        self.side_canvas = tk.Canvas(self.side, bg="#081827", highlightthickness=0)
        self.side_scroll = ttk.Scrollbar(self.side, orient="vertical", command=self.side_canvas.yview)
        self.side_inner = tk.Frame(self.side_canvas, bg="#081827")
        self.side_inner.bind(
            "<Configure>",
            lambda e: self.side_canvas.configure(scrollregion=self.side_canvas.bbox("all")),
        )
        self.side_window = self.side_canvas.create_window((0, 0), window=self.side_inner, anchor="nw")
        self.side_canvas.bind(
            "<Configure>",
            lambda e: self.side_canvas.itemconfigure(self.side_window, width=e.width),
        )
        self.side_canvas.configure(yscrollcommand=self.side_scroll.set)
        self.side_canvas.pack(side="left", fill="both", expand=True)
        self.side_scroll.pack(side="right", fill="y")

        tk.Label(self.side_inner, text="◉ J.A.R.V.I.S.", font=("Segoe UI", 20, "bold"),
                 fg=CYAN, bg="#081827").pack(pady=(22, 2))
        tk.Label(self.side_inner, text="ZORIN OS / UBUNTU • V4.1", font=("Segoe UI", 8),
                 fg=MUTED, bg="#081827").pack(pady=(0, 18))
        for section, names in MENU:
            tk.Label(self.side_inner, text=section, font=("Segoe UI", 8, "bold"),
                     fg=MUTED, bg="#081827").pack(anchor="w", padx=16, pady=(10, 2))
            for name in names:
                tk.Button(self.side_inner, text="  " + name, anchor="w", font=("Segoe UI", 10),
                          fg=TEXT, bg="#081827", activebackground=PANEL2, activeforeground=CYAN,
                          relief="flat", bd=0, padx=12, pady=8,
                          command=lambda n=name: self.show_page(n)).pack(fill="x", padx=8, pady=1)
        tk.Label(self.side_inner, text="4.1 • NATIVE DESKTOP", font=("Segoe UI", 8),
                 fg=MUTED, bg="#081827").pack(pady=16)

        self.content_shell = tk.Frame(self.root, bg=BG)
        self.content_shell.pack(side="right", fill="both", expand=True)
        self.main_canvas = tk.Canvas(self.content_shell, bg=BG, highlightthickness=0)
        self.main_scroll = ttk.Scrollbar(self.content_shell, orient="vertical", command=self.main_canvas.yview)
        self.content = tk.Frame(self.main_canvas, bg=BG)
        self.content_window = self.main_canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>", lambda e: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all")))
        self.main_canvas.bind("<Configure>", lambda e: self.main_canvas.itemconfigure(self.content_window, width=e.width))
        self.main_canvas.configure(yscrollcommand=self.main_scroll.set)
        self.main_canvas.pack(side="left", fill="both", expand=True)
        self.main_scroll.pack(side="right", fill="y")
        for event, handler in (("<MouseWheel>", self._mousewheel_scroll),
                               ("<Button-4>", lambda e: self._linux_wheel(e, -1)),
                               ("<Button-5>", lambda e: self._linux_wheel(e, 1))):
            self.root.bind_all(event, handler, add="+")

    def _canvas_under_pointer(self):
        px, py = self.root.winfo_pointerx(), self.root.winfo_pointery()
        for canvas in (getattr(self, "apps_canvas", None), getattr(self, "side_canvas", None), self.main_canvas):
            if canvas is None or not canvas.winfo_exists():
                continue
            left, top = canvas.winfo_rootx(), canvas.winfo_rooty()
            if left <= px <= left + canvas.winfo_width() and top <= py <= top + canvas.winfo_height():
                return canvas
        return self.main_canvas

    def _mousewheel_scroll(self, event):
        delta = getattr(event, "delta", 0)
        units = -1 if delta > 0 else 1
        if abs(delta) >= 120:
            units = int(-delta / 120)
        self._canvas_under_pointer().yview_scroll(units, "units")
        return "break"

    def _linux_wheel(self, event, direction):
        self._canvas_under_pointer().yview_scroll(direction, "units")
        return "break"

    def clear(self):
        self.apps_canvas = None
        for widget in self.content.winfo_children():
            widget.destroy()

    def header(self, title, subtitle=""):
        tk.Label(self.content, text=title, font=("Segoe UI", 21, "bold"),
                 fg=CYAN, bg=BG).pack(anchor="w", padx=28, pady=(22, 2))
        if subtitle:
            tk.Label(self.content, text=subtitle, font=("Segoe UI", 9),
                     fg=MUTED, bg=BG, wraplength=980, justify="left").pack(anchor="w", padx=30, pady=(0, 14))

    def panel(self, parent=None):
        return tk.Frame(parent or self.content, bg=PANEL,
                        highlightbackground="#183B52", highlightthickness=1)

    def button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, bg="#12364D", fg=CYAN,
                         activebackground="#1B536D", activeforeground="white",
                         relief="flat", padx=12, pady=7, cursor="hand2")

    def show_page(self, name):
        self.clear()
        pages = {
            "Painel inicial": self.page_home,
            "Aplicativos": self.page_apps,
            "Assistente de IA": self.page_ai,
            "Gerenciador de instalações": self.page_logs,
            "Aparência e temas": self.page_custom,
            "Papéis de parede": self.page_wallpaper,
            "Perfis personalizados": self.page_profiles,
            "Migrar aplicativos": self.page_app_migration,
            "Copiar configurações": self.page_collect,
            "Restaurar perfil": self.page_restore,
            "Atalhos": self.page_shortcuts,
            "Diagnóstico": self.page_diagnostics,
            "Histórico e relatórios": self.page_reports,
        }
        pages.get(name, self.page_home)()

    def _refresh_catalog(self):
        self.catalog = catalog.load_all()

    def _select_all_apps(self, value):
        for app_id, var in self.selected_apps_filter.items():
            var.set(value)

    def _offer_local_installer(self, item):
        path = filedialog.askopenfilename(
            title=f"Instalador de {item['name']}",
            filetypes=[("Compatíveis", "*.deb *.tar.gz *.AppImage *.appimage *.exe *.run"), ("Todos", "*.*")],
        )
        if not path:
            return
        suffix = Path(path).suffix.lower()
        if suffix in (".exe", ".run"):
            warning = "O arquivo será iniciado como instalador externo. Confirme a origem.\n\n" + path
            if not messagebox.askyesno("Confirmar execução externa", warning):
                return
        elif not messagebox.askyesno("Confirmar arquivo", f"Processar o arquivo selecionado?\n\n{path}"):
            return
        self.runner.start([(f"Arquivo local: {item['name']}",
                            lambda x=item, p=path: applications.install_local_file(x, p))])
        self.show_page("Gerenciador de instalações")

    def _install_wine(self):
        if not messagebox.askyesno("Instalar Wine", "Instalar Wine pelos repositórios APT configurados? A compatibilidade de programas Windows não é garantida."):
            return
        self.runner.start([("Instalação do Wine", applications.install_wine)])
        self.show_page("Gerenciador de instalações")

    # --- INÍCIO -------------------------------------------------------------
    def page_home(self):
        self.header("PAINEL DE CONTROLE", "Visão geral do computador e do ambiente de execução")
        cards = tk.Frame(self.content, bg=BG)
        cards.pack(fill="x", padx=25, pady=10)
        values = [
            ("SISTEMA", self.info["distribution"]), ("VERSÃO", self.info.get("version", "?")),
            ("ARQUITETURA", self.info["architecture"]), ("COMPUTADOR", self.info["hostname"]),
            ("ESPAÇO LIVRE", f'{self.info["free_gb"]} GB'), ("PENDRIVE", self.info["usb_path"]),
        ]
        for index, (key, value) in enumerate(values):
            card = self.panel(cards)
            card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=6, pady=6)
            cards.columnconfigure(index % 2, weight=1)
            tk.Label(card, text=key, font=("Segoe UI", 8, "bold"), fg=MUTED, bg=PANEL).pack(anchor="w", padx=15, pady=(12, 3))
            tk.Label(card, text=str(value), font=("Segoe UI", 11, "bold"), fg=TEXT,
                     bg=PANEL, wraplength=430, justify="left").pack(anchor="w", padx=15, pady=(0, 13))
        status = self.panel()
        status.pack(fill="x", padx=31, pady=10)
        comp = desktop_environment()
        tk.Label(status, text="STATUS DO AMBIENTE", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=15, pady=(12, 4))
        msg = (f"Ambiente: {comp['desktop']} • Compatibilidade: {inspect_diagnostics()['compatibility']['message']} "
               "Operações exigem confirmação explícita.")
        tk.Label(status, text=msg, fg=GREEN if comp["gsettings"] else YELLOW,
                 bg=PANEL, wraplength=930, justify="left").pack(anchor="w", padx=15, pady=(0, 12))
        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=31, pady=6)
        self.button(actions, "REVALIDAR SISTEMA", self.refresh_info).pack(side="left", padx=4)
        self.button(actions, "ABRIR DIAGNÓSTICO", lambda: self.show_page("Diagnóstico")).pack(side="left", padx=4)
        self.button(actions, "ADICIONAR APLICATIVOS COM IA", lambda: self.show_page("Assistente de IA")).pack(side="left", padx=4)

        icon_bar = self.panel()
        icon_bar.pack(fill="x", padx=31, pady=6)
        if self.icon_photo is not None:
            icon_label = tk.Label(icon_bar, image=self.icon_photo, bg=PANEL, cursor="hand2")
            icon_label.pack(side="left", padx=12, pady=6)
            icon_label.bind("<Button-1>", lambda event: self._create_jarvis_icon())
        tk.Label(icon_bar,
                 text="Clique no ícone do J.A.R.V.I.S. para criar um atalho clicável na Área de Trabalho.",
                 fg=TEXT, bg=PANEL, wraplength=700, justify="left").pack(side="left", padx=8)
        self.button(icon_bar, "CRIAR ÍCONE DO JARVIS", self._create_jarvis_icon).pack(side="right", padx=12)

        tk.Label(self.content, text="Modo de uso: escolha uma seção e marque somente as operações desejadas. Nenhuma alteração é aplicada automaticamente.",
                 fg=MUTED, bg=BG, wraplength=920).pack(anchor="w", padx=31, pady=10)

    def refresh_info(self):
        self.info = inspect_system()
        self.show_page("Painel inicial")

    # --- GERENCIAMENTO / APLICATIVOS ---------------------------------------
    def page_apps(self):
        self.header("APLICATIVOS", "Cartões em duas colunas. Selecione, filtre, cadastre e instale somente o que desejar.")
        top = tk.Frame(self.content, bg=BG)
        top.pack(fill="x", padx=28)
        self.apps_search = tk.StringVar()
        self.apps_category = tk.StringVar(value="Todas")
        self.apps_status = tk.StringVar(value="Todos")
        tk.Entry(top, textvariable=self.apps_search, bg=PANEL, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        ttk.Combobox(top, textvariable=self.apps_category,
                     values=["Todas"] + catalog.list_categories(), state="readonly", width=22).pack(side="left", padx=4)
        ttk.Combobox(top, textvariable=self.apps_status,
                     values=["Todos", "Instalado", "Não instalado"], state="readonly", width=18).pack(side="left", padx=4)

        manage = tk.Frame(self.content, bg=BG)
        manage.pack(fill="x", padx=28, pady=8)
        for label, command in [
            ("+ ADICIONAR", self._add_app), ("EDITAR", self._edit_app), ("REMOVER", self._remove_app),
            ("IMPORTAR JSON", self._import_catalog), ("EXPORTAR JSON", self._export_catalog),
            ("RESTAURAR ORIGINAL", self._restore_catalog),
        ]:
            self.button(manage, label, command).pack(side="left", padx=3)

        holder = tk.Frame(self.content, bg=BG)
        holder.pack(fill="both", expand=True, padx=28, pady=6)
        canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        self.apps_canvas = canvas
        scroll = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        def render(*_):
            for widget in inner.winfo_children():
                widget.destroy()
            self.selected_apps_filter = {}
            query = self.apps_search.get().casefold().strip()
            visible = []
            for item in self.catalog:
                if self.apps_category.get() != "Todas" and item.get("category") != self.apps_category.get():
                    continue
                haystack = " ".join(str(item.get(k, "")) for k in ("name", "description", "category", "method")).casefold()
                if query and query not in haystack:
                    continue
                status = applications.installed_status(item)
                if self.apps_status.get() == "Instalado" and status != "instalado":
                    continue
                if self.apps_status.get() == "Não instalado" and status == "instalado":
                    continue
                visible.append((item, status))
            if not visible:
                tk.Label(inner, text="Nenhum aplicativo corresponde aos filtros.",
                         fg=MUTED, bg=BG).grid(row=0, column=0, columnspan=2, pady=30)
            for index, (item, status) in enumerate(visible):
                row, col = divmod(index, 2)
                inner.columnconfigure(col, weight=1)
                card = self.panel(inner)
                card.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
                var = self.selected_apps.setdefault(item["id"], tk.BooleanVar(value=False))
                self.selected_apps_filter[item["id"]] = var
                head = tk.Frame(card, bg=PANEL)
                head.pack(fill="x", padx=12, pady=(10, 2))
                tk.Checkbutton(head, variable=var, bg=PANEL, activebackground=PANEL,
                               fg=CYAN, selectcolor=PANEL2).pack(side="left")
                tk.Label(head, text=item["name"], font=("Segoe UI", 10, "bold"),
                         fg=TEXT, bg=PANEL, wraplength=330, justify="left").pack(side="left", fill="x", expand=True)
                color = GREEN if status == "instalado" else MUTED
                tk.Label(head, text=("● " + status), fg=color, bg=PANEL,
                         font=("Segoe UI", 8)).pack(side="right")
                meta = tk.Frame(card, bg=PANEL)
                meta.pack(fill="x", padx=12)
                tk.Label(meta, text=item.get("category", "Outros"), fg=MUTED, bg=PANEL,
                         font=("Segoe UI", 8)).pack(side="left")
                tk.Label(meta, text=" • " + item.get("method", "").upper(), fg=CYAN, bg=PANEL,
                         font=("Segoe UI", 8)).pack(side="left")
                tk.Label(card, text=item.get("description", ""), fg=TEXT, bg=PANEL,
                         wraplength=450, justify="left").pack(anchor="w", padx=12, pady=(6, 2))
                if item.get("install_note"):
                    tk.Label(card, text="ℹ " + item["install_note"][:160], fg=YELLOW, bg=PANEL,
                             wraplength=450, justify="left").pack(anchor="w", padx=12, pady=(0, 4))
                foot = tk.Frame(card, bg=PANEL)
                foot.pack(fill="x", padx=12, pady=(2, 10))
                if item.get("download_page") or assisted_downloads.SOURCES.get(item.get("id")):
                    self.button(foot, "Página oficial", lambda x=item: self._open_official(x)).pack(side="left", padx=3)
                if item.get("method") in ("assisted", "component", "portable"):
                    self.button(foot, "Instalador local", lambda x=item: self._offer_local_installer(x)).pack(side="left", padx=3)
                if assisted_downloads.SOURCES.get(item.get("id"), {}).get("url"):
                    self.button(foot, "BAIXAR OFICIAL", lambda x=item: self._download_official(x)).pack(side="left", padx=3)
            inner.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))

        self.apps_search.trace_add("write", render)
        self.apps_category.trace_add("write", render)
        self.apps_status.trace_add("write", render)
        render()

        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=28, pady=8)
        self.button(actions, "Selecionar todos (visíveis)", lambda: self._select_all_apps(True)).pack(side="left", padx=3)
        self.button(actions, "Desmarcar todos", lambda: self._select_all_apps(False)).pack(side="left", padx=3)
        self.button(actions, "INSTALAR WINE", self._install_wine).pack(side="right", padx=4)
        self.button(actions, "BAIXAR OFICIAIS SELECIONADOS", self._download_selected_official).pack(side="right", padx=4)
        self.button(actions, "INSTALAR SELECIONADOS", self.install_selected).pack(side="right", padx=4)

    def _download_official(self, item):
        """Baixa o instalador oficial com hash validado (ou abre a página oficial)."""
        source = assisted_downloads.SOURCES.get(item["id"])
        if not source:
            messagebox.showinfo("Sem fonte cadastrada", "Este aplicativo não possui uma fonte oficial de download cadastrada.")
            return
        if not source.get("url"):
            messagebox.showwarning("Sem binário oficial", source.get("note", "Sem download oficial confirmado."))
            self._open_official(item)
            return
        if not messagebox.askyesno("Baixar instalador oficial",
                                   f"{source['label']}\n\n{source['note']}\n\nContinuar?"):
            return
        self.runner.start([(f"Download oficial: {item['name']}",
                            lambda: assisted_downloads.download_and_install(item["id"]))])
        self.show_page("Gerenciador de instalações")

    def _download_selected_official(self):
        chosen = selected_items(self.catalog, self.selected_apps)
        candidates = [x for x in chosen
                      if assisted_downloads.SOURCES.get(x["id"], {}).get("url")]
        if not candidates:
            messagebox.showinfo("J.A.R.V.I.S.",
                                "Nenhum aplicativo selecionado possui download oficial cadastrado.\n"
                                "Marque apps como OpenOffice, XAMPP ou VisuAlg.")
            return
        summary = "\n".join("• " + assisted_downloads.SOURCES[x["id"]]["label"] for x in candidates)
        if not messagebox.askyesno("Baixar instaladores oficiais",
                                   "Somente downloads oficiais com validação de hash serão executados:\n\n" + summary + "\n\nContinuar?"):
            return
        tasks = [(f"Download oficial: {x['name']}",
                  lambda app_id=x["id"]: assisted_downloads.download_and_install(app_id)) for x in candidates]
        self.runner.start(tasks)
        self.show_page("Gerenciador de instalações")

    def _open_official(self, item):
        # Prefere a página oficial confirmada no cadastro de fontes; alguns
        # domínios antigos do catálogo 3.x estão estacionados.
        url = assisted_downloads.SOURCES.get(item.get("id"), {}).get("official_page") \
            or item.get("download_page") or item.get("source_url")
        if not url or not url.startswith("https://"):
            messagebox.showwarning("Página não configurada", "Não há página oficial HTTPS cadastrada.")
            return
        try:
            webbrowser.open(url, new=2)
            self.last_results.append({"operation": "open_official_page", "name": item["name"], "url": url})
        except Exception as exc:
            messagebox.showerror("Não foi possível abrir", str(exc))

    def _add_app(self):
        AppEditorDialog(self.root, on_save=lambda app: self._saved("adicionado", lambda: catalog.add_app(app)))

    def _edit_app(self):
        chosen = next((a for a in self.catalog if self.selected_apps.get(a["id"]) and self.selected_apps[a["id"]].get()), None)
        if not chosen:
            messagebox.showinfo("J.A.R.V.I.S.", "Marque um aplicativo para editar.")
            return
        AppEditorDialog(self.root, app=chosen,
                        on_save=lambda app: self._saved("editado", lambda: catalog.update_app(chosen["id"], app)))

    def _saved(self, verb, operation):
        operation()
        self._refresh_catalog()
        self.show_page("Aplicativos")
        messagebox.showinfo("Catálogo", f"Aplicativo {verb}. O catálogo original não foi alterado.")

    def _remove_app(self):
        chosen = next((a for a in self.catalog if self.selected_apps.get(a["id"]) and self.selected_apps[a["id"]].get()), None)
        if not chosen:
            messagebox.showinfo("J.A.R.V.I.S.", "Marque um aplicativo para remover.")
            return
        if not messagebox.askyesno("Remover do catálogo",
                                   f"Remover '{chosen['name']}' do catálogo?\n\nO programa NÃO será desinstalado do computador."):
            return
        catalog.remove_app(chosen["id"])
        self._refresh_catalog()
        self.show_page("Aplicativos")

    def _import_catalog(self):
        path = filedialog.askopenfilename(title="Importar catálogo JSON", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            result = catalog.import_catalog(path)
        except Exception as exc:
            messagebox.showerror("Importação falhou", str(exc))
            return
        self._refresh_catalog()
        self.show_page("Aplicativos")
        details = f"{result['imported']} aplicativo(s) importado(s)."
        if result["errors"]:
            details += "\n\nRejeitados:\n" + "\n".join(result["errors"][:8])
        messagebox.showinfo("Importação", details)

    def _export_catalog(self):
        path = filedialog.asksaveasfilename(title="Exportar catálogo", defaultextension=".json",
                                            filetypes=[("JSON", "*.json")], initialfile="catalogo_jarvis.json")
        if not path:
            return
        try:
            target = catalog.export_catalog(path)
            messagebox.showinfo("Exportado", f"Arquivo: {target}")
        except Exception as exc:
            messagebox.showerror("Falha ao exportar", str(exc))

    def _restore_catalog(self):
        if not messagebox.askyesno("Restaurar catálogo original",
                                   "Isso descarta TODAS as suas adições, edições e remoções do catálogo. Continuar?"):
            return
        backup = catalog.restore_original_catalog()
        self._refresh_catalog()
        self.show_page("Aplicativos")
        detail = f"\n\nBackup automático salvo em:\n{backup}" if backup else ""
        messagebox.showinfo("Catálogo", "Catálogo original restaurado." + detail)

    def install_selected(self):
        chosen = selected_items(self.catalog, self.selected_apps)
        if not chosen:
            messagebox.showinfo("J.A.R.V.I.S.", "Nenhum aplicativo selecionado.")
            return
        summary = "\n".join("• " + x["name"] + " (" + x["method"] + ")" for x in chosen)
        if not messagebox.askyesno("Confirmar instalação",
                                   "As operações selecionadas serão executadas:\n\n" + summary + "\n\nContinuar?"):
            return
        tasks = [(x["name"], lambda item=x: applications.install(item)) for x in chosen]
        self.runner.start(tasks)
        self.show_page("Gerenciador de instalações")

    # --- ASSISTENTE DE IA ---------------------------------------------------
    def page_ai(self):
        self.header("ASSISTENTE DE IA", "Use o prompt pronto (sem API) ou configure uma API compatível com OpenAI. A IA nunca executa comandos.")
        box = self.panel()
        box.pack(fill="x", padx=30, pady=12)
        tk.Label(box, text="CADASTRO INTELIGENTE DE APLICATIVOS", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18, pady=(14, 6))
        tk.Label(box, text="Fluxo seguro: você solicita → a IA sugere → o J.A.R.V.I.S. valida → você revisa e aprova → os aplicativos entram no catálogo.",
                 fg=TEXT, bg=PANEL, wraplength=900, justify="left").pack(anchor="w", padx=18, pady=(0, 12))
        self.button(box, "ADICIONAR APLICATIVOS COM IA", self._open_ai_dialog).pack(anchor="w", padx=18, pady=(0, 14))
        cfg = ai_config.public_config()
        cfgbox = self.panel()
        cfgbox.pack(fill="x", padx=30, pady=8)
        tk.Label(cfgbox, text="INTEGRAÇÃO DIRETA (OPCIONAL)", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18, pady=(12, 4))
        mode = "Configurada" if ai_config.is_configured() else "Não configurada — modo prompt disponível"
        tk.Label(cfgbox, text=f"Estado: {mode}\nEndpoint: {cfg['endpoint']}\nModelo: {cfg['model']}\nChave: {cfg['api_key'] or 'não informada'}",
                 fg=TEXT, bg=PANEL, justify="left").pack(anchor="w", padx=18, pady=(0, 8))
        self.button(cfgbox, "CONFIGURAR API", lambda: AIConfigDialog(self.root)).pack(anchor="w", padx=18, pady=(0, 12))
        tk.Label(self.content, text="Priorize fontes oficiais. Nenhuma resposta da IA pode conter comandos, scripts ou execução automática.",
                 fg=MUTED, bg=BG, wraplength=900).pack(anchor="w", padx=30, pady=10)

    def _open_ai_dialog(self):
        def approve(apps):
            errors = []
            for app in apps:
                try:
                    catalog.add_app(app)
                except ValueError as exc:
                    errors.append(f"{app.get('name')}: {exc}")
            self._refresh_catalog()
            if errors:
                messagebox.showwarning("Alguns aplicativos foram rejeitados", "\n".join(errors[:8]))
        AIDialog(self.root, on_approve=approve)

    # --- PERSONALIZAÇÃO -----------------------------------------------------
    def page_custom(self):
        caps = personalization.available_capabilities()
        current = personalization.current_settings()
        self.header("APARÊNCIA E TEMAS", f"Ambiente detectado: {desktop_environment()['desktop']}. Somente controles suportados são oferecidos.")
        box = self.panel()
        box.pack(fill="x", padx=30, pady=10)
        tk.Label(box, text="PERSONALIZAÇÃO SUPORTADA", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18, pady=(12, 4))
        self.custom_vars = {}
        rows = [
            ("Tema escuro", "dark", "dark_mode", "boolean"),
            ("Cor de destaque", "accent", "accent_color", personalization.ACCENTS),
            ("Tema de ícones", "icon_theme", "icon_theme", "text"),
            ("Cursor", "cursor", "cursor", "text"),
            ("Fonte", "font", "font", "text"),
            ("Ocultar dock", "dock_autohide", "dock", "boolean"),
        ]
        for label, key, cap, kind in rows:
            enabled = caps.get(cap, False)
            frame = tk.Frame(box, bg=PANEL)
            frame.pack(fill="x", padx=18, pady=3)
            tk.Label(frame, text=label, fg=TEXT if enabled else MUTED, bg=PANEL, width=20, anchor="w").pack(side="left")
            if kind == "boolean":
                var = tk.BooleanVar(value=bool(current.get(key, False)))
                widget = tk.Checkbutton(frame, variable=var, bg=PANEL, fg=TEXT,
                                        selectcolor=PANEL2, activebackground=PANEL)
                widget.pack(side="left")
            elif isinstance(kind, tuple):
                var = tk.StringVar(value=str(current.get("accent") or kind[0]))
                widget = ttk.Combobox(frame, textvariable=var, values=list(kind),
                                      state="readonly" if enabled else "disabled", width=18)
                widget.pack(side="left")
            else:
                var = tk.StringVar(value=str(current.get(key, "")))
                widget = tk.Entry(frame, textvariable=var, bg=PANEL2, fg=TEXT,
                                  insertbackground=TEXT, relief="flat", state="normal" if enabled else "disabled")
                widget.pack(side="left", fill="x", expand=True, ipady=4)
            self.custom_vars[key] = (var, enabled)
            if not enabled:
                tk.Label(frame, text="(não suportado neste ambiente)", fg=MUTED, bg=PANEL,
                         font=("Segoe UI", 8)).pack(side="left", padx=8)
        tk.Label(box, text=f"Tema atual: {current_theme()}", fg=MUTED, bg=PANEL).pack(anchor="w", padx=18, pady=(10, 12))
        self.button(self.content, "APLICAR PERSONALIZAÇÕES", self.apply_custom).pack(anchor="e", padx=30, pady=10)

    def apply_custom(self):
        settings = {}
        for key, (var, enabled) in self.custom_vars.items():
            if not enabled:
                continue
            value = var.get()
            if key == "dark":
                settings["theme"] = "dark" if value else "light"
            elif key == "dock_autohide":
                settings[key] = bool(value)
            elif str(value).strip():
                settings[key] = str(value).strip()
        if not settings:
            messagebox.showinfo("J.A.R.V.I.S.", "Nenhuma alteração suportada foi marcada.")
            return
        try:
            settings = personalization.validate_settings(settings)
        except ValueError as exc:
            messagebox.showerror("Configuração inválida", str(exc))
            return
        def confirm(key, value):
            return messagebox.askyesno("Confirmar alteração", f"Aplicar {key} = {value}?")
        results = personalization.apply_settings(settings, confirm_callback=confirm)
        ok = sum(1 for r in results if r["ok"])
        messagebox.showinfo("Resultado", f"{ok}/{len(results)} alteração(ões) aplicada(s).\n\n" +
                            "\n".join(f"{r['key']}: {r['message']}" for r in results)[:2500])
        self.last_results.append({"operation": "personalization", "results": results})

    def page_wallpaper(self):
        self.header("PAPÉIS DE PAREDE", "Editor opcional (Pillow). A imagem original nunca é sobrescrita.")
        caps = personalization.available_capabilities()
        if not caps.get("wallpaper"):
            tk.Label(self.content, text="Aplicação de papel de parede não é suportada neste ambiente gráfico. Você ainda pode processar e salvar imagens.",
                     fg=YELLOW, bg=BG, wraplength=900).pack(anchor="w", padx=30, pady=8)
        source = tk.StringVar()
        bright = tk.DoubleVar(value=1)
        contrast = tk.DoubleVar(value=1)
        sat = tk.DoubleVar(value=1)
        blur = tk.DoubleVar(value=0)
        box = self.panel()
        box.pack(fill="x", padx=30, pady=10)
        tk.Entry(box, textvariable=source, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, padx=12, pady=15, ipady=7)
        self.button(box, "Escolher imagem", lambda: source.set(filedialog.askopenfilename(
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp")]))).pack(side="right", padx=12)
        for label, var, low, high in [("Brilho", bright, 0.2, 2), ("Contraste", contrast, 0.2, 2),
                                      ("Saturação", sat, 0, 2), ("Desfoque", blur, 0, 12)]:
            row = tk.Frame(self.content, bg=BG)
            row.pack(fill="x", padx=35, pady=5)
            tk.Label(row, text=label, fg=TEXT, bg=BG, width=15, anchor="w").pack(side="left")
            tk.Scale(row, variable=var, from_=low, to=high, resolution=.1, orient="horizontal",
                     bg=BG, fg=CYAN, highlightthickness=0, troughcolor=PANEL, length=520).pack(side="left")
        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=30, pady=10)
        self.button(actions, "PROCESSAR E SALVAR",
                    lambda: self._do_wallpaper(source.get(), bright.get(), contrast.get(), sat.get(), blur.get())).pack(side="left", padx=4)
        self.button(actions, "APLICAR IMAGEM EXISTENTE", self._apply_existing_wallpaper).pack(side="left", padx=4)

    def _do_wallpaper(self, src, b, c, s, bl):
        if not src:
            return
        dest = app_root() / "wallpapers" / ("jarvis_" + Path(src).stem + ".jpg")
        try:
            out = process_image(src, dest, b, c, s, bl)
            if messagebox.askyesno("Imagem pronta", f"Salva em:\n{out}\n\nAplicar como papel de parede?"):
                ok, msg = set_wallpaper(out)
                messagebox.showinfo("Resultado", msg)
            self.last_results.append({"operation": "wallpaper", "path": str(out)})
        except Exception as exc:
            messagebox.showerror("Editor de imagem", str(exc))

    def _apply_existing_wallpaper(self):
        path = filedialog.askopenfilename(title="Selecionar papel de parede", filetypes=[("Imagens", "*.png *.jpg *.jpeg *.webp")])
        if not path:
            return
        if not messagebox.askyesno("Confirmar", f"Aplicar como papel de parede?\n{path}"):
            return
        ok, msg = set_wallpaper(path)
        messagebox.showinfo("Resultado", msg)
        self.last_results.append({"operation": "set_wallpaper", "ok": ok, "path": path})

    def page_profiles(self):
        self.header("PERFIS PERSONALIZADOS", "Perfis prontos: Gamer, Trabalho, Minimalista e Pessoal. Salve também os seus.")
        profiles = personalization.list_profiles()
        box = self.panel()
        box.pack(fill="both", expand=True, padx=30, pady=10)
        self.profile_var = tk.StringVar()
        for name, data in profiles.items():
            frame = tk.Frame(box, bg=PANEL)
            frame.pack(fill="x", padx=12, pady=5)
            tk.Radiobutton(frame, text=(("★ " if data["builtin"] else "✦ ") + name),
                           variable=self.profile_var, value=name, bg=PANEL, fg=TEXT,
                           selectcolor=PANEL2, activebackground=PANEL).pack(side="left")
            s = data["settings"]
            summary = ", ".join(f"{k}={v}" for k, v in list(s.items())[:4] if k != "notes")
            tk.Label(frame, text=summary, fg=MUTED, bg=PANEL, wraplength=560,
                     justify="left").pack(side="left", fill="x", expand=True)
        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=30, pady=10)
        for label, command in [
            ("APLICAR PERFIL", self._apply_profile),
            ("SALVAR PERFIL ATUAL", self._save_current_profile),
            ("NOVO PERFIL", self._new_profile),
            ("EXPORTAR PERFIS", self._export_profiles),
            ("IMPORTAR PERFIS", self._import_profiles),
            ("EXCLUIR PERSONALIZADO", self._delete_profile),
        ]:
            self.button(actions, label, command).pack(side="left", padx=3)

    def _apply_profile(self):
        name = self.profile_var.get()
        if not name:
            messagebox.showinfo("J.A.R.V.I.S.", "Selecione um perfil.")
            return
        settings = personalization.get_profile(name)
        if not messagebox.askyesno("Aplicar perfil", f"Aplicar o perfil '{name}'? Cada alteração será confirmada separadamente."):
            return
        def confirm(key, value):
            return messagebox.askyesno("Confirmar alteração", f"Aplicar {key} = {value}?")
        results = personalization.apply_settings(settings, confirm_callback=confirm)
        messagebox.showinfo("Perfil aplicado", "\n".join(f"{r['key']}: {r['message']}" for r in results)[:2500])
        self.last_results.append({"operation": "apply_profile", "profile": name, "results": results})

    def _save_current_profile(self):
        settings = personalization.current_settings()
        ProfileEditorDialog(self.root, settings=settings, on_save=lambda name, data: self._profile_saved(name, data))

    def _new_profile(self):
        ProfileEditorDialog(self.root, on_save=lambda name, data: self._profile_saved(name, data))

    def _profile_saved(self, name, data):
        try:
            personalization.save_custom_profile(name, data, overwrite=True)
        except ValueError as exc:
            messagebox.showerror("Falha", str(exc))
            return
        self.show_page("Perfis personalizados")

    def _export_profiles(self):
        path = filedialog.asksaveasfilename(title="Exportar perfis", defaultextension=".json",
                                            filetypes=[("JSON", "*.json")], initialfile="perfis_jarvis.json")
        if not path:
            return
        try:
            messagebox.showinfo("Exportado", f"Arquivo: {personalization.export_profiles(path)}")
        except Exception as exc:
            messagebox.showerror("Falha", str(exc))

    def _import_profiles(self):
        path = filedialog.askopenfilename(title="Importar perfis", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            result = personalization.import_profiles(path)
            self.show_page("Perfis personalizados")
            messagebox.showinfo("Importados", f"{len(result['imported'])} perfil(is).\n" + "\n".join(result["errors"][:5]))
        except Exception as exc:
            messagebox.showerror("Falha", str(exc))

    def _delete_profile(self):
        name = self.profile_var.get()
        if not name:
            return
        try:
            personalization.delete_custom_profile(name)
            self.show_page("Perfis personalizados")
        except ValueError as exc:
            messagebox.showerror("Falha", str(exc))

    # --- MIGRAÇÃO -----------------------------------------------------------
    def page_app_migration(self):
        self.header("MIGRAR APLICATIVOS", "No PC antigo, colete o inventário. No PC novo, leia o pacote e restaure somente o selecionado.")
        origin = self.panel()
        origin.pack(fill="x", padx=30, pady=8)
        tk.Label(origin, text="COMPUTADOR DE ORIGEM", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
        tk.Label(origin, text="Registra aplicativos APT instalados manualmente, IDs Flatpak/Snap, arquivos portáteis, cache .deb, configurações, papel de parede, perfis e atalhos.",
                 fg=TEXT, bg=PANEL, wraplength=880, justify="left").pack(anchor="w", padx=14, pady=(0, 8))
        self.package_sections = {
            "apps": tk.BooleanVar(value=True), "portable": tk.BooleanVar(value=True),
            "configs": tk.BooleanVar(value=True), "wallpaper": tk.BooleanVar(value=True),
            "profiles": tk.BooleanVar(value=True), "shortcuts": tk.BooleanVar(value=True),
        }
        sec = tk.Frame(origin, bg=PANEL)
        sec.pack(fill="x", padx=14, pady=4)
        for label, key in [("Aplicativos", "apps"), ("Portáteis", "portable"), ("Configurações", "configs"),
                           ("Papel de parede", "wallpaper"), ("Perfis", "profiles"), ("Atalhos", "shortcuts")]:
            tk.Checkbutton(sec, text=label, variable=self.package_sections[key], bg=PANEL, fg=TEXT,
                           selectcolor=PANEL2, activebackground=PANEL).pack(side="left", padx=8)
        self.button(origin, "COLETAR TUDO PARA O PACOTE", self._create_package).pack(anchor="w", padx=14, pady=(6, 12))
        self.button(origin, "GERAR ZIP DO PACOTE (PENDRIVE)", self._pack_zip).pack(anchor="w", padx=14, pady=(0, 12))

        dest = self.panel()
        dest.pack(fill="both", expand=True, padx=30, pady=8)
        tk.Label(dest, text="COMPUTADOR DE DESTINO", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 4))
        self.button(dest, "LER INVENTÁRIO DO PACOTE", self._read_package).pack(anchor="w", padx=14, pady=4)
        self.dest_choices = tk.Frame(dest, bg=PANEL)
        self.dest_choices.pack(fill="both", expand=True, padx=14, pady=8)

    def _create_package(self):
        sections = {k: v.get() for k, v in self.package_sections.items()}
        if not any(sections.values()):
            messagebox.showinfo("J.A.R.V.I.S.", "Marque ao menos uma seção.")
            return
        if not messagebox.askyesno("Coletar pacote", "Coletar as seções marcadas para a pasta perfil_migracao? Nada é desinstalado."):
            return
        try:
            result = migration_package.create_package(self.info, sections=sections)
            self.last_results.append({"operation": "create_package", "files": result["report"]["files"]})
            messagebox.showinfo("Pacote criado",
                                f"Inventário: {result['path']}\nArquivos com hash: {result['report']['files']}\n\nAvisos:\n" +
                                "\n".join(result["report"]["warnings"][:5]))
        except Exception as exc:
            messagebox.showerror("Falha ao criar pacote", str(exc))

    def _pack_zip(self):
        path = filedialog.asksaveasfilename(title="Salvar ZIP do pacote", defaultextension=".zip",
                                            filetypes=[("ZIP", "*.zip")], initialfile="pacote_jarvis_4.1.zip")
        if not path:
            return
        try:
            target = migration_package.pack_to_zip(path)
            messagebox.showinfo("ZIP pronto", f"Arquivo: {target}")
        except Exception as exc:
            messagebox.showerror("Falha", str(exc))

    def _read_package(self):
        try:
            data = migration_package.read_package()
            self.package_data = data
        except Exception as exc:
            messagebox.showerror("Pacote inválido", f"Não encontrei um pacote válido.\n\n{exc}")
            return
        for widget in self.dest_choices.winfo_children():
            widget.destroy()
        integrity = "OK" if data["_integrity_ok"] else "INVÁLIDA"
        tk.Label(self.dest_choices, text=f"Origem: {data.get('source', {}).get('hostname', '?')} — Integridade: {integrity}",
                 fg=GREEN if data["_integrity_ok"] else RED, bg=PANEL).pack(anchor="w", pady=6)
        ok_arch, arch_msg = migration_package.architecture_compatible(data)
        tk.Label(self.dest_choices, text=arch_msg, fg=GREEN if ok_arch else RED,
                 bg=PANEL, wraplength=840, justify="left").pack(anchor="w", pady=4)
        self.package_vars = {
            "apps": tk.BooleanVar(value=bool(data.get("applications"))),
            "portable": tk.BooleanVar(value=bool(data.get("applications", {}).get("portable_files"))),
            "configs": tk.BooleanVar(value=bool(data.get("config_records"))),
            "wallpaper": tk.BooleanVar(value=bool(data.get("wallpaper"))),
            "shortcuts": tk.BooleanVar(value=bool(data.get("shortcuts"))),
        }
        for label, key in [("Reinstalar aplicativos", "apps"), ("Copiar portáteis", "portable"),
                           ("Restaurar configurações", "configs"), ("Aplicar papel de parede", "wallpaper"),
                           ("Criar atalhos", "shortcuts")]:
            tk.Checkbutton(self.dest_choices, text=label, variable=self.package_vars[key], bg=PANEL,
                           fg=TEXT, selectcolor=PANEL2, activebackground=PANEL).pack(anchor="w", padx=10)
        profiles = list(data.get("profiles", {}).keys())
        self.package_profile = tk.StringVar(value=profiles[0] if profiles else "")
        if profiles:
            ttk.Combobox(self.dest_choices, textvariable=self.package_profile, values=["(nenhum)"] + profiles,
                         state="readonly", width=30).pack(anchor="w", padx=10, pady=6)
        self.button(self.dest_choices, "APLICAR SELEÇÃO NO PC ATUAL", self._apply_package).pack(anchor="e", pady=12)

    def _apply_package(self):
        if not self.package_data:
            return
        selections = {k: v.get() for k, v in self.package_vars.items()}
        profile = self.package_profile.get() if hasattr(self, "package_profile") else ""
        selections["profiles"] = profile if profile and profile != "(nenhum)" else False
        if not any(selections.values()):
            messagebox.showinfo("J.A.R.V.I.S.", "Marque ao menos uma seção para aplicar.")
            return
        if not messagebox.askyesno("Confirmar migração", "Somente as seções marcadas serão aplicadas. Instalações exigem autorização e podem precisar de internet."):
            return
        installed = {x["id"] for x in self.catalog if applications.installed_status(x) == "instalado"}

        def task():
            return migration_package.apply_package(self.package_data, selections, installed)
        self.runner.start([("Aplicar pacote de migração", task)])
        self.show_page("Gerenciador de instalações")

    def page_collect(self):
        self.header("COPIAR CONFIGURAÇÕES", "Todos os aplicativos com regras de migração. Dados sensíveis são excluídos por padrão.")
        cards_data = config_rules.analyze_all(self.catalog)
        self.config_vars = {}
        holder = tk.Frame(self.content, bg=BG)
        holder.pack(fill="both", expand=True, padx=28, pady=6)
        canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        self.apps_canvas = canvas
        scroll = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        for index, card_data in enumerate(cards_data):
            row, col = divmod(index, 2)
            inner.columnconfigure(col, weight=1)
            card = self.panel(inner)
            card.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
            head = tk.Frame(card, bg=PANEL)
            head.pack(fill="x", padx=12, pady=(10, 2))
            enabled = card_data["status"] == "DISPONIVEL"
            var = tk.BooleanVar(value=False)
            self.config_vars[card_data["app_id"]] = var
            check = tk.Checkbutton(head, variable=var, bg=PANEL, fg=CYAN,
                                   selectcolor=PANEL2, activebackground=PANEL)
            if not enabled:
                check.config(state="disabled")
            check.pack(side="left")
            tk.Label(head, text=card_data["name"], font=("Segoe UI", 10, "bold"),
                     fg=TEXT, bg=PANEL, wraplength=320, justify="left").pack(side="left", fill="x", expand=True)
            tk.Label(head, text=STATUS_LABELS.get(card_data["status"], card_data["status"]),
                     fg=STATUS_COLORS.get(card_data["status"], MUTED), bg=PANEL,
                     font=("Segoe UI", 8, "bold")).pack(side="right")
            paths = ", ".join(card_data["paths"]) or "— nenhuma regra cadastrada —"
            tk.Label(card, text="Pastas: " + paths, fg=MUTED, bg=PANEL,
                     wraplength=450, justify="left").pack(anchor="w", padx=12, pady=2)
            size_mb = card_data["size"] / (1024 * 1024)
            tk.Label(card, text=f"Arquivos: {card_data['files']} • Tamanho estimado: {size_mb:.2f} MB",
                     fg=TEXT, bg=PANEL, font=("Segoe UI", 8)).pack(anchor="w", padx=12, pady=2)
            foot = tk.Frame(card, bg=PANEL)
            foot.pack(fill="x", padx=12, pady=(2, 10))
            self.button(foot, "Ver arquivos", lambda x=card_data: self._preview_config(x)).pack(side="left", padx=3)
            self.button(foot, "Adicionar/editar regra",
                        lambda x=card_data: self._edit_rule(x)).pack(side="left", padx=3)
        inner.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))
        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=28, pady=8)
        self.button(actions, "Selecionar todos DISPONÍVEIS", self._select_available).pack(side="left", padx=3)
        self.button(actions, "Desmarcar todos", lambda: [v.set(False) for v in self.config_vars.values()]).pack(side="left", padx=3)
        self.button(actions, "Exportar configurações", self._export_configs).pack(side="left", padx=3)
        self.button(actions, "COLETAR SELECIONADOS", self.do_collect).pack(side="right", padx=4)

    def _select_available(self):
        for app_id, var in self.config_vars.items():
            var.set(config_rules.get_rules().get(app_id) is not None and
                    any(config_rules.iter_config_files(app_id, config_rules.get_rules()[app_id])))

    def _preview_config(self, card):
        rule = config_rules.get_rules().get(card["app_id"])
        if not rule:
            messagebox.showinfo("Sem regra", "Cadastre uma regra para este aplicativo.")
            return
        files = [str(path.relative_to(home()))
                 for path, _ in config_rules.iter_config_files(card["app_id"], rule)]
        messagebox.showinfo("Arquivos que serão copiados",
                            f"{len(files)} arquivo(s):\n\n" + "\n".join(files[:40]))

    def _edit_rule(self, card):
        rule = config_rules.get_rules().get(card["app_id"], {})
        def save(app_id, data):
            config_rules.add_rule(app_id, data["paths"], data["exclude"])
            self.show_page("Copiar configurações")
        RulesEditorDialog(self.root, card["app_id"], rule, on_save=save)

    def do_collect(self):
        ids = [app_id for app_id, var in self.config_vars.items() if var.get()]
        if not ids:
            messagebox.showinfo("J.A.R.V.I.S.", "Selecione ao menos um aplicativo DISPONÍVEL.")
            return
        estimate = migration.estimate_selection(ids)
        if not messagebox.askyesno("Confirmar coleta",
                                   f"{estimate['files']} arquivo(s), {estimate['bytes'] / (1024*1024):.2f} MB.\n\nCopiar para perfil_migracao?"):
            return
        try:
            result = migration.collect(ids, self.info)
            self.last_config_records = result["records"]
            self.last_results.append({"operation": "collect", "count": result["count"]})
            messagebox.showinfo("Coleta concluída", f"{result['count']} arquivo(s).\nManifesto: {result['manifest']}")
        except Exception as exc:
            messagebox.showerror("Falha na coleta", str(exc))

    def _export_configs(self):
        path = filedialog.asksaveasfilename(title="Exportar configurações", defaultextension=".json",
                                            filetypes=[("JSON", "*.json")], initialfile="configuracoes_jarvis.json")
        if not path:
            return
        try:
            target = migration.export_configs(path, self.last_config_records,
                                              {"source": self.info} if self.last_config_records is not None else None)
            messagebox.showinfo("Exportado", f"Arquivo: {target}")
        except Exception as exc:
            messagebox.showerror("Falha", str(exc))

    def page_restore(self):
        self.header("RESTAURAR PERFIL", "Valida manifesto/SHA-256, preserva arquivos existentes e permite aplicar um pacote completo.")
        box = self.panel()
        box.pack(fill="x", padx=30, pady=8)
        tk.Label(box, text="CONFIGURAÇÕES COLETADAS", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18, pady=(12, 4))
        try:
            data, records = migration.inspect_restore()
        except Exception as exc:
            tk.Label(box, text=f"Perfil indisponível: {exc}", fg=YELLOW, bg=PANEL).pack(anchor="w", padx=18, pady=8)
            records = []
        if records:
            tk.Label(box, text=f'Origem: {data.get("source", {}).get("hostname", "?")} • {len(records)} arquivo(s)',
                     fg=TEXT, bg=PANEL).pack(anchor="w", padx=18)
            self.restore_vars = {}
            frame = tk.Frame(box, bg=PANEL)
            frame.pack(fill="x", padx=18, pady=6)
            for index, record in enumerate(records):
                var = tk.BooleanVar(value=record["valid"])
                self.restore_vars[index] = var
                label = f'{record["app_id"]} | {record["restore_path"]} | {"SHA-256 OK" if record["valid"] else "INTEGRIDADE INVÁLIDA"}'
                tk.Checkbutton(frame, text=label, variable=var, bg=PANEL,
                               fg=GREEN if record["valid"] else RED,
                               selectcolor=PANEL2, activebackground=PANEL).pack(anchor="w", padx=8)
            self.button(box, "RESTAURAR CONFIGURAÇÕES MARCADAS",
                        lambda: self._do_restore(records)).pack(anchor="w", padx=18, pady=(4, 12))
        tk.Label(box, text="PACOTE COMPLETO", fg=CYAN, bg=PANEL,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=18, pady=(6, 4))
        self.button(box, "ABRIR MIGRAÇÃO DE APLICATIVOS",
                    lambda: self.show_page("Migrar aplicativos")).pack(anchor="w", padx=18, pady=(0, 12))

    def _do_restore(self, records):
        chosen = [r for i, r in enumerate(records) if self.restore_vars[i].get()]
        if not chosen:
            return
        installed = {x["id"] for x in self.catalog if applications.installed_status(x) == "instalado"}
        if not messagebox.askyesno("Confirmar", f"Restaurar {len(chosen)} arquivo(s)? Conflitos serão preservados."):
            return
        result = migration.restore(chosen, installed)
        messagebox.showinfo("Resultado", "\n".join(f'{r["restore_path"]}: {s}' for r, s in result)[:3500])
        self.last_results.append({"operation": "restore", "results": [s for _, s in result]})

    # --- FERRAMENTAS --------------------------------------------------------
    def page_shortcuts(self):
        self.header("ATALHOS", "Cartões em duas colunas: selecione quantos desejar e crie todos os atalhos de uma vez.")
        box = self.panel()
        box.pack(fill="x", padx=30, pady=8)
        name, cmd, url = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for label, var in [("Nome do atalho", name), ("Comando / executável", cmd), ("URL HTTPS", url)]:
            tk.Label(box, text=label, fg=MUTED, bg=PANEL).pack(anchor="w", padx=14, pady=(9, 2))
            tk.Entry(box, textvariable=var, bg=PANEL2, fg=TEXT,
                     insertbackground=TEXT, relief="flat").pack(fill="x", padx=14, ipady=7)
        own = tk.Frame(box, bg=PANEL)
        own.pack(fill="x", padx=14, pady=(4, 12))
        self.button(own, "CRIAR ESTE ATALHO",
                    lambda: self._do_shortcut(name.get(), cmd.get(), url.get())).pack(side="left", padx=4)
        self.button(own, "CRIAR ÍCONE DO J.A.R.V.I.S. NO DESKTOP",
                    self._create_jarvis_icon).pack(side="left", padx=4)

        holder = tk.Frame(self.content, bg=BG)
        holder.pack(fill="both", expand=True, padx=30, pady=6)
        canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        self.apps_canvas = canvas
        scroll = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        data = safe_load_json(shortcuts_path())
        items = list(data.get("online", [])) + list(data.get("custom", []))
        self.shortcut_vars = []
        for index, item in enumerate(items):
            row, col = divmod(index, 2)
            inner.columnconfigure(col, weight=1)
            card = self.panel(inner)
            card.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
            head = tk.Frame(card, bg=PANEL)
            head.pack(fill="x", padx=12, pady=(10, 2))
            var = tk.BooleanVar(value=False)
            self.shortcut_vars.append((var, item))
            tk.Checkbutton(head, variable=var, bg=PANEL, fg=CYAN,
                           selectcolor=PANEL2, activebackground=PANEL).pack(side="left")
            tk.Label(head, text=item.get("name", ""), font=("Segoe UI", 10, "bold"),
                     fg=TEXT, bg=PANEL, wraplength=330, justify="left").pack(side="left", fill="x", expand=True)
            tk.Label(card, text=item.get("url", ""), fg=MUTED, bg=PANEL,
                     wraplength=450, justify="left").pack(anchor="w", padx=12, pady=(2, 4))
            self.button(card, "Criar este",
                        lambda x=item: self._do_shortcut(x.get("name", ""), "", x.get("url", ""))).pack(
                            anchor="w", padx=12, pady=(0, 10))
        inner.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=30, pady=8)
        self.button(actions, "Selecionar todos",
                    lambda: [v.set(True) for v, _ in self.shortcut_vars]).pack(side="left", padx=3)
        self.button(actions, "Desmarcar todos",
                    lambda: [v.set(False) for v, _ in self.shortcut_vars]).pack(side="left", padx=3)
        self.button(actions, "CRIAR ATALHOS SELECIONADOS", self._create_shortcuts_bulk).pack(side="right", padx=4)

    def _create_shortcuts_bulk(self):
        chosen = [item for var, item in self.shortcut_vars if var.get()]
        if not chosen:
            messagebox.showinfo("J.A.R.V.I.S.", "Selecione ao menos um atalho.")
            return
        if not messagebox.askyesno("Criar atalhos",
                                   f"Criar {len(chosen)} atalho(s) na Área de Trabalho?\nAtalhos existentes serão mantidos."):
            return
        results = create_shortcuts_bulk(chosen)
        ok = sum(1 for r in results if r["ok"])
        details = [f"{'✓' if r['ok'] else '✗'} {r['name']}: {r['message']}" for r in results]
        self.last_results.append({"operation": "bulk_shortcuts",
                                  "requested": len(chosen), "created": ok, "results": results})
        messagebox.showinfo("Atalhos", f"{ok}/{len(chosen)} atalho(s) pronto(s).\n\n" + "\n".join(details[:30]))

    def _create_jarvis_icon(self):
        try:
            result = jarvis_launcher.create_launcher()
        except Exception as exc:
            messagebox.showerror("Não foi possível criar o ícone", str(exc))
            return
        self.last_results.append({"operation": "jarvis_launcher", **result})
        messagebox.showinfo("Ícone do J.A.R.V.I.S.", result["message"])

    def _do_shortcut(self, n, c, u):
        try:
            path = create_shortcut(n, c, u)
            messagebox.showinfo("Atalho criado", f"Arquivo: {path}")
            self.last_results.append({"operation": "shortcut", "path": str(path)})
        except Exception as exc:
            messagebox.showerror("Não foi possível criar", str(exc))

    def page_diagnostics(self):
        self.header("DIAGNÓSTICO DO COMPUTADOR", "Informações locais usadas para avaliar compatibilidade de instalações e migrações.")
        diag = inspect_diagnostics()
        box = self.panel()
        box.pack(fill="both", expand=True, padx=30, pady=10)
        rows = [
            ("Distribuição", diag["distribution"]), ("Versão", diag["version"]),
            ("Arquitetura", diag["architecture"]), ("Kernel", diag["kernel"]),
            ("Processador", diag["cpu"]), ("Núcleos", diag["cpu_cores"]),
            ("Memória RAM", f'{diag["memory"]["total_gb"]} GB total / {diag["memory"]["available_gb"]} GB disponível'),
            ("Armazenamento", f'{diag["storage"]["total_gb"]} GB total / {diag["storage"]["free_gb"]} GB livre'),
            ("Ambiente gráfico", f'{diag["desktop"]["desktop"]} ({diag["desktop"]["session"]})'),
            ("Python / Tkinter", f'{diag["python"]} / OK'),
            ("Compatibilidade", f'{diag["compatibility"]["level"]} — {diag["compatibility"]["message"]}'),
        ]
        labels = {"apt-get": "APT", "flatpak": "Flatpak", "snap": "Snap", "dpkg-query": "dpkg",
                  "pkexec": "pkexec", "dnf": "DNF", "pacman": "Pacman", "pip3": "pip3"}
        managers = ", ".join(f'{labels.get(k, k)}: {"sim" if v else "não"}' for k, v in diag["package_managers"].items())
        rows.append(("Gerenciadores", managers))
        for key, value in rows:
            frame = tk.Frame(box, bg=PANEL)
            frame.pack(fill="x", padx=14, pady=4)
            tk.Label(frame, text=key, fg=CYAN, bg=PANEL, font=("Segoe UI", 9, "bold"),
                     width=20, anchor="w").pack(side="left")
            tk.Label(frame, text=str(value), fg=TEXT, bg=PANEL,
                     wraplength=740, justify="left").pack(side="left", fill="x", expand=True)
        self.button(self.content, "REVALIDAR SISTEMA", self.refresh_info).pack(anchor="w", padx=30, pady=10)

    def page_logs(self):
        self.header("GERENCIADOR DE INSTALAÇÕES", "Acompanhe tarefas em segundo plano.")
        self.log = tk.Text(self.content, bg="#06101B", fg="#BDEEFF",
                           insertbackground=TEXT, relief="flat", wrap="word")
        self.log.pack(fill="both", expand=True, padx=30, pady=10)
        self.button(self.content, "SOLICITAR CANCELAMENTO SEGURO", self.runner.cancel).pack(anchor="e", padx=30, pady=8)

    def _poll(self):
        while not self.runner.events.empty():
            ev = self.runner.events.get()
            if hasattr(self, "log") and self.log.winfo_exists():
                self.log.insert("end", str(ev) + "\n")
                self.log.see("end")
            if ev[0] == "error":
                messagebox.showerror(f"Erro: {ev[1]}", str(ev[2]))
                self.last_results.append({"operation": "task", "name": ev[1], "ok": False, "error": str(ev[2])})
            elif ev[0] == "done" and isinstance(ev[2], dict):
                result = ev[2]
                self.last_results.append({"operation": "task_result", "name": ev[1], **result})
                if not result.get("ok"):
                    messagebox.showerror(f"Falha: {ev[1]}", result.get("message", "Erro sem detalhes."))
                elif result.get("launched"):
                    messagebox.showinfo(f"Instalador iniciado: {ev[1]}", result.get("message", ""))
                elif result.get("shortcut_error"):
                    messagebox.showwarning(f"Instalado sem ícone: {ev[1]}", result.get("message", ""))
                else:
                    messagebox.showinfo(f"Concluído: {ev[1]}", result.get("message", "Operação concluída."))
            elif ev[0] == "finished" and hasattr(self, "log") and self.log.winfo_exists():
                self.log.insert("end", "\nTodas as tarefas foram processadas.\n")
        self.root.after(150, self._poll)

    def page_reports(self):
        self.header("HISTÓRICO E RELATÓRIOS", "Histórico local de operações e geração de relatórios em JSON/TXT.")
        text = tk.Text(self.content, bg="#06101B", fg="#BDEEFF", relief="flat", wrap="word", height=16)
        text.pack(fill="both", expand=True, padx=30, pady=10)
        for entry in self.last_results[-60:]:
            text.insert("end", json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        text.config(state="disabled")
        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", padx=30, pady=8)
        self.button(actions, "GERAR RELATÓRIO", self.make_report).pack(side="left", padx=4)
        self.button(actions, "ABRIR PASTA DE RELATÓRIOS", self._open_reports_dir).pack(side="left", padx=4)

    def _open_reports_dir(self):
        folder = str(app_root() / "relatorios")
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                __import__("subprocess").Popen(["xdg-open", folder])
        except Exception as exc:
            messagebox.showerror("Falha", str(exc))

    def make_report(self):
        data = {
            "version": "4.1",
            "computer": self.info,
            "selected_applications": [x["name"] for x in selected_items(self.catalog, self.selected_apps)],
            "recent_operations": self.last_results,
            "notes": "Relatório local. Itens não executados não são declarados como concluídos.",
        }
        try:
            json_path, txt_path = save_report(data)
            messagebox.showinfo("Relatório gerado", f"JSON: {json_path}\nTXT: {txt_path}")
        except Exception as exc:
            messagebox.showerror("Erro", str(exc))
