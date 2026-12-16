import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json, threading, queue, shutil, os, webbrowser
from pathlib import Path
from app.core.system_info import inspect_system
from app.core.security import ensure_not_root
from app.core.paths import app_root
from app.services.applications import load_catalog, installed_status, install, install_local_file, install_wine, verify_package_sources
from app.services.migration import collect, inspect_restore, restore, allowed_catalog
from app.services.shortcuts import create_shortcut
from app.services.customization import set_dark_mode, set_wallpaper, current_theme
from app.services.wallpaper import process_image, capture_current_wallpaper, restore_profile_wallpaper
from app.services.migration_apps import collect_app_inventory, load_app_inventory, restore_selected
from app.services.reports import save_report
from app.workers.task_runner import TaskRunner

BG="#071321"; PANEL="#0D2032"; PANEL2="#102A40"; CYAN="#42D9F5"; TEXT="#D9EDF7"; MUTED="#88A9BA"; GREEN="#63E6BE"
class JarvisApp:
    def __init__(self, root):
        self.root=root; self.root.title("Zorin J.A.R.V.I.S. 3.0.5"); self.root.geometry("1180x760"); self.root.minsize(900,600)
        self.root.configure(bg=BG); self.root.report_callback_exception=self._show_callback_error
        self.info=inspect_system(); self.catalog=load_catalog(); self.runner=TaskRunner()
        self.selected_apps={}; self.selected_config={}; self.last_results=[]
        self.style=ttk.Style(); self.style.theme_use("clam")
        self.style.configure("Treeview",background=PANEL,foreground=TEXT,fieldbackground=PANEL,rowheight=30)
        self.style.configure("Treeview.Heading",background=PANEL2,foreground=CYAN)
        self.style.configure("TCombobox",fieldbackground=PANEL,background=PANEL,foreground=TEXT)
        self._layout(); self.show_page("Painel inicial"); self.root.after(150,self._poll)
    def _show_callback_error(self, exc_type, exc_value, exc_traceback):
        import traceback
        details="".join(traceback.format_exception(exc_type,exc_value,exc_traceback))
        messagebox.showerror("Erro inesperado do J.A.R.V.I.S.",str(exc_value)+"\n\nDetalhes técnicos:\n"+details[-2500:])
        if hasattr(self,"last_results"):
            self.last_results.append({"operation":"gui_error","ok":False,"error":str(exc_value)})
    def _layout(self):
        self.side=tk.Frame(self.root,bg="#081827",width=220); self.side.pack(side="left",fill="y"); self.side.pack_propagate(False)
        tk.Label(self.side,text="◉ J.A.R.V.I.S.",font=("Segoe UI",20,"bold"),fg=CYAN,bg="#081827").pack(pady=(28,2))
        tk.Label(self.side,text="USB DEPLOYMENT SYSTEM",font=("Segoe UI",8),fg=MUTED,bg="#081827").pack(pady=(0,25))
        self.content_shell=tk.Frame(self.root,bg=BG); self.content_shell.pack(side="right",fill="both",expand=True)
        self.main_canvas=tk.Canvas(self.content_shell,bg=BG,highlightthickness=0)
        self.main_scroll=ttk.Scrollbar(self.content_shell,orient="vertical",command=self.main_canvas.yview)
        self.content=tk.Frame(self.main_canvas,bg=BG)
        self.content_window=self.main_canvas.create_window((0,0),window=self.content,anchor="nw")
        self.content.bind("<Configure>",lambda e:self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all")))
        self.main_canvas.bind("<Configure>",lambda e:self.main_canvas.itemconfigure(self.content_window,width=e.width))
        self.main_canvas.configure(yscrollcommand=self.main_scroll.set)
        self.main_canvas.pack(side="left",fill="both",expand=True); self.main_scroll.pack(side="right",fill="y")
        self.root.bind_all("<MouseWheel>",self._mousewheel_scroll,add="+")
        self.root.bind_all("<Button-4>",lambda e:self._linux_wheel(e,-1),add="+")
        self.root.bind_all("<Button-5>",lambda e:self._linux_wheel(e,1),add="+")
        for name in ["Painel inicial","Aplicativos","Copiar configurações","Restaurar configurações","Migração de aplicativos","Atalhos","Personalização","Editor de papel de parede","Ferramentas","Execução e logs","Relatórios"]:
            b=tk.Button(self.side,text="  "+name,anchor="w",font=("Segoe UI",10),fg=TEXT,bg="#081827",activebackground=PANEL2,activeforeground=CYAN,relief="flat",bd=0,padx=12,pady=11,command=lambda n=name:self.show_page(n))
            b.pack(fill="x",padx=8,pady=1)
        tk.Label(self.side,text="V 3.0.5  •  NATIVE DESKTOP",font=("Segoe UI",8),fg=MUTED,bg="#081827").pack(side="bottom",pady=18)
    def _canvas_under_pointer(self):
        px,py=self.root.winfo_pointerx(),self.root.winfo_pointery()
        # Widgets inseridos em create_window não têm o Canvas como master Tkinter;
        # por isso verificamos também a área visível do Canvas interno de aplicativos.
        for canvas in (getattr(self,"apps_canvas",None),self.main_canvas):
            if canvas is None or not canvas.winfo_exists(): continue
            left,top=canvas.winfo_rootx(),canvas.winfo_rooty()
            if left <= px <= left+canvas.winfo_width() and top <= py <= top+canvas.winfo_height():
                return canvas
        return self.main_canvas
    def _mousewheel_scroll(self,event):
        canvas=self._canvas_under_pointer()
        delta=getattr(event,"delta",0)
        if delta:
            units=-1 if delta>0 else 1
            if abs(delta)>=120: units=int(-delta/120)
            canvas.yview_scroll(units,"units")
        return "break"
    def _linux_wheel(self,event,direction):
        self._canvas_under_pointer().yview_scroll(direction,"units")
        return "break"
    def clear(self):
        self.apps_canvas=None
        for w in self.content.winfo_children(): w.destroy()
    def header(self,title,sub=""):
        tk.Label(self.content,text=title,font=("Segoe UI",22,"bold"),fg=CYAN,bg=BG).pack(anchor="w",padx=28,pady=(22,2))
        if sub: tk.Label(self.content,text=sub,font=("Segoe UI",9),fg=MUTED,bg=BG).pack(anchor="w",padx=30,pady=(0,15))
    def panel(self,parent=None):
        f=tk.Frame(parent or self.content,bg=PANEL,highlightbackground="#183B52",highlightthickness=1)
        return f
    def button(self,parent,text,cmd):
        return tk.Button(parent,text=text,command=cmd,bg="#12364D",fg=CYAN,activebackground="#1B536D",activeforeground="white",relief="flat",padx=13,pady=8,cursor="hand2")
    def show_page(self,name):
        self.clear()
        fn={"Painel inicial":self.page_home,"Aplicativos":self.page_apps,"Copiar configurações":self.page_collect,"Restaurar configurações":self.page_restore,"Migração de aplicativos":self.page_app_migration,"Atalhos":self.page_shortcuts,"Personalização":self.page_custom,"Editor de papel de parede":self.page_wallpaper,"Ferramentas":self.page_tools,"Execução e logs":self.page_logs,"Relatórios":self.page_reports}.get(name,self.page_home)
        fn()
    def page_home(self):
        self.header("PAINEL DE CONTROLE","Visão geral do computador e do ambiente de execução")
        cards=tk.Frame(self.content,bg=BG); cards.pack(fill="x",padx=25,pady=10)
        vals=[("SISTEMA",self.info["distribution"]),("ARQUITETURA",self.info["architecture"]),("COMPUTADOR",self.info["hostname"]),("USUÁRIO",self.info["user"]),("ESPAÇO LIVRE",f'{self.info["free_gb"]} GB'),("PENDRIVE",self.info["usb_path"])]
        for i,(k,v) in enumerate(vals):
            c=self.panel(cards); c.grid(row=i//2,column=i%2,sticky="nsew",padx=6,pady=6); cards.grid_columnconfigure(i%2,weight=1)
            tk.Label(c,text=k,font=("Segoe UI",8,"bold"),fg=MUTED,bg=PANEL).pack(anchor="w",padx=15,pady=(12,3))
            tk.Label(c,text=str(v),font=("Segoe UI",11,"bold"),fg=TEXT,bg=PANEL,wraplength=420,justify="left").pack(anchor="w",padx=15,pady=(0,13))
        info=self.panel(); info.pack(fill="x",padx=31,pady=10)
        tk.Label(info,text="STATUS DO AMBIENTE",fg=CYAN,bg=PANEL,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=15,pady=(12,4))
        compatible=self.info["id"] in ("zorin","ubuntu","linuxmint") and self.info["architecture"] in ("x86_64","amd64")
        msg=("Compatibilidade básica identificada. Operações específicas dependem das ferramentas instaladas." if compatible else "Ambiente diferente do alvo principal (Zorin OS 17.3 / Ubuntu 22.04 AMD64). Operações Linux podem ser limitadas.")
        tk.Label(info,text=msg,fg=GREEN if compatible else "#F5C66A",bg=PANEL,wraplength=900,justify="left").pack(anchor="w",padx=15,pady=(0,12))
        self.button(self.content,"REVALIDAR SISTEMA",self.refresh_info).pack(anchor="w",padx=31,pady=8)
        tk.Label(self.content,text="Modo de uso: escolha uma seção e marque somente as operações desejadas. Nenhuma alteração é aplicada automaticamente.",fg=MUTED,bg=BG,wraplength=900).pack(anchor="w",padx=31,pady=12)
    def refresh_info(self):
        self.info=inspect_system(); self.show_page("Painel inicial")
    def page_apps(self):
        self.header("APLICATIVOS","Instalação seletiva. Após instalar, o J.A.R.V.I.S. tenta criar o ícone na Área de Trabalho.")
        top=tk.Frame(self.content,bg=BG); top.pack(fill="x",padx=28)
        search=tk.StringVar(); cat=tk.StringVar(value="Todas")
        ent=tk.Entry(top,textvariable=search,bg=PANEL,fg=TEXT,insertbackground=TEXT,relief="flat"); ent.pack(side="left",fill="x",expand=True,ipady=8,padx=(0,8))
        cats=["Todas"]+sorted({x["category"] for x in self.catalog})
        cb=ttk.Combobox(top,textvariable=cat,values=cats,state="readonly",width=25); cb.pack(side="left")
        holder=tk.Frame(self.content,bg=BG); holder.pack(fill="both",expand=True,padx=28,pady=12)
        canvas=tk.Canvas(holder,bg=BG,highlightthickness=0); self.apps_canvas=canvas; scroll=ttk.Scrollbar(holder,orient="vertical",command=canvas.yview)
        inner=tk.Frame(canvas,bg=BG); inner.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0),window=inner,anchor="nw"); canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left",fill="both",expand=True); scroll.pack(side="right",fill="y")
        def render(*_):
            for w in inner.winfo_children(): w.destroy()
            for item in self.catalog:
                if cat.get()!="Todas" and item["category"]!=cat.get(): continue
                if search.get().lower() not in (item["name"]+" "+item["description"]).lower(): continue
                var=self.selected_apps.setdefault(item["id"],tk.BooleanVar(value=False))
                card=self.panel(inner); card.pack(fill="x",pady=4)
                row=tk.Frame(card,bg=PANEL); row.pack(fill="x",padx=12,pady=9)
                tk.Checkbutton(row,variable=var,bg=PANEL,activebackground=PANEL,fg=CYAN,selectcolor=PANEL2).pack(side="left")
                tk.Label(row,text=item["name"],font=("Segoe UI",10,"bold"),fg=TEXT,bg=PANEL,width=34,anchor="w").pack(side="left")
                tk.Label(row,text=item["category"],fg=MUTED,bg=PANEL,width=22,anchor="w").pack(side="left")
                tk.Label(row,text=item["method"].upper(),fg=CYAN,bg=PANEL,width=12,anchor="w").pack(side="left")
                status=installed_status(item)
                tk.Label(row,text=status,fg=GREEN if status=="instalado" else MUTED,bg=PANEL).pack(side="left",padx=(5,8))
                if item.get("download_page"):
                    self.button(row,"Página oficial",lambda x=item:self.open_official_page(x)).pack(side="right",padx=3)
                if item.get("method") in ("assisted", "component", "portable"):
                    self.button(row,"Selecionar instalador",lambda x=item:self.choose_local_installer(x)).pack(side="right",padx=3)
        search.trace_add("write",render); cat.trace_add("write",render); render()
        actions=tk.Frame(self.content,bg=BG); actions.pack(fill="x",padx=28,pady=6)
        self.button(actions,"Selecionar todos",lambda:[v.set(True) for v in self.selected_apps.values()]).pack(side="left",padx=3)
        self.button(actions,"Desmarcar todos",lambda:[v.set(False) for v in self.selected_apps.values()]).pack(side="left",padx=3)
        self.button(actions,"INSTALAR WINE",self.install_wine_confirm).pack(side="right",padx=4)
        self.button(actions,"INSTALAR SELECIONADOS",self.install_selected).pack(side="right",padx=4)
    def open_official_page(self, item):
        url=item.get("download_page")
        if not url or not url.startswith("https://"):
            messagebox.showwarning("Página não configurada", "Não há uma página oficial HTTPS cadastrada para este aplicativo.")
            return
        try:
            webbrowser.open(url, new=2)
            self.last_results.append({"operation":"open_official_page","name":item["name"],"url":url})
        except Exception as exc:
            messagebox.showerror("Não foi possível abrir", str(exc))

    def choose_local_installer(self, item):
        path=filedialog.askopenfilename(
            title=f"Selecione o instalador de {item['name']}",
            filetypes=[("Instaladores compatíveis", "*.deb *.tar.gz *.AppImage *.appimage *.exe *.run"), ("Todos os arquivos", "*.*")]
        )
        if not path:
            return
        suffix=Path(path).suffix.lower()
        if suffix in (".exe", ".run"):
            warning=("O arquivo será iniciado como um instalador externo. Confirme que veio de uma fonte oficial e confiável.\n\n" + path)
            if not messagebox.askyesno("Confirmar execução externa", warning):
                return
        elif not messagebox.askyesno("Confirmar arquivo", f"Processar o arquivo selecionado?\n\n{path}"):
            return
        self.runner.start([(f"Arquivo local: {item['name']}", lambda x=item, p=path: install_local_file(x,p))])
        self.show_page("Execução e logs")

    def install_wine_confirm(self):
        if not messagebox.askyesno("Instalar Wine", "O J.A.R.V.I.S. instalará o pacote Wine pelos repositórios APT configurados. Isso não garante compatibilidade dos programas Windows. Continuar?"):
            return
        self.runner.start([("Instalação do Wine", install_wine)])
        self.show_page("Execução e logs")

    def install_selected(self):
        chosen=[x for x in self.catalog if self.selected_apps.get(x["id"]) and self.selected_apps[x["id"]].get()]
        if not chosen: messagebox.showinfo("J.A.R.V.I.S.","Nenhum aplicativo selecionado."); return
        summary="\n".join("• "+x["name"]+" ("+x["method"]+")" for x in chosen)
        if not messagebox.askyesno("Confirmar instalação","As operações selecionadas serão executadas:\n\n"+summary+"\n\nContinuar?"): return
        tasks=[(x["name"],lambda item=x:install(item)) for x in chosen]
        self.runner.start(tasks); self.show_page("Execução e logs")
    def page_collect(self):
        self.header("COPIAR CONFIGURAÇÕES","Coleta limitada a caminhos explicitamente autorizados. Navegadores, credenciais e dados pessoais são excluídos.")
        rules=allowed_catalog(); self.config_vars={}
        box=self.panel(); box.pack(fill="both",expand=True,padx=30,pady=10)
        for appid in rules:
            v=tk.BooleanVar(value=False); self.config_vars[appid]=v
            tk.Checkbutton(box,text=appid,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL,variable=v).pack(anchor="w",padx=18,pady=5)
        self.button(self.content,"COLETAR CONFIGURAÇÕES SELECIONADAS",self.do_collect).pack(anchor="e",padx=30,pady=12)
    def do_collect(self):
        ids=[k for k,v in self.config_vars.items() if v.get()]
        if not ids: messagebox.showinfo("J.A.R.V.I.S.","Selecione ao menos um aplicativo."); return
        if not messagebox.askyesno("Confirmar coleta","Os arquivos autorizados serão copiados para perfil_migracao. Continuar?"): return
        try:
            result=collect(ids,self.info); self.last_results.append({"operation":"collect","count":result["count"]})
            messagebox.showinfo("Coleta concluída",f'{result["count"]} arquivo(s) copiado(s).\nManifesto: {result["manifest"]}')
        except Exception as e: messagebox.showerror("Falha na coleta",str(e))
    def page_restore(self):
        self.header("RESTAURAR CONFIGURAÇÕES","Valida manifesto e SHA-256. Arquivos existentes nunca são sobrescritos.")
        try: data,records=inspect_restore()
        except Exception as e:
            tk.Label(self.content,text=f"Perfil indisponível ou inválido: {e}",fg="#F5C66A",bg=BG).pack(anchor="w",padx=30,pady=20); return
        tk.Label(self.content,text=f'Origem: {data.get("source",{}).get("hostname","desconhecida")}  •  Arquivos no manifesto: {len(records)}',fg=TEXT,bg=BG).pack(anchor="w",padx=30,pady=8)
        self.restore_vars={}
        frame=self.panel(); frame.pack(fill="both",expand=True,padx=30,pady=8)
        for i,r in enumerate(records):
            v=tk.BooleanVar(value=r["valid"]); self.restore_vars[i]=v
            label=f'{r["app_id"]}  |  {r["restore_path"]}  |  {"SHA-256 OK" if r["valid"] else "INTEGRIDADE INVÁLIDA"}'
            tk.Checkbutton(frame,text=label,variable=v,bg=PANEL,fg=GREEN if r["valid"] else "#FF8585",selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",padx=12,pady=3)
        self.button(self.content,"RESTAURAR SELECIONADOS",lambda:self.do_restore(records)).pack(anchor="e",padx=30,pady=10)
    def do_restore(self,records):
        chosen=[r for i,r in enumerate(records) if self.restore_vars[i].get()]
        installed={x["id"] for x in self.catalog if installed_status(x)=="instalado"}
        if not chosen: return
        if not messagebox.askyesno("Confirmar restauração",f"Tentar restaurar {len(chosen)} arquivo(s)? Conflitos serão preservados."): return
        result=restore(chosen,installed)
        messagebox.showinfo("Resultado", "\n".join(f'{r["restore_path"]}: {status}' for r,status in result)[:3500])
        self.last_results.append({"operation":"restore","results":[s for _,s in result]})
    def page_app_migration(self):
        self.header("MIGRAÇÃO DE APLICATIVOS", "No PC antigo, colete o inventário para o pendrive. No PC novo, leia e restaure somente os itens marcados.")
        info=self.panel(); info.pack(fill="x",padx=30,pady=8)
        tk.Label(info,text="COMPUTADOR DE ORIGEM",fg=CYAN,bg=PANEL,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=14,pady=(12,4))
        tk.Label(info,text="Registra aplicativos APT instalados manualmente, IDs Flatpak/Snap, cópias portáteis em /opt e ~/.local/opt, além de pacotes .deb que já estejam no cache local. Não copia bibliotecas centrais nem tenta copiar arquivos internos do APT.",fg=TEXT,bg=PANEL,wraplength=850,justify="left").pack(anchor="w",padx=14,pady=(0,10))
        self.button(info,"COLETAR APLICATIVOS DESTE PC PARA O PENDRIVE",self.do_collect_apps).pack(anchor="w",padx=14,pady=(0,12))
        wp=self.panel(); wp.pack(fill="x",padx=30,pady=8)
        tk.Label(wp,text="PAPEL DE PAREDE ATUAL",fg=CYAN,bg=PANEL,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=14,pady=(12,4))
        tk.Label(wp,text="Copia a imagem usada atualmente pelo GNOME para a pasta do perfil no pendrive, preservando o arquivo original.",fg=TEXT,bg=PANEL,wraplength=850,justify="left").pack(anchor="w",padx=14,pady=(0,8))
        self.button(wp,"COPIAR FUNDO DESTE PC PARA O PENDRIVE",self.do_capture_wallpaper).pack(anchor="w",padx=14,pady=(0,12))
        self.app_migration_box=self.panel(); self.app_migration_box.pack(fill="both",expand=True,padx=30,pady=8)
        tk.Label(self.app_migration_box,text="COMPUTADOR DE DESTINO",fg=CYAN,bg=PANEL,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=14,pady=(12,4))
        self.button(self.app_migration_box,"LER INVENTÁRIO DO PENDRIVE",self.do_load_app_inventory).pack(anchor="w",padx=14,pady=7)
        self.button(self.app_migration_box,"APLICAR PAPEL DE PAREDE COPIADO",self.do_restore_wallpaper).pack(anchor="w",padx=14,pady=7)
        self.app_migration_choices=tk.Frame(self.app_migration_box,bg=PANEL); self.app_migration_choices.pack(fill="both",expand=True,padx=12,pady=8)
        self.app_migration_vars={}
        self.app_migration_data=None

    def do_collect_apps(self):
        if not messagebox.askyesno("Coletar aplicativos", "Ler o inventário deste computador e copiar os aplicativos portáteis/cache de instaladores para perfil_migracao no pendrive? Nenhum programa será desinstalado ou alterado."):
            return
        try:
            result=collect_app_inventory(self.info)
            messagebox.showinfo("Inventário coletado", f"APT: {len(result['apt'])} pacotes manuais\nFlatpak: {len(result['flatpak'])}\nSnap: {len(result['snap'])}\nArquivos portáteis: {result['portable_count']}\nPacotes .deb em cache: {result['cached_debs']}\n\nInventário: {result['path']}\n\nO computador de destino poderá reinstalar pacotes compatíveis ou copiar os portáteis.")
            self.last_results.append({"operation":"collect_app_inventory","ok":True,**{k:v for k,v in result.items() if k not in ('apt','flatpak','snap')}})
        except Exception as exc:
            messagebox.showerror("Falha na coleta de aplicativos",str(exc))

    def do_capture_wallpaper(self):
        if not messagebox.askyesno("Copiar papel de parede", "Copiar a imagem do fundo atual para o pendrive? O arquivo original não será alterado."):
            return
        try:
            target, meta=capture_current_wallpaper()
            messagebox.showinfo("Papel de parede copiado",f"Imagem copiada para:\n{target}\nTamanho: {meta['size']} bytes\nSHA-256: {meta['sha256']}")
            self.last_results.append({"operation":"capture_wallpaper","ok":True,"path":str(target)})
        except Exception as exc:
            messagebox.showerror("Não foi possível copiar o fundo",str(exc))

    def do_load_app_inventory(self):
        try:
            data=load_app_inventory(); self.app_migration_data=data
            for w in self.app_migration_choices.winfo_children(): w.destroy()
            self.app_migration_vars={}
            tk.Label(self.app_migration_choices,text=f"Origem: {data.get('source',{}).get('hostname','desconhecida')} — marque o que deseja restaurar:",fg=TEXT,bg=PANEL,wraplength=850).pack(anchor="w",pady=5)
            groups=[("APT",data['apt_manual']), ("Flatpak",data['flatpak_ids']), ("Snap",data['snap_ids']), ("DEB em cache",[x['path'] for x in data['apt_cached_debs']])]
            for group,items in groups:
                if not items: continue
                tk.Label(self.app_migration_choices,text=f"{group} ({len(items)})",fg=CYAN,bg=PANEL,font=("Segoe UI",9,"bold")).pack(anchor="w",pady=(8,2))
                for appid in items:
                    var=tk.BooleanVar(value=False); self.app_migration_vars[(group,appid)]=var
                    tk.Checkbutton(self.app_migration_choices,text=appid,variable=var,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",padx=12)
            if data['portable_files']:
                var=tk.BooleanVar(value=True); self.app_migration_vars[("Portáteis","__all__")]=var
                tk.Checkbutton(self.app_migration_choices,text=f"Copiar {len(data['portable_files'])} arquivo(s) de aplicativos portáteis",variable=var,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",pady=8)
            self.button(self.app_migration_choices,"RESTAURAR ITENS MARCADOS NO PC NOVO",self.do_restore_apps).pack(anchor="e",pady=12)
            tk.Label(self.app_migration_choices,text="Observação: pacotes APT/Flatpak/Snap serão obtidos dos repositórios configurados no destino. O cache .deb é preservado no pendrive como apoio offline, mas dependências podem exigir internet.",fg=MUTED,bg=PANEL,wraplength=850,justify="left").pack(anchor="w",pady=6)
        except Exception as exc:
            messagebox.showerror("Inventário indisponível",f"Não encontrei um inventário válido no pendrive. Primeiro colete no computador antigo.\n\n{exc}")

    def _restore_apps_task(self, apt, flat, snaps, portable, cached):
        results=restore_selected(apt,flat,snaps,portable,cached)
        ok=all(item.get("ok",False) for item in results) if results else True
        details=[]
        for item in results:
            details.append(f"{item.get('group','Operação')}: {'OK' if item.get('ok') else 'FALHOU'}")
            if item.get("message"): details.append(item["message"])
            for sub in item.get("items",[]):
                details.append(f"  {sub.get('id')}: {'OK' if sub.get('ok') else 'FALHOU'} — {sub.get('message','')}")
        return {"ok":ok,"message":"\n".join(details) or "Nenhuma operação necessária.","details":results}

    def do_restore_apps(self):
        if not self.app_migration_data: return
        apt=[v for (g,v),var in self.app_migration_vars.items() if g=="APT" and var.get()]
        flat=[v for (g,v),var in self.app_migration_vars.items() if g=="Flatpak" and var.get()]
        snaps=[v for (g,v),var in self.app_migration_vars.items() if g=="Snap" and var.get()]
        cached=[v for (g,v),var in self.app_migration_vars.items() if g=="DEB em cache" and var.get()]
        portable=bool(self.app_migration_vars.get(("Portáteis","__all__")) and self.app_migration_vars[("Portáteis","__all__")].get())
        if not (apt or flat or snaps or cached or portable):
            messagebox.showinfo("Nada selecionado","Marque pelo menos um aplicativo para restaurar."); return
        summary=f"APT: {len(apt)}\nFlatpak: {len(flat)}\nSnap: {len(snaps)}\n.deb em cache: {len(cached)}\nPortáteis: {'sim' if portable else 'não'}"
        if not messagebox.askyesno("Confirmar migração", "O J.A.R.V.I.S. vai restaurar somente os itens marcados. Algumas instalações exigem autorização e internet.\n\n"+summary+"\n\nContinuar?"):
            return
        self.runner.start([("Restauração seletiva de aplicativos",lambda: self._restore_apps_task(apt,flat,snaps,portable,cached))])
        self.show_page("Execução e logs")

    def do_restore_wallpaper(self):
        if not messagebox.askyesno("Aplicar papel de parede", "Aplicar no computador atual o papel de parede copiado do PC de origem?"):
            return
        try:
            (ok,msg),dest=restore_profile_wallpaper()
            if ok:
                messagebox.showinfo("Papel de parede aplicado",f"Fundo copiado e aplicado.\nArquivo local: {dest}\n\n{msg}")
            else:
                messagebox.showerror("Falha ao aplicar papel de parede",msg)
            self.last_results.append({"operation":"restore_wallpaper","ok":ok,"path":str(dest)})
        except Exception as exc:
            messagebox.showerror("Não foi possível restaurar o fundo",str(exc))

    def page_shortcuts(self):
        self.header("CRIAÇÃO DE ATALHOS","Atalhos de sites abrem diretamente no Brave. Os ícones são criados na Área de Trabalho.")
        box=self.panel(); box.pack(fill="x",padx=30,pady=8)
        name=tk.StringVar(); cmd=tk.StringVar(); url=tk.StringVar()
        for label,var in [("Nome do atalho",name),("Comando / executável",cmd),("URL HTTPS (opcional)",url)]:
            tk.Label(box,text=label,fg=MUTED,bg=PANEL).pack(anchor="w",padx=14,pady=(9,2))
            tk.Entry(box,textvariable=var,bg="#102A40",fg=TEXT,insertbackground=TEXT,relief="flat").pack(fill="x",padx=14,ipady=7)
        self.button(self.content,"CRIAR ATALHO",lambda:self.do_shortcut(name.get(),cmd.get(),url.get())).pack(anchor="e",padx=30,pady=10)
        onlinebox=self.panel(); onlinebox.pack(fill="both",expand=True,padx=30,pady=8)
        tk.Label(onlinebox,text="SERVIÇOS ONLINE DO CATÁLOGO",fg=CYAN,bg=PANEL,font=("Segoe UI",10,"bold")).pack(anchor="w",padx=14,pady=10)
        data=json.loads((app_root()/"catalogo/atalhos.json").read_text(encoding="utf-8"))
        for item in data["online"]:
            row=tk.Frame(onlinebox,bg=PANEL); row.pack(fill="x",padx=12,pady=2)
            tk.Label(row,text=item["name"],fg=TEXT,bg=PANEL,width=25,anchor="w").pack(side="left")
            tk.Label(row,text=item["url"],fg=MUTED,bg=PANEL).pack(side="left",fill="x",expand=True)
            self.button(row,"Criar",lambda x=item:self.do_shortcut(x["name"],"",x["url"])).pack(side="right")
    def do_shortcut(self,n,c,u):
        try:
            p=create_shortcut(n,c,u); messagebox.showinfo("Atalho criado",f"Arquivo verificado:\n{p}")
        except Exception as e: messagebox.showerror("Não foi possível criar",str(e))
    def page_custom(self):
        self.header("PERSONALIZAÇÃO DO SISTEMA","Cada alteração requer confirmação explícita.")
        box=self.panel(); box.pack(fill="x",padx=30,pady=12)
        tk.Label(box,text=f"Tema atual: {current_theme()}",fg=TEXT,bg=PANEL,font=("Segoe UI",12)).pack(anchor="w",padx=18,pady=15)
        dark=tk.BooleanVar(value=False)
        tk.Checkbutton(box,text="Ativar tema escuro",variable=dark,bg=PANEL,fg=TEXT,selectcolor=PANEL2,activebackground=PANEL).pack(anchor="w",padx=18,pady=8)
        self.button(self.content,"APLICAR PERSONALIZAÇÕES MARCADAS",lambda:self.apply_custom(dark.get())).pack(anchor="e",padx=30,pady=12)
        tk.Label(self.content,text="Temas, ícones, dock e extensões GNOME variam por versão e não são alterados automaticamente nesta versão.",fg=MUTED,bg=BG,wraplength=850).pack(anchor="w",padx=30,pady=8)
    def apply_custom(self,dark):
        if not dark: messagebox.showinfo("Nada selecionado","Nenhuma alteração marcada."); return
        if messagebox.askyesno("Confirmar","Ativar tema escuro do GNOME?"):
            ok,msg=set_dark_mode(True); messagebox.showinfo("Resultado",msg)
            self.last_results.append({"operation":"dark_mode","ok":ok})
    def page_wallpaper(self):
        self.header("EDITOR DE PAPEL DE PAREDE","Pillow é opcional. A imagem original nunca é sobrescrita.")
        source=tk.StringVar(); bright=tk.DoubleVar(value=1); contrast=tk.DoubleVar(value=1); sat=tk.DoubleVar(value=1); blur=tk.DoubleVar(value=0)
        box=self.panel(); box.pack(fill="x",padx=30,pady=10)
        tk.Entry(box,textvariable=source,bg="#102A40",fg=TEXT,insertbackground=TEXT,relief="flat").pack(side="left",fill="x",expand=True,padx=12,pady=15,ipady=7)
        self.button(box,"Escolher imagem",lambda:source.set(filedialog.askopenfilename(filetypes=[("Imagens","*.png *.jpg *.jpeg *.webp")]))).pack(side="right",padx=12)
        for label,var,frm,to in [("Brilho",bright,0.2,2),("Contraste",contrast,0.2,2),("Saturação",sat,0,2),("Desfoque",blur,0,12)]:
            row=tk.Frame(self.content,bg=BG); row.pack(fill="x",padx=35,pady=5)
            tk.Label(row,text=label,fg=TEXT,bg=BG,width=15,anchor="w").pack(side="left")
            tk.Scale(row,variable=var,from_=frm,to=to,resolution=.1,orient="horizontal",bg=BG,fg=CYAN,highlightthickness=0,troughcolor=PANEL,length=500).pack(side="left")
        self.button(self.content,"PROCESSAR E SALVAR",lambda:self.do_wallpaper(source.get(),bright.get(),contrast.get(),sat.get(),blur.get())).pack(anchor="e",padx=30,pady=10)
    def do_wallpaper(self,src,b,c,s,bl):
        if not src: return
        dest=app_root()/"wallpapers"/("jarvis_"+Path(src).stem+".jpg")
        try:
            out=process_image(src,dest,b,c,s,bl)
            if messagebox.askyesno("Imagem pronta",f"Imagem salva em:\n{out}\n\nAplicar como papel de parede?"):
                ok,msg=set_wallpaper(out); messagebox.showinfo("Resultado",msg)
            self.last_results.append({"operation":"wallpaper","path":str(out)})
        except Exception as e: messagebox.showerror("Editor de imagem",str(e))
    def page_tools(self):
        self.header("FERRAMENTAS","Diagnóstico local do instalador, navegador e ferramentas disponíveis.")
        box=self.panel(); box.pack(fill="x",padx=30,pady=12)
        for k,v in verify_package_sources().items():
            tk.Label(box,text=f"{k}: {'disponível' if v else 'ausente'}",fg=GREEN if v else "#F5C66A",bg=PANEL).pack(anchor="w",padx=16,pady=5)
        self.button(self.content,"VERIFICAR SISTEMA NOVAMENTE",self.refresh_info).pack(anchor="w",padx=30,pady=10)
        self.button(self.content,"ABRIR DIRETÓRIO DO PROJETO",lambda:os.startfile(str(app_root())) if os.name=="nt" else __import__("subprocess").Popen(["xdg-open",str(app_root())])).pack(anchor="w",padx=30,pady=5)
        tk.Label(self.content,text="A instalação APT atualiza os índices somente quando você confirma a instalação de um aplicativo. Falhas de rede ou de repositório aparecem em alertas.",fg=MUTED,bg=BG,wraplength=850).pack(anchor="w",padx=30,pady=12)
    def page_logs(self):
        self.header("EXECUÇÃO E LOGS","Acompanhe tarefas em segundo plano.")
        self.log=tk.Text(self.content,bg="#06101B",fg="#BDEEFF",insertbackground=TEXT,relief="flat",wrap="word")
        self.log.pack(fill="both",expand=True,padx=30,pady=10)
        self.button(self.content,"SOLICITAR CANCELAMENTO SEGURO",self.runner.cancel).pack(anchor="e",padx=30,pady=8)
    def _poll(self):
        while not self.runner.events.empty():
            ev=self.runner.events.get()
            if hasattr(self,"log") and self.log.winfo_exists():
                self.log.insert("end",str(ev)+"\n"); self.log.see("end")
            if ev[0] == "error":
                messagebox.showerror(f"Erro: {ev[1]}", str(ev[2]))
                self.last_results.append({"operation":"application_task","name":ev[1],"ok":False,"error":str(ev[2])})
            elif ev[0] == "done" and isinstance(ev[2],dict):
                result=ev[2]
                self.last_results.append({"operation":"application_install","name":ev[1],**result})
                if not result.get("ok"):
                    messagebox.showerror(f"Falha ao instalar: {ev[1]}", result.get("message","Erro sem detalhes."))
                elif result.get("launched"):
                    messagebox.showinfo(f"Instalador iniciado: {ev[1]}", result.get("message","O instalador externo foi iniciado."))
                elif result.get("shortcut_error"):
                    messagebox.showwarning(f"Instalado, mas sem ícone: {ev[1]}", result.get("message","Não foi possível criar o ícone."))
                else:
                    messagebox.showinfo(f"Concluído: {ev[1]}", result.get("message","Operação concluída."))
            elif ev[0] == "finished":
                if hasattr(self,"log") and self.log.winfo_exists():
                    self.log.insert("end","\nTodas as tarefas selecionadas foram processadas. Consulte os alertas acima para detalhes.\n")
        self.root.after(150,self._poll)
    def page_reports(self):
        self.header("RELATÓRIOS","Geração local em TXT e JSON.")
        self.button(self.content,"GERAR RELATÓRIO",self.make_report).pack(anchor="w",padx=30,pady=12)
        tk.Label(self.content,text="Os relatórios são salvos na pasta relatorios do projeto.",fg=MUTED,bg=BG).pack(anchor="w",padx=30)
    def make_report(self):
        data={"computer":self.info,"selected_applications":[x["name"] for x in self.catalog if self.selected_apps.get(x["id"]) and self.selected_apps[x["id"]].get()],
              "recent_operations":self.last_results,"notes":"Relatório local; itens não executados não são declarados como concluídos."}
        try:
            a,b=save_report(data); messagebox.showinfo("Relatório gerado",f"JSON: {a}\nTXT: {b}")
        except Exception as e: messagebox.showerror("Erro",str(e))
