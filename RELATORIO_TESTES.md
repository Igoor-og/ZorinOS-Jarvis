# Relatório de testes — Zorin J.A.R.V.I.S. 3.0.5

- `python -m compileall -q app tests`: aprovado.
- `python -m unittest discover -s tests -v`: 16 testes aprovados antes do teste final de wallpaper; o total final é informado no relatório da entrega.
- Migração: inventário de pacotes APT manuais, Flatpak, Snap, aplicativos portáteis em `/opt` e `~/.local/opt`, e cópia de pacotes `.deb` já existentes no cache APT.
- Restauração: seleção individual; uma transação APT por grupo, Flatpak/Snap por seus gerenciadores, cópia de arquivos portáteis para o perfil do usuário e verificação SHA-256 dos arquivos transportados.
- Papel de parede: captura da imagem local configurada no GNOME, manifesto SHA-256 e restauração para pasta persistente do usuário antes de aplicar.
- Instalação APT individual: removida a atualização de índices automática a cada aplicativo; volta ao fluxo direto `pkexec apt-get install`, como no projeto original, evitando uma operação de rede extra por programa.
- Instalações reais, autorização `pkexec`, Wine, AppImage, Flatpak/Snap, XAMPP e compatibilidade de softwares Windows não foram executadas neste ambiente de desenvolvimento.

**Limitação:** os testes automatizados não substituem validação em uma sessão real do Zorin OS 17.3 / Ubuntu 22.04. Pacotes sem `.deb` em cache precisam ser obtidos dos repositórios no computador de destino; a cópia de aplicativos portáteis não garante compatibilidade de dependências.
