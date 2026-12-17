"""Ponto de entrada do Zorin J.A.R.V.I.S. 4.1."""
VERSION = "4.1"


def main():
    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        print("Tkinter não está instalado. No Ubuntu/Zorin: sudo apt install python3-tk")
        return 2

    from app.core.security import ensure_not_root
    try:
        ensure_not_root()
    except PermissionError as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("J.A.R.V.I.S. — Segurança", str(exc))
        root.destroy()
        return 2

    # Validação de imports antes de abrir a janela: falhas aparecem com clareza.
    try:
        from app.gui.dashboard import JarvisApp  # noqa: F401
    except Exception as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("J.A.R.V.I.S. — Falha de inicialização",
                             f"Não foi possível carregar os módulos:\n{exc}")
        root.destroy()
        return 3

    root = tk.Tk()
    JarvisApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
