# Relatório de modificações — Zorin J.A.R.V.I.S. 4.1

Versão anterior: 3.0.5 · Nova versão: **4.1**
Backup integral da versão original: `C:\Users\servcameras1\Documents\Jarvis\Zorin_JARVIS_ORIGINAL_BACKUP`

## 1. Preservação

- Mantidos todos os recursos existentes: instalação APT/repo oficial/Flatpak/Snap/AppImage/assistida/local, atalhos, papel de parede, migração de aplicativos e configurações, relatórios e TaskRunner assíncrono.
- Catálogo original (`catalogo.json`) **não foi alterado**.
- Identidade visual (azul escuro `#071321`, painéis `#0D2032`, ciano `#42D9F5`) preservada.
- Compatibilidade Zorin OS / Ubuntu mantida; nenhum comando ou ID de pacote foi inventado.

## 2. Novos módulos

| Arquivo | Mudança |
|---|---|
| `app/services/catalog.py` | Novo. Separa catálogo original do personalizado; adicionar, editar, remover (sem desinstalar), importar, exportar, restaurar; validação rígida proibindo campos de comando. |
| `app/services/ai_assistant.py` | Novo. Prompt pronto, extração/validação de JSON da IA, cliente OpenAI-compatible opcional. IA nunca executa comandos. |
| `app/services/ai_config.py` | Novo. Endpoint/modelo/chave em `~/.config/zorin-jarvis/ai_config.json` com 0600; chave redigida em logs. |
| `app/services/config_rules.py` | Novo. Regras originais x personalizadas, análise de estados, estimativa de tamanho, exclusão sensível global, criação de regras. |
| `app/services/personalization.py` | Novo. Perfis Gamer/Trabalho/Minimalista/Pessoal, detecção de ambiente, aplicação via `gsettings`, exportar/importar. |
| `app/core/diagnostics.py` | Novo. CPU, memória, armazenamento, kernel, ambiente gráfico, gerenciadores de pacotes e avaliação de compatibilidade. |
| `app/services/migration_package.py` | Novo. Pacote completo entre PCs (apps, portáteis, configs, papel de parede, perfis, atalhos, relatório), inventário com SHA-256, ZIP, verificação de arquitetura. |
| `app/gui/dialogs.py` | Novo. Editores de aplicativo, regras, assistente de IA, configuração de API e perfil. |
| `app/services/jarvis_launcher.py` | Novo. Cria ícone clicável do J.A.R.V.I.S. na Área de Trabalho (`.desktop` no Linux, `.lnk` no Windows). |
| `catalogo/jarvis_icon.png` / `.ico` | Novos. Ícone do aplicativo, gerado sem dependências externas. |
| `app/services/assisted_downloads.py` | Novo. Fontes oficiais verificadas via navegador para os apps assistidos, download HTTPS com validação de hash e instalação segura do pacote OpenOffice. |

## 3. Módulos refatorados

- `app/core/paths.py` — funções centralizadas para todos os caminhos de dados (inclui perfis, regras, IA e pacote).
- `app/core/security.py` — padrões sensíveis globais, validação de URL HTTPS, leitura segura de JSON, permissão 0600.
- `app/services/migration.py` — reutiliza `config_rules`, adiciona estimativa e exportação de configurações; reforça integridade.
- `app/services/wallpaper.py` — correção de caminhos `file:///` no Windows; captura/restauração mantidas.
- `app/services/applications.py` — `_download()` agora aceita hash esperado (SHA-256/SHA-1/MD5) e descarta o arquivo se não conferir; AppImages validam SHA-256 via `digest` da API do GitHub, `sha256_url` oficial ou campo `sha256` do catálogo; releases sem AppImage x86_64 usam o `.deb` oficial do mesmo release (Antares SQL).
- `app/core/security.py` — `hash_file()` genérico (SHA-256 mantido como padrão).
- `app/services/catalog.py` — `restore_original_catalog()` grava backup datado em `catalogo/backups/` antes de limpar o catálogo do usuário; campos `sha256`/`sha256_url` passam a ser aceitos e validados.
- `app/main.py` — versão 4.1, validação de imports antes de abrir a janela.
- `iniciar_jarvis.sh` — versão 4.1, continua recusando root.
- `iniciar_jarvis.bat` (novo) — atalho para Windows, apenas pré-visualização da interface.
- `tests/test_shortcuts.py` — asserção de permissão de execução limitada a POSIX (Windows não expõe bits exec).

## 4. Interface (`app/gui/dashboard.py`)

- Menu reorganizado em 5 grupos (INÍCIO, GERENCIAMENTO, PERSONALIZAÇÃO, MIGRAÇÃO, FERRAMENTAS) e agora com **barra de rolagem lateral**, acessível também pela roda do mouse, para telas pequenas.
- Central de aplicativos com **duas colunas**, cartões modernos, pesquisa, filtro por categoria e por situação, seleção individual/todos.
- Botões **BAIXAR OFICIAL** e **BAIXAR OFICIAIS SELECIONADOS** na tela de aplicativos, com fontes e hashes confirmados nas páginas oficiais via MCP browse.
- Área **Atalhos** com cartões em **duas colunas**, seleção individual/todos e criação em lote; atalhos existentes são preservados.
- Ícone do J.A.R.V.I.S. na janela/diálogos e botão que cria um ícone clicável do aplicativo na Área de Trabalho.
- Botões de gerenciamento do catálogo e botão **ADICIONAR APLICATIVOS COM IA**.
- Páginas novas: Assistente de IA, Aparência e temas, Perfis personalizados, Diagnóstico, Restaurar perfil (pacote completo).
- Copiar configurações com cartões em duas colunas, estados, pré-visualização, tamanho estimado e criação de regras.
- Migração de aplicativos com seleção de seções e geração de ZIP para pendrive.
- Histórico e relatórios com geração de JSON/TXT.
- Helper puro `selected_items()` extraído para testar a seleção sem depender da GUI.

## 5. Dados

- Novo: `catalogo/catalogo_personalizado.json`, `configuracoes_personalizadas.json`, `perfis_aparencia.json`, `prompt_ia.txt`.
- `configuracoes_permitidas.json` — regra adicional e conservadora para `unity-hub`; demais coberturas podem ser cadastradas pelo usuário via interface.
- `atalhos.json` e `personalizacoes.json` preservados.

## 6. Documentação

- `README.md` — instalação, uso, arquitetura, segurança e limitações.
- `RELATORIO_TESTES.md` — resultados e limitações.
- `MeLEIA.md` — início rápido atualizado.

## 7. Segurança reforçada

- IA e JSON importado são dados passivos: whitelist de campos, proibição de `command/exec/script/shell`.
- Exclusão global de senhas, cookies, tokens, credenciais, chaves privadas, autenticação, sessões e cache.
- URLs somente HTTPS (localhost permitido apenas para teste de API).
- SHA-256 em arquivos coletados, pacote de migração e downloads; integridade validada antes de restaurar.
- Nenhuma execução de aplicativo inteiro como root; `pkexec` pontual.
- Chave de IA nunca em logs/relatórios/pacote.
