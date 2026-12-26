# KNOWLEDGE_EXPORT.md — Handoff do Projeto ANDOR

> Documento de transferência de conhecimento para novas conversas/agentes.
> Início sugerido de nova conversa: *"Leia `docs/KNOWLEDGE_EXPORT.md`, `AGENTS.md` e `SPEC.md` e vamos implementar a branch `feat/laptop-single-profile`."*

## 1. Estado do projeto
- Fase 1 completa em `main` (`github.com/wallacebartholomeu-dotcom/andor`).
- Perfil mono-tela `laptop-single` implementado e validado em boot real no `almeida-defensor` (Ubuntu 26.04.1 LTS), incluindo OSD leve (`scripts/andor-osd`), scratchpad ABNT2 (`code:49`), HUD com `BAT0` sem `DAT`/`HOL` e guia de bolso [ANDOR_ATALHOS_CELULAR.pdf](ANDOR_ATALHOS_CELULAR.pdf).
- Testes do daemon: 17/17 OK (`cd daemon && PYTHONPATH=. python3 -m unittest discover -s tests`).
- Fase 2 pendente: calibração dos 3 monitores no PC final (Milestone 2.1).

## 2. Decisões travadas
| Tema | Decisão |
| :-- | :-- |
| Compositor | Hyprland `0.57.2` via `ppa:cppiber/hyprland` (noble e resolute). Config nativa **Lua** (`andor.lua`), validável com `Hyprland --verify-config -c FILE`. |
| HUD | Waybar `0.16.0` lançado por `scripts/andor-hud` (fixa `output` no monitor BRIDGE via `andor-ctl status --json`). |
| Daemon | Python stdlib/asyncio (`daemon/andor_daemon`), sockets `.socket.sock`/`.socket2.sock` do Hyprland, estado em `~/.local/state/andor/state.json`. |
| Perfis | `~/.config/andor/profile` → `config/hypr/profiles/<perfil>.lua` (`laptop-dev`, `bridge-3mon`). Monitores físicos em `~/.config/andor/monitors.local.lua` (gerado por `detect-monitors.sh`, nunca versionado). |
| Sessão | Aditiva: `/usr/share/wayland-sessions/andor.desktop` + `/usr/local/bin/andor-session`. GNOME (`ubuntu*.desktop`, `gdm3`) intocado. |
| Isolamento do GNOME | `install-session.sh` mascara no usuário `waybar.service`, `mako.service`, `foot-server.service/.socket` (o APT os habilita globalmente). |
| Scripts | Idempotentes, com `--dry-run` e backup timestamped. |

## 3. Hardware e Resultados Medidos
- **Notebook atual (`almeida-defensor` — alvo principal do perfil mono-tela):**
  - SO / Kernel: Ubuntu `26.04.1 LTS` (`resolute`), kernel `7.0.0-56-generic` (GDM3/Wayland ativo).
  - CPU / RAM: Intel Core i7-8565U, **7,3 GiB RAM** (`7297 MiB`).
  - GPU híbrida verificada:
    - `card1` (`/dev/dri/by-path/pci-0000:00:02.0-card`, driver `i915`): Intel UHD Graphics 620 — possui `eDP-1` (`1366x768`, `connected`), `HDMI-A-1` (`disconnected`) e `/sys/class/backlight/intel_backlight`.
    - `card0` (`/dev/dri/by-path/pci-0000:01:00.0-card`, driver `amdgpu`): AMD Radeon R5 M230 / R7 M260DX / Radeon 520/610 Mobile (offload, sem saídas conectadas).
  - Energia: `AC`, `BAT0`.
  - Estado ANDOR já pronto: `Hyprland 0.57.2-1ppa4~1resolute1` (`ppa:cppiber/hyprland`), `waybar`, `fuzzel`, `foot`, `mako`, `/usr/share/wayland-sessions/andor.desktop`, `~/.config/andor/hypr` linkado e `gh` autenticado (`wallacebartholomeu-dotcom`). Falta apenas `brightnessctl` (requer `sudo apt install`).
- **Notebook anterior (`Acer Aspire A315-56`, Ubuntu 24.04.5, i5-1035G1, 7,5 GiB, `i915`):** onde a Fase 1 foi desenvolvida e validada (incluindo simulação headless de 3 monitores).
- **PC final (`Arquimedes-Corporativo-A`, Ubuntu 24.04.5, AMD Radeon Caicos/`radeon`, legacy KMS):** sessão ANDOR sobe, `backend: drm`, hardware cursor ativo nas 3 saídas.
- **RAM (`andor-check-ram`, 3 monitores):** **195,79 MB PSS** (raw RSS 373 MB) — limite 200 MB, PASS. Hyprland ~100 MB PSS, xdg-desktop-portal* ~43 MB, waybar ~27 MB, python daemon ~14 MB.

