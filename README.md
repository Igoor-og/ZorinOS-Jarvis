# Zorin J.A.R.V.I.S. 4.1

Assistente desktop em Python + Tkinter para **Zorin OS** e **Ubuntu**, focado em:
instalação segura de aplicativos, catálogo próprio, assistente de IA para montar
o catálogo, migração de configurações, personalização da aparência e migração
completa entre computadores via pendrive.

A identidade visual (azul escuro + ciano) foi preservada; a interface foi
modernizada com cartões em **duas colunas**, filtros, pesquisa e menu organizado.

---

## 1. Requisitos

- Zorin OS 17+ ou Ubuntu 22.04+ (prioridade), x86_64/amd64.
- Python 3.10+ e Tkinter.
- Opcional: `python3-pil` (Pillow) para o editor de papel de parede.
- Opcional: `flatpak`, `snap`, `pkexec` para os respectivos métodos de instalação.

```bash
sudo apt update
sudo apt install -y python3 python3-tk python3-pil
```

## 2. Instalação e execução

```bash
chmod +x iniciar_jarvis.sh
./iniciar_jarvis.sh
```

O script **recusa executar como root**. Instalações que exigem privilégio usam
`pkexec` somente no comando específico, nunca o aplicativo inteiro.

Também é possível:

```bash
python3 -m app.main
```

**No Windows** (apenas para pré-visualizar a interface, sem recursos de
instalação do sistema), dê duplo clique em `iniciar_jarvis.bat` ou execute
`python -m app.main` dentro da pasta do projeto.

## 3. Estrutura do projeto

```
app/
  main.py                  ponto de entrada
  core/
    paths.py               caminhos centralizados
    security.py            validação de caminhos/URLs, SHA-256, dados sensíveis
    system_info.py         informações básicas (compatibilidade 3.x)
    diagnostics.py         CPU, RAM, disco, ambiente gráfico, gerenciadores
    manifest.py            manifesto de migração com SHA-256
  gui/
    dashboard.py           janela principal e todas as páginas
    dialogs.py             editores de aplicativo/regras/IA/perfis
  services/
    applications.py        detecção e instalação segura (APT, repo, Flatpak, Snap, AppImage, local)
    catalog.py             catálogo original x personalizado (add/edit/remove/import/export)
    ai_assistant.py        prompt pronto, validação de resposta e API opcional
    ai_config.py           endpoint/modelo/chave (0600, nunca em logs)
    config_rules.py        regras de migração e análise de estado
    migration.py           coleta/restauração de configurações com SHA-256
    migration_apps.py      inventário de aplicativos e portáteis
    migration_package.py   pacote completo entre computadores
    personalization.py     temas, cores, ícones, cursores, fontes, dock e perfis
    customization.py       integração gsettings (tema/papel de parede)
    wallpaper.py           processamento, captura e restauração de papel de parede
    shortcuts.py           atalhos .desktop
    reports.py             relatórios JSON/TXT
  workers/task_runner.py   execução assíncrona com cancelamento
catalogo/                  JSONs e prompt (ver abaixo)
tests/                     suíte unittest
relatorios/                criado ao gerar relatórios
perfil_migracao/           criado ao coletar pacotes
```

### Arquivos de dados

| Arquivo | Finalidade |
|---|---|
| `catalogo/catalogo.json` | catálogo original de fábrica (nunca alterado) |
| `catalogo/catalogo_personalizado.json` | adições, edições, remoções e importações do usuário |
| `catalogo/configuracoes_permitidas.json` | regras de migração de fábrica |
| `catalogo/configuracoes_personalizadas.json` | regras criadas pelo usuário |
| `catalogo/perfis_aparencia.json` | perfis Gamer, Trabalho, Minimalista, Pessoal + personalizados |
| `catalogo/prompt_ia.txt` | prompt pronto para copiar |
| `catalogo/atalhos.json` | atalhos online e personalizados |

A chave de IA **não** fica no projeto: `~/.config/zorin-jarvis/ai_config.json`
(permissão 0600 em POSIX) e nunca é incluída em logs, relatórios ou pacotes.

## 4. Menu

- **INÍCIO** — Painel inicial.
- **GERENCIAMENTO** — Aplicativos · Assistente de IA · Gerenciador de instalações.
- **PERSONALIZAÇÃO** — Aparência e temas · Papéis de parede · Perfis personalizados.
- **MIGRAÇÃO** — Migrar aplicativos · Copiar configurações · Restaurar perfil.
- **FERRAMENTAS** — Atalhos · Diagnóstico · Histórico e relatórios.

