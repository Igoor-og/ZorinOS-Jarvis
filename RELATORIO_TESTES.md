# Relatório de testes — Zorin J.A.R.V.I.S. 4.1

## Ambiente de execução dos testes

- Sistema: Windows (ambiente de desenvolvimento/distribuição deste pacote).
- Python: 3.12.10 (instalado para validação).
- Comando: `python -m unittest discover -s tests -v`
- Resultado final: **76 testes executados — 0 falhas, 0 erros (OK)**.

## Resumo por módulo

| Módulo de teste | Testes | Resultado |
|---|---:|---|
| `test_ai_assistant.py` | 10 | OK |
| `test_catalog_manager.py` | 11 | OK |
| `test_config_migration.py` | 10 | OK |
| `test_gui_startup.py` | 2 | OK |
| `test_installations.py` (7 existentes + 3 novos) | 10 | OK |
| `test_launcher.py` | 4 | OK |
| `test_assisted_downloads.py` | 7 | OK |
| `test_migration_apps.py` (existente) | 3 | OK |
| `test_migration_package.py` | 5 | OK |
| `test_personalization.py` | 7 | OK |
| `test_security.py` (existente) | 2 | OK |
| `test_shortcuts.py` (existente, ajustado para POSIX/Windows) | 5 | OK |

## Cobertura exigida x testes

1. **Executar os testes existentes** — 17 testes originais executados; dois ajustes de portabilidade:
   - `test_web_shortcut_targets_brave`: verificação de bit de execução agora somente em POSIX (Windows não expõe `st_mode` de execução).
   - `test_wallpaper_capture_and_restore_preserves_sha256`: correção em `wallpaper.py` para URIs `file:///C:/...`.
2. **Adicionar aplicativos** — `test_add_app_goes_to_custom_file_only`, validação e rejeição de comandos.
3. **Edição e remoção** — `test_edit_original_creates_override_without_changing_original`, `test_remove_marks_original_without_uninstalling`.
4. **Importação/exportação JSON** — `test_import_export_roundtrip`, `test_import_reports_invalid_items_without_stopping`, `test_export_configs`, `test_export_profiles`.
5. **Validação de respostas da IA** — aceitação, rejeição de `command/exec/script`, método inválido, URL não HTTPS, ID inválido, limite de 100 itens, extração de JSON com markdown.
6. **Regras de migração** — merge de regras, estados `DISPONIVEL`/`NAO_SUPORTADO`, validação de caminhos, inclusão/remoção, estimativa, coleta/restauração com SHA-256 e preservação de conflitos.
7. **Exclusão de dados sensíveis** — `test_sensitive_files_are_never_collected` (senhas, token, `.pem`, log e cache não copiados).
8. **Seleção de aplicativos** — `test_selected_items_logic` (helper puro extraído da GUI).
8a. **Atalhos e ícone do JARVIS** — `test_bulk_shortcuts_reports_each_result` (sucesso, já existente, falha), validade dos arquivos PNG/ICO, launcher POSIX com `Exec`/`Icon` e launcher Windows com `.bat` + `.lnk` contendo `IconLocation`.
8b. **Downloads oficiais** — registro com apenas HTTPS e hashes publicados (SHA-256 do OpenOffice e SHA-1 do XAMPP conferidos na página oficial), apps sem binário oficial marcados como `none`, rejeição de app desconhecido, chamada à URL correta com hash esperado, reutilização do instalador `.deb` e descarte do arquivo quando o hash não confere.
8c. **AppImages com SHA-256** — uso do `digest` publicado pela API do GitHub, leitura de `sha256_url` oficial, validação do campo `sha256` no catálogo e fallback para o `.deb` x86_64 oficial do mesmo release (caso Antares SQL v1.0.0).
8d. **Backup do catálogo** — `test_restore_original_creates_backup_before_clearing` confirma que as personalizações são copiadas para `catalogo/backups/` antes de limpar o catálogo do usuário.
9. **Personalização** — perfis embutidos, validação de valores, exportar/importar, respeito a capacidades do ambiente e aprovação do usuário, detecção KDE.
10. **Inicialização da interface** — `test_interface_starts_without_errors`: constrói `JarvisApp` e percorre todas as 13 páginas sem exceção (executado com sucesso no ambiente Windows).
11. **Correção de erros** — bugs encontrados e corrigidos durante a suíte:
    - campo `description` era confundido com `script` na whitelist de segurança;
    - caminhos relativos falhavam no Windows por diferença de caixa/8.3;
    - chave de API podia vazar em mensagens de erro da API;
    - perfil de aparência do pacote não era carregado quando o arquivo temporário não existia.

## Segurança verificada

- Campos de comando/script recusados no catálogo e em respostas de IA.
- Chave de API gravada com `0600` em POSIX e redigida em mensagens/relatórios.
- Endpoint somente HTTPS (localhost aceito apenas para teste local).
- SHA-256 conferido na restauração e no pacote de migração; arquivo alterado invalida o pacote.
- ZIP com caminho `../` rejeitado.
- Aplicativo recusa iniciar como root (verificado por código; `ensure_not_root`).

## Limitações documentadas

- **Requer Zorin OS/Ubuntu real:** instalação APT/Flatpak/Snap/AppImage, `pkexec`, captura/applicação de papel de parede via `gsettings` e temas do GNOME. Neste ambiente de desenvolvimento (Windows) essas operações são testadas com mocks e/ou validação de comandos, não executadas de fato.
- **Servidor gráfico em Linux:** o teste de inicialização da GUI é ignorado automaticamente quando não há `DISPLAY`; no Windows ele foi executado integralmente.
- **Pillow:** o editor de papel de parede depende de `python3-pil`; sem ele, a funcionalidade reporta instrução de instalação.
- **Nenhuma instalação é declarada concluída sem verificação real:** `install()` confirma o estado após o comando.