## 4. Gotchas verificados
1. `install.sh` bloqueia codenames fora de `noble`/`resolute` (22.04 `jammy` não tem Hyprland).
2. Launchpad pode retornar `503` transitório; `.deb` ficam em `/var/cache/apt/archives`. Contorno usado: copiar os `.deb` faltantes de outra máquina e `apt-get install --no-download`.
3. `hyprctl` com perfil `laptop-dev` em 3 monitores os coloca lado a lado em `y=0` → mouse não bate com a posição física. Resolve-se com `detect-monitors.sh --apply` (perfil `bridge-3mon`).
4. `VGA-1` sem EDID cai em `1024x768`; forçar modo (modeline `1920x1080` ou `video=VGA-1:1920x1080@60`). Sintaxe `modeline` aceita por `--verify-config`, **ainda não validada em runtime**.
5. Mapeamento físico observado: HOLOTABLE=`HDMI-A-1`, BRIDGE=`VGA-1`, DATAPAD=`DVI-D-1` (retrato; testar `transform` 1 vs 3). Teste live pendente: `hyprctl --batch "keyword monitor ..."`.
6. Rodar testes: `unittest discover` precisa de `PYTHONPATH=.` dentro de `daemon/`.
7. **GPU híbrida no `almeida-defensor`:** `card0` é `amdgpu` (sem KMS) e `card1` é `i915` (com `eDP-1`). O Aquamarine `0.16.0` **já ignora automaticamente** `card0` e seleciona `card1`. **Nunca** passar `/dev/dri/by-path/pci-0000:00:02.0-card` em `AQ_DRM_DEVICES`, pois o Aquamarine faz split por `:` e corrompe o caminho (se um dia precisar fixar GPU, usar `readlink -f` para `/dev/dri/cardN`).
8. **`brightnessctl` sem root no Ubuntu 26.04:** instalar com `--no-install-recommends` pula `brightness-udev`, gerando `Permission denied` em `/sys/class/backlight/*/brightness`. Instalar `brightness-udev` e incluir o usuário no grupo `video`.
9. **ABNT2 (`br`) vs `us` no scratchpad:** a tecla abaixo do `Esc` emite `apostrophe` em `br` e `grave` em `us`; usar keycode físico `code:49` em `keybinds.lua`.

## 5. Perfil mono-tela (`laptop-single`) — especificação
Mesmo repositório, novo perfil (não fork), **genérico** (sem fixar resolução hardcoded — usar `preferred` e adaptar layout à tela ativa).
- **Reaproveitar intacto:** install scripts, daemon, portais, fuzzel/foot/mako, paleta, modos F1/F2/F3 (cor de borda).
- **Adaptar:**
  - `profiles/laptop-single.lua`: saída interna `preferred` (`eDP-1` + fallback genérico), workspaces 1–9 sem regras por monitor.
  - Modos mapeiam para workspace âncora (1=RADAR, 2=WEB, 3=INTEL) quando `is_multi_monitor()` é falso; HOLOTABLE LOCK desabilitado/oculto.
  - HUD: ocultar indicadores `[DAT]/[HOL]` e `HOLO LOCK` sem multi-monitor; adicionar módulo `battery` (`BAT0`).
  - Layout para telas compactas (ex.: `1366x768`): monocle/maximizado rápido (`Super+M`) + scratchpad (`special workspace`) do `foot`.
  - Teclas Fn: brilho (`brightnessctl` sobre `intel_backlight`, instalar com aprovação `sudo`), volume (`wpctl`); tampa/suspensão opcional.
- **Verificação:** `--verify-config`, testes unitários dos modos sem multi-monitor, boot real na sessão ANDOR no `almeida-defensor` (checar GPU ativa via `hyprctl monitors`/log) e `andor-check-ram` < 200 MB (esperado ~150–170 MB).
- **Ganho medido no `almeida-defensor` (`free -m`):** GNOME (`2267 MiB` RAM + `1280 MiB` swap, `5030 MiB` available) → ANDOR (`1501 MiB` RAM + `0 MiB` swap, `5795 MiB` available): **−766 MiB RAM usada e −1280 MiB swap**. Layer audit: `202.32 MB PSS` (`Hyprland` 102.7 MB, 3× `xdg-desktop-portal*` 41.9 MB, `waybar` 28.0 MB, `andor-daemon` 15.7 MB).

## 6. Perfil do usuário e convenções
- Engenheiro sênior, português técnico e direto; regras completas em `AGENTS.md`.
- Ciclo: Especificar → Planejar → Implementar → Verificar → Commitar; 1 tarefa = 1 branch; Conventional Commits.
- `sudo`/APT/escrita em `/usr/share` exigem aprovação prévia.
- Contexto de uso: Google Antigravity (Electron), Chrome, Python (ASTERIX radar, sistema VADER).
- Grafos de conhecimento avaliados e descartados para o ANDOR (projeto pequeno/determinístico); Markdown versionado é suficiente.

## 7. Backlog imediato
1. `feat/pc-final-calibration` (2.1): validar teste live de monitores e incorporar em `detect-monitors.sh` (VGA 1080p, transform do DATAPAD, mapeamento por papel).
2. `feat/bridge-modes-full` (2.2) e `feat/hud-tactical-polish` (2.3) conforme `PLAN.md`.
*(Concluído: `feat/laptop-single-profile` — seção 5.)*