## 5. Central de aplicativos

- Cartões em duas colunas com nome, categoria, descrição, método e situação.
- Pesquisa por texto, filtro por categoria e filtro por situação de instalação.
- Seleção individual, selecionar/desmarcar todos (respeitando os filtros).
- Botões: adicionar, editar, remover, importar JSON, exportar JSON, restaurar original.
- Métodos preservados: `apt`, `apt_repo`, `flatpak`, `snap`, `appimage`, `assisted`,
  `component`, `portable` e arquivos locais (`.deb`, `.tar.gz`, `.AppImage`, `.exe`, `.run`).
- **Remover do catálogo não desinstala o programa.**
- Nenhum comando ou identificador é inventado: o cadastro aceita somente campos
  conhecidos e validados; campos de comando/script são recusados.

## 5.1 Atalhos e ícone do J.A.R.V.I.S.

- A área **Atalhos** mostra os serviços em **duas colunas**, com caixa de seleção em cada cartão.
- Botões **Selecionar todos**, **Desmarcar todos** e **CRIAR ATALHOS SELECIONADOS** criam vários atalhos de uma vez; atalhos já existentes são mantidos (não sobrescritos).
- O aplicativo usa o ícone `catalogo/jarvis_icon.png` na janela e nos diálogos.
- O botão **CRIAR ÍCONE DO J.A.R.V.I.S. NO DESKTOP** (também clicável pelo ícone no Painel inicial) cria um atalho clicável na Área de Trabalho: `.desktop` no Linux (chamando `iniciar_jarvis.sh`) ou `.lnk` com ícone no Windows.

## 5.2 Downloads oficiais dos aplicativos assistidos

Os aplicativos que antes só tinham instalação manual agora possuem fonte
oficial cadastrada em `app/services/assisted_downloads.py`. Na tela de
aplicativos, use **BAIXAR OFICIAL** (por app) ou **BAIXAR OFICIAIS
SELECIONADOS**. O arquivo é baixado via HTTPS, validado pelo hash publicado
pelo projeto e salvo em `downloads/`.

| Aplicativo | Fonte verificada | Hash | Resultado |
|---|---|---|---|
| Apache OpenOffice 4.1.17 | `downloads.apache.org` (pacote DEB pt-BR x86-64) | SHA-256 publicado | Instalado automaticamente pelo instalador `.deb` existente |
| XAMPP 8.6.0 Linux x64 | SourceForge (projeto oficial Apache Friends) | SHA-1 publicado na página oficial | Baixado e validado; o `.run` é concluído manualmente (J.A.R.V.I.S. não executa scripts como root) |
| VisuAlg 3.0.7 | SourceForge (projeto oficial) + `visualg.com.br` | sem hash publicado | Baixado; é Windows, execute com Wine |
| BlueGriffon | GitHub oficial `therealglazou/bluegriffon` | — | Sem binário oficial; apenas código-fonte, continua assistido |
| Cisco IT Essentials v4.0 | — | — | Sem distribuição oficial encontrada; não usei cópias de terceiros |
| Simulador de Defeitos Intel | — | — | Sem download oficial encontrado; continua assistido |

O domínio antigo `visualg3.com.br` está estacionado em outro site; a interface
agora abre sempre a página oficial confirmada. Nenhum identificador ou comando
foi inventado e nenhum binário de terceiros é baixado automaticamente.

### Integridade dos AppImages

Quando o projeto publica um checksum (campo `sha256`/`sha256_url` no catálogo),
o download só é aceito se o SHA-256 conferir. Para releases no GitHub, o
J.A.R.V.I.S. usa o campo `digest: sha256:...` publicado pela própria API — sem
fixar uma versão. Se o release não publicar AppImage x86_64 mas publicar um
`.deb` x86_64 oficial (caso atual do Antares SQL), esse pacote é baixado,
validado pelo mesmo digest e instalado pelo caminho seguro já existente.

**Restaurar catálogo original** agora salva antes um backup datado em
`catalogo/backups/`, para nenhuma personalização do usuário ser perdida sem cópia.

## 6. Assistente de IA

### Modalidade A — prompt pronto

