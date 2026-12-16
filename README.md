# Zorin J.A.R.V.I.S. 3.0

Aplicação desktop nativa em Python 3 + Tkinter para apoiar implantação seletiva e migração controlada em Zorin OS / Ubuntu.

## Requisitos
- Zorin OS 17.3 / Ubuntu 22.04, AMD64 (ambientes derivados podem funcionar, sem garantia).
- Python 3.10+ recomendado.
- `python3-tk`, `pkexec`, `apt-get`; Flatpak/Snap somente para seus respectivos métodos.
- Brave instalado para abrir os atalhos de serviços online (por pacote ou Flatpak).
- Pillow opcional: `python3 -m pip install Pillow`.

## Executar no Linux
```bash
chmod +x iniciar_jarvis.sh
./iniciar_jarvis.sh
```
Nunca execute como root. O `pkexec` será usado somente para comandos de instalação que precisam de privilégio administrativo.

## Executar no Windows
Execute `iniciar_jarvis_windows.bat`. Ele informa as limitações e não simula operações Linux.

## Fluxo sugerido
1. No computador de origem, abra o J.A.R.V.I.S. e revise as opções de coleta.
2. Marque somente aplicativos/configurações autorizados e gere o perfil no diretório `perfil_migracao`.
3. Remova o pendrive com segurança.
4. No destino, valide o manifesto e SHA-256 na seção Restaurar configurações.
5. Selecione somente os itens desejados; arquivos existentes serão preservados.
6. Instale aplicativos pela seção Aplicativos, individualmente. Cada método usa o gerenciador ou a fonte oficial configurada no catálogo.
7. Para itens assistidos, use **Página oficial** para abrir o site cadastrado ou **Selecionar instalador** para apontar um arquivo local `.deb`, `.tar.gz` (pacotes .deb internos), `.AppImage`, `.exe` ou `.run`.
8. Pacotes `.deb` são processados pelo APT com autorização; AppImages são validados e copiados para `~/.local/opt/zorin-jarvis`, com tentativa de criação de atalho. O botão **INSTALAR WINE** instala Wine pelo APT após confirmação; arquivos `.exe` exigem Wine instalado; `.run` e `.exe` só são iniciados após confirmação explícita e ainda exigem concluir o assistente do próprio instalador.
9. phpMyAdmin é instalado pelo pacote APT `phpmyadmin`; sua configuração web e dependências de servidor ainda precisam ser ajustadas conforme o ambiente.
10. Após instalações APT/Flatpak/Snap, o J.A.R.V.I.S. tenta copiar o lançador oficial para a Área de Trabalho.
11. Atalhos de serviços online são configurados para abrir no Brave.
12. Revise relatórios locais.

## Segurança e limitações conhecidas
- Não faz backup integral do usuário.
- A coleta é limitada ao catálogo `catalogo/configuracoes_permitidas.json`; revise esse catálogo antes de ampliar.
- Navegadores, cookies, senhas, sessões, chaves, documentos, caches e dados pessoais não são coletados.
- VSCodium usa o repositório oficial; Antares SQL usa o AppImage da release oficial; Theia IDE e Unity Hub usam AppImages publicados pelos respectivos projetos. Os AppImages são limitados a Linux x86_64.
- Cisco IT Essentials v4.0, Simulador de Defeitos da Intel, VisualG 3.16 e BlueGriffon são legados/Windows ou sem pacote Linux atual confirmado; ficam em instalação assistida e não recebem binários de terceiros.
- XAMPP e Apache OpenOffice abrem o fluxo assistido porque a seleção do pacote Linux correto depende da disponibilidade/arquitetura/idioma no portal oficial. O usuário pode abrir o portal oficial e selecionar um instalador local compatível.
- Cisco IT Essentials, Simulador Intel e VisualG podem ser tentados com Wine somente usando mídia original fornecida pelo usuário; compatibilidade não é garantida. BlueGriffon é legado e deve ser obtido apenas se houver pacote confiável.
- phpMyAdmin pode ser instalado pelo pacote APT, mas é componente web, não aplicativo desktop: depende de Apache/Nginx, PHP e MySQL/MariaDB ou XAMPP.
- A instalação APT exige internet e autorização gráfica via pkexec. Flatpak usa Flathub (adicionado no perfil do usuário quando necessário e após a confirmação da instalação).
- Atalhos web exigem Brave instalado. A Área de Trabalho pode exigir que o ambiente GNOME permita a execução de lançadores recém-criados.
- O inventário de origem não é replicado automaticamente.
- Restauração exige integridade SHA-256 e preserva conflitos.
- A detecção de Flatpak/Snap pode retornar desconhecido quando as ferramentas não existem.
- O editor de wallpaper requer Pillow; sem ele, as demais seções continuam disponíveis.
- Temas GNOME, dock, extensões e atalhos avançados variam entre versões e não são alterados sem suporte confirmado.
- O ambiente de desenvolvimento não substitui testes em Zorin OS 17.3 real.

