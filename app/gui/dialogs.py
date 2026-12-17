"""Dialogs reutilizáveis do Zorin J.A.R.V.I.S. 4.1."""
import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path

from app.core.paths import catalogo_dir
from app.services import ai_assistant, ai_config, catalog, config_rules, personalization

BG = "#071321"
PANEL = "#0D2032"
PANEL2 = "#102A40"
CYAN = "#42D9F5"
TEXT = "#D9EDF7"
MUTED = "#88A9BA"
GREEN = "#63E6BE"
RED = "#FF8585"


def _window(parent, title, width=640, height=560):
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=BG)
    win.transient(parent)
    win.geometry(f"{width}x{height}")
    win.resizable(True, True)
    try:
        icon = catalogo_dir() / "jarvis_icon.png"
        if icon.is_file():
            win._jarvis_icon = tk.PhotoImage(file=str(icon))
            win.iconphoto(True, win._jarvis_icon)
    except Exception:
        pass
    return win


def _label(parent, text, **kwargs):
    return tk.Label(parent, text=text, bg=kwargs.pop("bg", BG), fg=kwargs.pop("fg", MUTED),
                    font=kwargs.pop("font", ("Segoe UI", 9)), **kwargs)


def _entry(parent, variable, width=None):
    return tk.Entry(parent, textvariable=variable, bg=PANEL2, fg=TEXT,
                    insertbackground=TEXT, relief="flat", width=width)


def _button(parent, text, command):
    return tk.Button(parent, text=text, command=command, bg="#12364D", fg=CYAN,
                     activebackground="#1B536D", activeforeground="white",
                     relief="flat", padx=12, pady=7, cursor="hand2")