Botão **ADICIONAR APLICATIVOS COM IA** → informe os aplicativos desejados →
copie o prompt → cole em uma IA generativa → importe o JSON → revise → aprove.

O prompt solicita nome, categoria, método, identificador correto, pacote, página
oficial, compatibilidade com Zorin/Ubuntu, dependências e observações.

### Modalidade B — API opcional

Configure endpoint, modelo e chave (compatível com OpenAI). Sem chave, o modo
prompt continua funcionando normalmente.

Fluxo de segurança obrigatório:

```
você solicita → IA sugere → J.A.R.V.I.S. valida → você revisa → você aprova → catálogo
```

A IA **nunca executa comandos**: a resposta é tratada como dado, passa por
validação de campos (whitelist), URLs HTTPS, método e identificadores, e
somente após aprovação entra no catálogo. Nenhum script vindo de JSON é executado.

## 7. Cópia de configurações

Todos os aplicativos com regras aparecem em cartões de duas colunas. Estados:

- **DISPONÍVEL** — arquivos de configuração encontrados.
- **NÃO INSTALADO** — aplicativo não identificado neste computador.
- **SEM CONFIGURAÇÕES** — compatível, mas sem arquivos encontrados.
- **NÃO SUPORTADO** — sem regra segura cadastrada (botão para criar regra).

Cada cartão mostra pastas, quantidade de arquivos, tamanho estimado e opção de
pré-visualização. Há seleção individual, selecionar disponíveis, desmarcar,
exportar e restaurar. A coleta usa `SHA-256` e a restauração **nunca sobrescreve**
arquivos existentes.

A HOME inteira **nunca** é copiada. São excluídos por padrão: senhas, cookies,
tokens, credenciais, chaves privadas (`.pem`, `.key`, `id_rsa*`...), dados de
autenticação, sessões e cache desnecessário.

## 8. Personalização

Tema claro/escuro, cor de destaque, tema de ícones, cursor, fonte e dock são
oferecidos **somente quando o ambiente gráfico os suporta** (detecção via
`XDG_CURRENT_DESKTOP` + `gsettings`). Perfis prontos: **Gamer, Trabalho,
Minimalista e Pessoal**. Você pode salvar, exportar e importar seus próprios
perfis, além do editor de papel de parede (Pillow opcional).

## 9. Migração entre computadores

**Origem:** marque seções (aplicativos, portáteis, configurações, papel de
parede, perfis, atalhos) e gere o pacote em `perfil_migracao/`. Opcionalmente
gere um ZIP para o pendrive.

**Destino:** leia o inventário, confira integridade/arquitetura, marque as
seções e aplique. Pacotes APT/Flatpak/Snap são reinstalados pelos gerenciadores
oficiais; arquivos portáteis são copiados. Conflitos são preservados e um
relatório final é gerado.

> Copiar arquivos **não** substitui uma instalação correta. Dependências,
> permissões e arquitetura são verificados antes de qualquer aplicação.

## 10. Segurança

- Não executa o aplicativo como root; usa `pkexec` pontualmente.
- Comandos em lista (`subprocess.run` sem `shell=True`).
- URLs validadas (somente `https://`, exceto `localhost` para testes de API).
- SHA-256 em downloads/migrações; ELF validado em AppImages.
- Tarefas longas em threads com cancelamento seguro e logs na GUI.
- JSON e respostas de IA nunca executam código.
- Chave de API com permissão restrita e redigida em mensagens.

## 11. Testes

```bash
python3 -m unittest discover -s tests -v
```

76 testes cobrindo: instalações (existentes), downloads oficiais com validação de hash, SHA-256 de AppImages via digest do GitHub/arquivo oficial, catálogo (adição/edição/remoção/
import/export), IA (prompt, validação, API simulada, sigilo da chave), regras de
migração, exclusão de dados sensíveis, SHA-256/restauração, personalização,
pacote de migração, seleção de aplicativos, criação em lote de atalhos, ícone/launcher do J.A.R.V.I.S. e inicialização da interface.

Consulte `RELATORIO_TESTES.md` para resultados e limitações de plataforma.

## 12. Limitações

- Recursos de GNOME (`gsettings`) dependem do ambiente real; em KDE/XFCE os
  controles incompatíveis são desabilitados.
- Instalações/apt e captura de papel de parede requerem Zorin/Ubuntu real.
- Pillow é necessário apenas para o editor de imagens.
- Nenhuma operação de instalação é declarada como concluída sem verificação real.
