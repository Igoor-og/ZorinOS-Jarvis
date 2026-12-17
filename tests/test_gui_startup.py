"""Verificação de inicialização da interface e da lógica de seleção."""
import os
import unittest
from unittest.mock import patch

from app.gui.dashboard import selected_items


class GuiStartupTests(unittest.TestCase):
    def test_selected_items_logic(self):
        catalog = [
            {"id": "a", "name": "A"},
            {"id": "b", "name": "B"},
            {"id": "c", "name": "C"},
        ]
        class Var:
            def __init__(self, value):
                self.value = value
            def get(self):
                return self.value
        selected = {"a": Var(True), "b": Var(False)}
        self.assertEqual([x["id"] for x in selected_items(catalog, selected)], ["a"])
        selected["b"].value = True
        self.assertEqual([x["id"] for x in selected_items(catalog, selected)], ["a", "b"])
        self.assertEqual(selected_items(catalog, {}), [])

    @unittest.skipIf(os.name != "nt" and not os.environ.get("DISPLAY"),
                     "Requer servidor gráfico (DISPLAY) em Linux.")
    def test_interface_starts_without_errors(self):
        import tkinter as tk
        from app.gui.dashboard import JarvisApp
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("app.gui.dashboard.inspect_system", return_value={
                    "distribution": "Teste", "version": "1", "architecture": "x86_64",
                    "hostname": "teste", "user": "teste", "free_gb": 1.0,
                    "usb_path": "n/a", "id": "ubuntu", "python": "3"}):
                app = JarvisApp(root)
                self.assertIsNotNone(app)
                root.update_idletasks()
                # O menu lateral deve ser rolável quando os itens excedem a altura.
                region = app.side_canvas.cget("scrollregion")
                self.assertTrue(region, "scrollregion do menu lateral não foi definido")
                app.side_canvas.yview_moveto(0.5)
                root.update_idletasks()
                self.assertGreater(app.side_canvas.yview()[0], 0.0)
                app.side_canvas.yview_moveto(0.0)
                for page in ("Painel inicial", "Aplicativos", "Assistente de IA",
                             "Aparência e temas", "Papéis de parede", "Perfis personalizados",
                             "Migrar aplicativos", "Copiar configurações", "Restaurar perfil",
                             "Atalhos", "Diagnóstico", "Histórico e relatórios",
                             "Gerenciador de instalações"):
                    app.show_page(page)
                root.update_idletasks()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
