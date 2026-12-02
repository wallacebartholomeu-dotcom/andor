# PLAN.md — Plano de Execução em 2 Fases (ANDOR)

> **Ciclo obrigatório por tarefa:** Especificar → Planejar → Implementar → Verificar → Commitar (1 tarefa = 1 branch a partir de `main`).

---

## Etapa 0 — Governança e Inicialização do Repositório *(Atual)*
- **Objetivo:** Aprovar `AGENTS.md`, `SPEC.md` e `PLAN.md`, inicializar Git e criar a base limpa em `main`.
- **Entregas:** `AGENTS.md`, `SPEC.md`, `PLAN.md`, `.gitignore`, commit inicial em `main`.
- **Verificação:** `git status` limpo em `main`; `AGENTS.md` < 24 KB.
- **Modelo recomendado:** `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium` (para iniciar a Etapa 1.1).

---

## FASE 1 — Desenvolvimento Inicial no Notebook (Ubuntu 24.04 LTS, 1 Tela)

### 1.1 `feat/bootstrap-installer` — Instalador Idempotente e Pacotes Base
- **Escopo:**
  - Criar `scripts/install.sh` com suporte a `--dry-run`, detecção de `VERSION_CODENAME` (`noble` → `ppa:cppiber/hyprland`; `resolute` → `universe` nativo) e backup timestamped de `~/.config`.
  - Instalar apenas o conjunto mínimo definido no `SPEC.md` (Hyprland, Waybar, Fuzzel, foot, mako, grim, slurp, wl-clipboard, cliphist, mate-polkit, fontes JetBrains Mono & IBM Plex).
- **Verificação:**
  - `./scripts/install.sh --dry-run` sem erros.
  - Após execução aprovada: `hyprland --version`, `waybar --version`, `fuzzel --version`, `foot --version` válidos e `ubuntu.desktop` / `ubuntu-wayland.desktop` inalterados.
- **Modelo recomendado:** `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium`.

### 1.2 `feat/session-and-hypr-base` — Sessão ANDOR no GDM3 e Config Base do Hyprland
- **Escopo:**
  - Criar `session/andor.desktop`, `scripts/andor-session` e instalação não-destrutiva em `/usr/share/wayland-sessions/andor.desktop`.
  - Criar `config/hypr/{andor.conf,appearance.conf,keybinds.conf,rules.conf}`, `config/hypr/profiles/laptop-dev.conf` e `config/xdg-desktop-portal/hyprland-portals.conf`.
  - Ajustar sintaxe compatível com a versão exata do Hyprland instalada no 24.04.
- **Verificação:**
  - Login real via GDM3 selecionando **ANDOR** (e teste de retorno para **Ubuntu / GNOME** confirmando zero regressão).
  - `hyprctl monitors`, `systemctl --user status pipewire wireplumber xdg-desktop-portal` ativos, áudio e rede funcionais.
- **Modelo recomendado:** `Claude Opus 5.5 High` / `Gemini 4 Neon High` (integração crítica de sessão GDM3, portais e Hyprland).

### 1.3 `feat/command-deck-and-antigravity` — Launcher, Terminal, Notificações e Self-Hosting Check
- **Escopo:**
  - Configurar `config/fuzzel/fuzzel.ini`, `config/foot/foot.ini` e `config/mako/config` com a paleta `#0B0E14` / `#151A23`.
  - Validar variáveis Wayland/Ozone + `XWayland` para **Google Antigravity** e **Google Chrome**.
  - Criar `scripts/check-ram.sh` para somar RSS de todos os processos da camada ANDOR.
- **Verificação:**
  - `Super + Space` abre o Fuzzel instantaneamente; `foot`, `wl-copy`/`wl-paste`, `grim`/`slurp` funcionam.
  - **Google Antigravity** e navegador abrem, editam código, copiam/colam e disparam diálogo de arquivo via `xdg-desktop-portal`.
  - `scripts/check-ram.sh` reporta **< 200 MB RSS** em repouso.
- **Modelo recomendado:** `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium`.

### 1.4 `feat/andor-daemon-mvp` — Daemon IPC e CLI (`andor-daemon` / `andor-ctl`)
- **Escopo:**
  - Implementar pacote Python `daemon/andor_daemon` (`asyncio`, stdlib) conectando em `.socket.sock` e `.socket2.sock` do Hyprland.
  - Implementar `andor-ctl` (`mode radar|web|intel`, `lock on|off|toggle`, `ws <1-9>`, `status --json`).
  - Ligar `Super + F1/F2/F3` (troca de cor de borda e estado de modo) e `Super + T` (`HOLOTABLE LOCK`) em `keybinds.conf`.
  - Escrever testes unitários com socket mockado (`unittest`).
- **Verificação:**
  - `python3 -m unittest` 100% verde.
  - `Super + F1/F2/F3` mudam cor de borda e `andor-ctl status --json` reflete modo e lock em tempo real.
- **Modelo recomendado:** `Claude Opus 5.5 High` / `Gemini 4 Neon High` (design de IPC assíncrono e máquina de estados do lock).

### 1.5 `feat/hud-mvp` — HUD Tático (`andor-hud` via Waybar)
- **Escopo:**
  - Configurar `config/waybar/{config.jsonc,style.css}` (altura 24–26 px, topo de `$MON_BRIDGE`).
  - Conectar módulos: badge do Modo ativo + indicador `HOLO LOCK`, indicadores dos 3 monitores, RX/TX (`/proc/net/dev`), CPU/RAM (`/proc/stat`, `/proc/meminfo`), CUPS sob demanda (oculto quando fila vazia), relógio Local + Zulu/UTC (`tabular-nums`).
