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
    except PermissionError as e:
        r=tk.Tk(); r.withdraw(); messagebox.showerror("J.A.R.V.I.S. — Segurança",str(e)); r.destroy(); return 2
    from app.gui.dashboard import JarvisApp
    root=tk.Tk()
    JarvisApp(root)
    root.mainloop()
    return 0
if __name__=="__main__":
    raise SystemExit(main())
