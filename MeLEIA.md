ZORIN J.A.R.V.I.S. 4.1 — INÍCIO RÁPIDO

No Zorin OS / Ubuntu, dentro desta pasta:

sudo apt update
sudo apt install -y python3 python3-tk python3-pil
python3 --version
python3 -c "import tkinter; print('TKINTER OK')"

chmod +x iniciar_jarvis.sh
./iniciar_jarvis.sh

NÃO execute como root. O aplicativo pede privilégio apenas no comando que
realmente precisa (pkexec).

No Windows, para apenas ver a interface: duplo clique em `iniciar_jarvis.bat`.
Recursos de instalação/personalização do sistema só funcionam no Linux.

Documentação completa: README.md
Modificações: RELATORIO_MODIFICACOES.md
Testes: RELATORIO_TESTES.md

Catálogo original: catalogo/catalogo.json (não editar)
Suas adições: catalogo/catalogo_personalizado.json
Chave de IA (opcional): ~/.config/zorin-jarvis/ai_config.json (privada)