## Estrutura
- `app/core`: caminhos, segurança, manifesto e detecção do sistema.
- `app/services`: aplicativos, migração, atalhos, personalização, wallpaper e relatórios.
- `app/gui`: interface Tkinter.
- `app/workers`: execução fora da thread principal.
- `catalogo`: dados externos editáveis.
- `perfil_migracao`: dados transportáveis no pendrive.
- `logs`, `relatorios`, `wallpapers`: saídas locais.

## Catálogo
Edite `catalogo/catalogo.json` para incluir aplicativos. Métodos aceitos na versão atual: `apt`, `apt_repo`, `flatpak`, `snap`, `appimage` e `assisted`. `component` é reservado para dependências web/servidor e não cria ícone desktop.


### Instalação do Sublime Text

O Sublime Text usa o repositório APT oficial e estável do Sublime HQ. Na primeira instalação, o J.A.R.V.I.S. baixa a chave pública oficial, configura `/etc/apt/keyrings/sublimehq-pub.asc` e `/etc/apt/sources.list.d/sublime-text.sources`, atualiza os índices e instala `sublime-text` com autorização via `pkexec`. Fonte: https://www.sublimetext.com/docs/linux_repositories.html

A rolagem vertical da área principal funciona pela roda do mouse; quando o ponteiro está sobre uma lista com rolagem própria, essa lista recebe a rolagem.

### Instalações adicionais da versão 3.0.3

- VSCodium: repositório oficial `https://repo.vscodium.dev/` e pacote `codium`.
- Antares SQL: AppImage da API de releases oficial `https://github.com/antares-sql/antares/releases/latest`.
- Theia IDE: AppImage publicado pelo portal oficial Eclipse `https://www.eclipse.org/downloads/`.
- Unity Hub: AppImage x86_64 publicado no CDN oficial da Unity.
- AppImages ficam em `~/.local/opt/zorin-jarvis/`; a instalação não exige root.

### Fluxo de instaladores locais (3.0.4)

A tela Aplicativos oferece seleção de mídia local para itens assistidos. `.deb` usa `apt-get install` com `pkexec`; arquivos `.tar.gz` são inspecionados sem extração de caminhos arbitrários e apenas pacotes `.deb` nas pastas `DEBS`/`desktop-integration` são encaminhados ao APT; `.AppImage` é validado pelo cabeçalho ELF, copiado para o diretório do usuário e recebe tentativa de atalho; `.exe` exige Wine previamente instalado; `.run` e `.exe` exigem confirmação e são iniciados sem o J.A.R.V.I.S. afirmar que o assistente concluiu. Não há download automático de binários legados ou de terceiros.


## Migração de aplicativos e papel de parede (3.0.5)

No computador de origem, abra **Migração de aplicativos** e use **Coletar aplicativos deste PC para o pendrive**. Isso grava a lista de pacotes APT instalados manualmente, IDs Flatpak/Snap, aplicativos portáteis em `/opt` e `~/.local/opt`, e os `.deb` disponíveis no cache do APT. A mesma tela permite copiar o papel de parede GNOME atual.

No computador de destino, abra **Migração de aplicativos**, leia o inventário e marque individualmente os itens a restaurar. APT/Flatpak/Snap são instalados por seus gerenciadores; os arquivos portáteis são copiados para `~/.local/opt/zorin-jarvis-migrados`. O cache `.deb` é levado como apoio, mas dependências podem exigir internet. O wallpaper é validado por SHA-256 antes de ser aplicado.

A migração não copia o sistema operacional, bibliotecas centrais, drivers, configurações privadas, senhas ou dados pessoais. Não há garantia de compatibilidade entre arquiteturas ou versões diferentes.