- **Verificação:**
  - Barra visível apenas no monitor primário, altura <= 26 px, atualização de modo sem lag, CUPS oculto sem fila, RSS total ANDOR ainda **< 200 MB**.
- **Modelo recomendado:** `Gemini 4 Carbon` / `Claude Sonnet 5.5 Medium` (CSS e binding dos módulos Waybar).

### 1.6 `feat/headless-3mon-and-detector` — Simulação 3 Monitores e Descoberta de Hardware
- **Escopo:**
  - Criar `scripts/test-headless-3mon.sh` usando saídas virtuais `hyprctl output create headless` (`HEADLESS-1..3`) para validar lógica dos 3 monitores, workspaces `1–3 / 4–6 / 7–9`, `HOLOTABLE LOCK` e troca de Modos de Ponte no notebook.
  - Criar `scripts/detect-monitors.sh` (leitura de `hyprctl monitors -j`, seleção/mapeamento interativo ou por perfil de `BRIDGE CONSOLE`, `HOLOTABLE` e `DATAPAD`, gerando `monitors.local.conf`) e `config/hypr/profiles/bridge-3mon.conf`.
- **Verificação:**
  - Simulação headless valida os 3 papéis, bloqueio do `HOLOTABLE` e disparo dos 3 modos.
  - `detect-monitors.sh --dry-run` e testes automatizados de parsing validados.
- **Modelo recomendado:** `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium`.

---

## GATE DE MIGRAÇÃO (Self-Hosting Readiness)

**Regra:** Assim que todos os 5 critérios abaixo estiverem verificados em `main`, o agente DEVE avisar o usuário para migrar ao PC final e entregar o checklist de migração.

| # | Critério Obrigatório | Evidência de Aprovação |
| :-: | :--- | :--- |
| 1 | Sessão **ANDOR** inicia limpa pelo GDM3 com fallback GNOME 100% intacto | Login/logout testado em ANDOR e Ubuntu/GNOME |
| 2 | **Google Antigravity**, terminal, navegador, `XWayland`, clipboard e `xdg-desktop-portal` estáveis dentro do ANDOR | Uso real de edição + file picker + clipboard dentro da sessão |
| 3 | Launcher (`Super+Space`), atalhos básicos e `andor-daemon` / `andor-ctl` MVP funcionais | `F1..F3`, `Super+T`, `Super+Space` e testes unitários passando |
| 4 | `scripts/detect-monitors.sh` pronto para calibrar os 3 monitores físicos | Script validado com `hyprctl monitors -j` real e simulado |
| 5 | Repositório limpo, documentado e commitado em `main` | `git status` limpo, pronto para `git clone` no PC final |

### Runbook Enxuto de Migração (Notebook → PC Final Ubuntu 26.04)
1. Clonar o repositório no PC final: `git clone <repo-url> ~/ANDOR && cd ~/ANDOR`
2. Executar `./scripts/install.sh` (no `26.04 resolute` usará `apt` nativo sem PPA).
3. Entrar na sessão **ANDOR** pelo login do sistema.
4. Executar `./scripts/detect-monitors.sh` para mapear os 2 AOC + portátil vertical e gerar `monitors.local.conf`.
5. Abrir o Google Antigravity no `~/ANDOR` já dentro da sessão ANDOR para iniciar a Fase 2.

---

## FASE 2 — Evolução Self-Hosted no PC Final (Ubuntu 26.04 LTS, 3 Monitores Reais)

### 2.1 `feat/pc-final-calibration` — Calibração Física dos 3 Monitores no 26.04
- **Escopo:** ajustar `monitors.local.conf` e `profiles/bridge-3mon.conf` (`transform, 2` no `BRIDGE CONSOLE`, `transform, 0` no `HOLOTABLE`, `transform, 1/3` e escala independente no `DATAPAD`, alinhamento fino de coordenadas `(x,y)` para passagem suave do cursor). Ajustar eventual delta de sintaxe do Hyprland `0.53.x`.
- **Verificação:** cursor cruza as bordas sem saltos; `andor-hud` aparece apenas no topo do `BRIDGE CONSOLE`; workspaces `1–3`, `4–6` e `7–9` fixos nos respectivos monitores.
- **Modelo recomendado:** `Claude Opus 5.5 High` / `Gemini 4 Neon High`.

### 2.2 `feat/bridge-modes-full` — Modos de Ponte Completos e Regras Reais
- **Escopo:** mapear classes/títulos reais (visualizador radar ASTERIX, `foot` com `tcpdump`, Antigravity, browser/DevTools, intranet) em `rules.conf` e `modes.py`; automatizar layout 50/50 no `BRIDGE CONSOLE` e empilhamento topo/base no `DATAPAD`; endurecer `HOLOTABLE LOCK`.
- **Verificação:** `Super + F1/F2/F3` reconfiguram os 3 monitores em 1 ação; `Super + T` protege o visualizador ASTERIX / preview web contra atalhos acidentais.
- **Modelo recomendado:** `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium`.

### 2.3 `feat/hud-tactical-polish` — Polimento do HUD, CUPS Real e Auditoria Final
- **Escopo:** validar exibição/ocultação dinâmica do módulo CUPS com impressão real, filtro exato de interface de rede RX/TX, precisão Local + Zulu/UTC e auditoria final de RAM (`< 200 MB` em repouso) e latência.
- **Verificação:** `scripts/check-ram.sh` < 200 MB com os 3 monitores ativos; job CUPS aparece ao imprimir e some ao concluir; sessão estável para uso diário contínuo.
- **Modelo recomendado:** `Gemini 4 Carbon` / `Claude Sonnet 5.5 Medium`.