class AppEditorDialog:
    """Adicionar/editar aplicativo. Nunca aceita campos de comando."""

    def __init__(self, parent, app=None, on_save=None):
        self.app = app or {}
        self.on_save = on_save
        self.win = _window(parent, "J.A.R.V.I.S. — Aplicativo", 700, 620)
        self.vars = {
            key: tk.StringVar(value=str(self.app.get(key, "")))
            for key in ("id", "name", "category", "method", "description", "package",
                        "flatpak_id", "snap_id", "download_url", "download_page",
                        "github_latest", "install_note", "source_url")
        }
        self.no_desktop = tk.BooleanVar(value=bool(self.app.get("no_desktop")))
        _label(self.win, "CADASTRO DE APLICATIVO", fg=CYAN,
               font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        _label(self.win, "Somente identificadores oficiais. Comandos e scripts são recusados.").pack(anchor="w", padx=20, pady=(0, 12))
        form = tk.Frame(self.win, bg=BG)
        form.pack(fill="both", expand=True, padx=20)
        fields = [
            ("ID (slug)", "id"), ("Nome", "name"), ("Categoria", "category"),
            ("Método (apt/apt_repo/flatpak/snap/appimage/assisted)", "method"),
            ("Descrição", "description"), ("Pacote APT", "package"),
            ("ID Flatpak", "flatpak_id"), ("ID Snap", "snap_id"),
            ("URL download AppImage", "download_url"), ("Página oficial", "download_page"),
            ("API GitHub releases", "github_latest"), ("Observações de instalação", "install_note"),
            ("Página do projeto", "source_url"),
        ]
        for row, (label, key) in enumerate(fields):
            _label(form, label).grid(row=row, column=0, sticky="w", pady=4)
            _entry(form, self.vars[key]).grid(row=row, column=1, sticky="ew", pady=4, ipady=4)
        form.columnconfigure(1, weight=1)
        tk.Checkbutton(form, text="Sem ícone de desktop (componente/web)", variable=self.no_desktop,
                       bg=BG, fg=TEXT, selectcolor=PANEL2, activebackground=BG).grid(row=len(fields), column=1, sticky="w", pady=8)
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", padx=20, pady=16)
        _button(bar, "Cancelar", self.win.destroy).pack(side="right", padx=5)
        _button(bar, "Salvar", self._save).pack(side="right", padx=5)

    def _save(self):
        data = {k: v.get().strip() for k, v in self.vars.items()}
        data = {k: v for k, v in data.items() if v}
        data["no_desktop"] = self.no_desktop.get()
        if self.app.get("id") and data.get("id") != self.app["id"]:
            data["id"] = self.app["id"]
        try:
            clean = catalog.validate_app(data)
        except ValueError as exc:
            messagebox.showerror("Dados inválidos", str(exc), parent=self.win)
            return
        if callable(self.on_save):
            try:
                self.on_save(clean)
            except ValueError as exc:
                messagebox.showerror("Não foi possível salvar", str(exc), parent=self.win)
                return
        self.win.destroy()


class RulesEditorDialog:
    """Cadastro de regras de migração para um aplicativo do catálogo."""

    def __init__(self, parent, app_id, rule=None, on_save=None):
        self.app_id = app_id
        self.on_save = on_save
        rule = rule or {}
        self.win = _window(parent, f"J.A.R.V.I.S. — Regras de {app_id}", 640, 520)
        _label(self.win, f"REGRAS DE CONFIGURAÇÃO — {app_id}", fg=CYAN,
               font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        _label(self.win, "Um caminho por linha, relativo à HOME. Dados sensíveis são excluídos automaticamente.").pack(anchor="w", padx=20)
        _label(self.win, "Pastas que serão copiadas:", fg=TEXT).pack(anchor="w", padx=20, pady=(12, 2))
        self.paths = tk.Text(self.win, height=9, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.paths.pack(fill="both", padx=20)
        self.paths.insert("1.0", "\n".join(rule.get("paths", [])))
        _label(self.win, "Exclusões adicionais (um padrão por linha):", fg=TEXT).pack(anchor="w", padx=20, pady=(10, 2))
        self.excludes = tk.Text(self.win, height=6, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.excludes.pack(fill="both", padx=20)
        self.excludes.insert("1.0", "\n".join(rule.get("exclude", [])))
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", padx=20, pady=14)
        _button(bar, "Cancelar", self.win.destroy).pack(side="right", padx=5)
        _button(bar, "Salvar regra", self._save).pack(side="right", padx=5)

    def _save(self):
        paths = [x.strip() for x in self.paths.get("1.0", "end").splitlines() if x.strip()]
        excludes = [x.strip() for x in self.excludes.get("1.0", "end").splitlines() if x.strip()]
        try:
            app_id, rule = config_rules.validate_rule(self.app_id, paths, excludes)
            if callable(self.on_save):
                self.on_save(app_id, rule)
        except ValueError as exc:
            messagebox.showerror("Regra inválida", str(exc), parent=self.win)
            return
        self.win.destroy()


class AIDialog:
    """Modalidade A + B: prompt pronto, copiar, importar JSON e API opcional."""

    def __init__(self, parent, on_approve):
        self.on_approve = on_approve
        self.win = _window(parent, "J.A.R.V.I.S. — Adicionar aplicativos com IA", 820, 700)
        _label(self.win, "ASSISTENTE DE IA — ADICIONAR APLICATIVOS", fg=CYAN,
               font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        _label(self.win, "A IA apenas sugere dados. Nenhum comando é executado. Você revisa e aprova antes da importação.").pack(anchor="w", padx=20, pady=(0, 10))

        _label(self.win, "Aplicativos desejados:", fg=TEXT).pack(anchor="w", padx=20)
        self.request = tk.Text(self.win, height=4, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.request.pack(fill="x", padx=20)
        self.request.insert("1.0", "Ex.: GIMP, VLC, Visual Studio Code")
        self.request.bind("<KeyRelease>", lambda e: self._refresh_prompt())

        _label(self.win, "Prompt pronto para copiar:", fg=TEXT).pack(anchor="w", padx=20, pady=(10, 2))
        self.prompt = tk.Text(self.win, height=13, bg="#06101B", fg="#BDEEFF", insertbackground=TEXT, relief="flat")
        self.prompt.pack(fill="both", padx=20)
        self._refresh_prompt()

        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", padx=20, pady=12)
        _button(bar, "Copiar prompt", self._copy_prompt).pack(side="left", padx=4)
        _button(bar, "Importar JSON", self._import_json).pack(side="left", padx=4)
        _button(bar, "Gerar com API (opcional)", self._call_api).pack(side="left", padx=4)
        _button(bar, "Configurar API", self._configure_api).pack(side="left", padx=4)
        _button(bar, "Fechar", self.win.destroy).pack(side="right", padx=4)

        _label(self.win, "Configuração atual:", fg=TEXT).pack(anchor="w", padx=20, pady=(4, 2))
        cfg = ai_config.public_config()
        status = "API configurada" if ai_config.is_configured() else "Modo prompt (sem API)"
        _label(self.win, f"{status} — endpoint: {cfg['endpoint']} — modelo: {cfg['model']} — chave: {cfg['api_key'] or 'não informada'}").pack(anchor="w", padx=20)

    def _refresh_prompt(self):
        text = ai_assistant.build_prompt(self.request.get("1.0", "end").strip())
        self.prompt.delete("1.0", "end")
        self.prompt.insert("1.0", text)

    def _copy_prompt(self):
        self.win.clipboard_clear()
        self.win.clipboard_append(self.prompt.get("1.0", "end"))
        messagebox.showinfo("Prompt copiado", "Cole o prompt em sua IA generativa e depois use 'Importar JSON'.", parent=self.win)

    def _import_json(self):
        path = filedialog.askopenfilename(title="JSON sugerido pela IA",
                                          filetypes=[("JSON", "*.json"), ("Todos", "*.*")], parent=self.win)
        if not path:
            return
        try:
            from app.core.security import safe_load_json
            result = ai_assistant.validate_ai_response(safe_load_json(path))
        except Exception as exc:
            messagebox.showerror("JSON inválido", str(exc), parent=self.win)
            return
        self._review(result)

    def _call_api(self):
        try:
            result = ai_assistant.ask_ai(self.request.get("1.0", "end").strip())
        except Exception as exc:
            messagebox.showerror("Falha na IA", str(exc), parent=self.win)
            return
        self._review(result)

    def _configure_api(self):
        AIConfigDialog(self.win)

    def _review(self, result):
        accepted = result["accepted"]
        if not accepted:
            details = "\n".join(f"{x['item']}: {x['reason']}" for x in result["rejected"][:10])
            messagebox.showwarning("Nada aprovado", "Nenhum aplicativo passou na validação de segurança.\n\n" + details, parent=self.win)
            return
        win = _window(self.win, "Revisão das sugestões da IA", 620, 520)
        _label(win, "Revise e marque o que deseja importar:", fg=CYAN,
               font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=18, pady=14)
        vars_ = []
        for app in accepted:
            var = tk.BooleanVar(value=True)
            vars_.append((var, app))
            text = f"{app['name']} — {app['method']} — {app.get('package') or app.get('flatpak_id') or app.get('snap_id') or app.get('download_url', '')}"
            tk.Checkbutton(win, text=text, variable=var, bg=BG, fg=TEXT,
                           selectcolor=PANEL2, activebackground=BG).pack(anchor="w", padx=20, pady=2)
        warnings = result.get("warnings", [])
        if warnings:
            _label(win, "Avisos:\n" + "\n".join("• " + w for w in warnings[:8]),
                   fg="#F5C66A", justify="left", wraplength=560).pack(anchor="w", padx=20, pady=10)

        def approve():
            chosen = [app for var, app in vars_ if var.get()]
            if not chosen:
                win.destroy()
                return
            if not messagebox.askyesno("Confirmar importação",
                                       f"Adicionar {len(chosen)} aplicativo(s) ao catálogo?\nNenhum comando será executado.", parent=win):
                return
            try:
                self.on_approve(chosen)
            except Exception as exc:
                messagebox.showerror("Falha na importação", str(exc), parent=win)
                return
            messagebox.showinfo("Importação concluída", f"{len(chosen)} aplicativo(s) adicionados ao catálogo.", parent=win)
            win.destroy()

        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=18, pady=14)
        _button(bar, "Cancelar", win.destroy).pack(side="right", padx=5)
        _button(bar, "Aprovar e importar", approve).pack(side="right", padx=5)


class AIConfigDialog:
    """Configuração opcional da API. Chave salva com permissão restrita."""

    def __init__(self, parent):
        self.win = _window(parent, "J.A.R.V.I.S. — Configuração da API de IA", 620, 380)
        cfg = ai_config.load_config()
        self.endpoint = tk.StringVar(value=cfg.get("endpoint", ""))
        self.model = tk.StringVar(value=cfg.get("model", ""))
        self.key = tk.StringVar(value="")
        self.enabled = tk.BooleanVar(value=bool(cfg.get("enabled")))
        _label(self.win, "INTEGRAÇÃO DIRETA (OPCIONAL)", fg=CYAN,
               font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        _label(self.win, "A chave fica em ~/.config/zorin-jarvis/ai_config.json (0600) e nunca aparece em logs.").pack(anchor="w", padx=20)
        form = tk.Frame(self.win, bg=BG)
        form.pack(fill="both", padx=20, pady=12)
        for row, (label, var, show) in enumerate([
            ("Endpoint", self.endpoint, None), ("Modelo", self.model, None),
            ("Chave de API", self.key, "*"),
        ]):
            _label(form, label).grid(row=row, column=0, sticky="w", pady=6)
            entry = _entry(form, var)
            if show:
                entry.config(show=show)
            entry.grid(row=row, column=1, sticky="ew", pady=6, ipady=4)
        form.columnconfigure(1, weight=1)
        tk.Checkbutton(form, text="Habilitar integração direta", variable=self.enabled,
                       bg=BG, fg=TEXT, selectcolor=PANEL2, activebackground=BG).grid(row=3, column=1, sticky="w", pady=8)
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", padx=20, pady=12)
        _button(bar, "Cancelar", self.win.destroy).pack(side="right", padx=5)
        _button(bar, "Salvar", self._save).pack(side="right", padx=5)
        _button(bar, "Limpar chave", self._clear).pack(side="left", padx=5)

    def _save(self):
        try:
            path = ai_config.save_config(self.endpoint.get(), self.model.get(), self.key.get(), self.enabled.get())
        except ValueError as exc:
            messagebox.showerror("Configuração inválida", str(exc), parent=self.win)
            return
        messagebox.showinfo("Configuração salva", f"Arquivo privado: {path}", parent=self.win)
        self.win.destroy()

    def _clear(self):
        ai_config.clear_config()
        messagebox.showinfo("Chave removida", "Configuração de IA removida. O modo prompt continua disponível.", parent=self.win)
        self.win.destroy()


class ProfileEditorDialog:
    """Editor de perfil de aparência."""

    def __init__(self, parent, settings=None, on_save=None):
        self.on_save = on_save
        self.win = _window(parent, "J.A.R.V.I.S. — Perfil de aparência", 560, 520)
        settings = settings or {}
        self.vars = {
            key: tk.StringVar(value=str(settings.get(key, "")))
            for key in ("name", "theme", "accent", "icon_theme", "cursor", "font", "dock_icon_size")
        }
        self.dock = tk.BooleanVar(value=bool(settings.get("dock_autohide", False)))
        _label(self.win, "PERSONALIZAÇÃO", fg=CYAN, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=20, pady=(18, 4))
        form = tk.Frame(self.win, bg=BG)
        form.pack(fill="both", padx=20)
        rows = [
            ("Nome do perfil", "name"), ("Tema (dark/light)", "theme"),
            ("Cor de destaque", "accent"), ("Tema de ícones", "icon_theme"),
            ("Cursor", "cursor"), ("Fonte", "font"), ("Tamanho do dock (16-128)", "dock_icon_size"),
        ]
        for row, (label, key) in enumerate(rows):
            _label(form, label).grid(row=row, column=0, sticky="w", pady=5)
            _entry(form, self.vars[key]).grid(row=row, column=1, sticky="ew", pady=5, ipady=4)
        form.columnconfigure(1, weight=1)
        tk.Checkbutton(form, text="Ocultar dock automaticamente", variable=self.dock,
                       bg=BG, fg=TEXT, selectcolor=PANEL2, activebackground=BG).grid(row=len(rows), column=1, sticky="w", pady=8)
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill="x", padx=20, pady=14)
        _button(bar, "Cancelar", self.win.destroy).pack(side="right", padx=5)
        _button(bar, "Salvar perfil", self._save).pack(side="right", padx=5)

    def _save(self):
        name = self.vars["name"].get().strip()
        settings = {
            "theme": self.vars["theme"].get().strip() or "dark",
            "accent": self.vars["accent"].get().strip() or "blue",
            "icon_theme": self.vars["icon_theme"].get().strip() or "Yaru",
            "cursor": self.vars["cursor"].get().strip() or "Yaru",
            "font": self.vars["font"].get().strip() or "Ubuntu 11",
            "dock_icon_size": self.vars["dock_icon_size"].get().strip() or "48",
            "dock_autohide": self.dock.get(),
        }
        try:
            settings = personalization.validate_settings(settings)
            if callable(self.on_save):
                self.on_save(name, settings)
        except ValueError as exc:
            messagebox.showerror("Perfil inválido", str(exc), parent=self.win)
            return
        self.win.destroy()
