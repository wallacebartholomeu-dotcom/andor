# SPEC.md — Suíte ANDOR (`Agentic Native Desktop for Operations & Radar`)

## 1. Visão Geral e Requisitos Não-Funcionais
**ANDOR** (anagrama de **RONDA**) é uma suíte de ambiente gráfico Wayland ultraleve para estação de engenharia e operações (visualização radar ASTERIX, captura UDP/`tcpdump`, desenvolvimento web e acesso a intranet/internet).

### Metas e Orçamento de RAM em Repouso (< 200 MB RSS)
| Componente | Processo | Meta de RAM (RSS) |
| :--- | :--- | :--- |
| Compositor Wayland | `Hyprland` | ~55–75 MB |
| HUD Tático | `waybar` (`andor-hud`) | ~18–25 MB |
| Daemon de Orquestração | `python3 -m andor_daemon` | ~15–20 MB |
| Notificações | `mako` | ~6–10 MB |
| Polkit Agent | `mate-polkit` | ~10–15 MB |
| Clipboard Daemon | `wl-paste` + `cliphist` | ~4–8 MB |
| Portal Backends (sob demanda) | `xdg-desktop-portal-{hyprland,gtk}` | ~15–22 MB |
| **Total em repouso (camada ANDOR)** | — | **~123–175 MB (< 200 MB)** |

*(Nota: `fuzzel`, `foot` e `XWayland` são carregados sob demanda; `XWayland` permanece inativo até a primeira janela X11).*

### Escopo Negativo vs. Essenciais Preservados
- **Proibido (Zero Bloat):** UI/applet de Bluetooth, suíte Office, indexadores de arquivos (`tracker`/`baloo`), lojas gráficas (`snap-store`/`gnome-software`), docks laterais ou widgets decorativos.
- **Essenciais Preservados:** `NetworkManager` (conectividade e `nmcli`), `PipeWire` + `WirePlumber` (`pipewire-pulse`), `CUPS` (fila de impressão ativa; indicador no HUD oculto quando fila vazia), `XWayland` sob demanda, `xdg-desktop-portal` (diálogos de arquivo, impressão e screen sharing em navegadores).

---

## 2. Auditoria de Ambientes e Stack Travada (24.04 Dev vs. 26.04 Target)

### Ambiente Atual Verificado (Notebook de Desenvolvimento)
- **OS:** Ubuntu `24.04.5 LTS` (`noble`), kernel `6.8.0-151-generic`, Display Manager `gdm3` (sessão atual `X11` `ubuntu:GNOME`; `ubuntu-wayland.desktop` presente).
- **Hardware:** Acer Aspire A315-56, Intel Core i5-1035G1 (8 threads), **7.5 GiB RAM**, GPU **Intel Iris Plus Graphics G1 (Ice Lake)** com driver kernel `i915` (suporte nativo DRM/KMS/Mesa Wayland).
- **Saídas DRM:** `eDP-1` (`1366x768`, conectado), `HDMI-A-1` (desconectado).
- **Serviços já ativos no host:** `pipewire`, `pipewire-pulse`, `wireplumber`, `xdg-desktop-portal`, `cups`, `NetworkManager`, `gdm3`.
- **Ferramentas/Pacotes já presentes:** `xwayland`, `xdg-desktop-portal-gtk`, `python3` (`3.12.3`), `python3-cups`, `cups-client`, `jq`, `socat`, `tcpdump`, `pavucontrol`, `network-manager-gnome`, Antigravity (`/opt/antigravity/antigravity`, CLI `~/.local/bin/agy`).

### Decisão de Stack e Empacotamento
| Papel | Escolha Travada | Notebook (`24.04 noble`) | PC Final (`26.04 resolute`) | Justificativa Técnica |
| :--- | :--- | :--- | :--- | :--- |
| Compositor | **Hyprland** | PPA `ppa:cppiber/hyprland` (`candidate=NONE` no APT padrão) | APT oficial `universe` (`0.53.3+ds-4` + `xdg-desktop-portal-hyprland 1.3.11`) | Evita compilação manual ou Nix/`nixGL` no 24.04 e usa pacote nativo no 26.04. |
| HUD Tático (`andor-hud`) | **Waybar** | APT oficial (`0.9.24`) | APT oficial (`0.15.0`) | `quickshell` e `libgtk4-layer-shell0` não existem no APT oficial (24.04/26.04). Waybar é C++/GTK3 layer-shell nativo (~20 MB), zero atrito de build e suporta módulos customizados JSON/sinais. |
| Command Deck (`Super+Space`) | **Fuzzel** | APT oficial (`1.9.2`) | APT oficial (`universe`) | Wayland nativo, <10 MB, boot instantâneo (`rofi 1.7.5` no 24.04 é X11-only). |
| Terminal Tático | **foot** | APT oficial (`1.16.2`) | APT oficial | Servidor/cliente Wayland nativo ultraleve (~8 MB), renderização nítida para `tcpdump`/logs. |
| Daemon / CLI | **Python 3 (`asyncio`, stdlib)** | Python `3.12.3` instalado | Python 3 nativo | Conexão direta via Unix socket sem deps externas; ~15 MB RAM; contrato JSON desacoplado permite port futuro para Rust sem quebrar HUD/configs. |
| Notificações / Captura / Auth | `mako-notifier`, `grim`, `slurp`, `wl-clipboard`, `cliphist`, `mate-polkit` | APT oficial | APT oficial | Conjunto mínimo Wayland sem dependências de DE pesadas. |
| Tipografia | `fonts-jetbrains-mono`, `fonts-ibm-plex` | APT oficial | APT oficial | Monospace tática nítida com `tabular-nums` para telemetria e relógio Zulu. |

> **Decisão Confirmada (Hyprland `0.57.2` — Config Lua Nativa):** O PPA `ppa:cppiber/hyprland` (com suporte oficial a `noble` 24.04 e `resolute` 26.04) entrega **Hyprland `0.57.2`**, cujo motor de configuração é nativamente **Lua** (`config/hypr/andor.lua`, validável offline via `Hyprland --verify-config -c FILE`), além de `waybar 0.16.0`, `fuzzel 1.12.0` e `xdg-desktop-portal-hyprland 1.5.0`. Manter o mesmo PPA em 24.04 e 26.04 elimina divergência de sintaxe (`.conf` 0.53 vs `.lua` 0.57+) entre o notebook e o PC final.

> **Isolamento do GNOME contra Units do APT:** Os pacotes `waybar`, `mako-notifier` e `foot` habilitam units em `/etc/systemd/user/graphical-session.target.wants/`. O script `scripts/install-session.sh` mascara esses units no escopo do usuário (`~/.config/systemd/user/`) para impedir qualquer interferência na sessão GNOME (X11/Wayland) e deixar a sessão ANDOR controlar seu próprio ciclo de vida.

---

## 3. Identidade Visual (*Andor / Rogue One*)

### Paleta e Tokens Semânticos
- **Canvas Principal (Obsidiana):** `#0B0E14`
- **Superfície Elevada / Painéis (Grafite):** `#151A23`
- **Borda Inativa / Divisores:** `#263042`
- **Texto Primário:** `#E6EDF3`
- **Texto Secundário / Rótulos:** `#8B949E`
- **Modo `RADAR OPS` (`Super + F1` — Vermelho Imperial):** `#D9383A`
- **Modo `DEV FORGE` (`Super + F2` — Âmbar Tático):** `#F59E0B`
- **Modo `INTEL` (`Super + F3` — Ciano Tático):** `#06B6D4`
- **Estado `HOLOTABLE LOCK` (`Super + T` — Alerta Laranja):** `#F97316`

### Regras Estéticas do Compositor
- `border_size = 2` (1–2 px limpos, sem gradiente decorativo).
- `rounding = 2` (arestas técnicas secas).
- `gaps_in = 4`, `gaps_out = 6` (aproveitamento máximo de área útil).
- `blur = false`, `drop_shadow = false` (latência visual mínima e menor uso de GPU/RAM).
- Animações curtas e secas (`100–150 ms`, curva linear/exponencial rápida) apenas para feedback de foco/workspace.

---

## 4. Geometria Física (3 Monitores), Papéis Lógicos e Perfis

### Topologia Física do PC Final
```text
+------------------+-------------------------------+
|                  |          HOLOTABLE            |
|                  |  AOC Paisagem (transform, 0)  |
|     DATAPAD      |      Workspaces: 4, 5, 6      |
|  Portátil        +-------------------------------+
|  Retrato 90/270° |        BRIDGE CONSOLE         |
|  (transform,1/3) |   AOC Paisagem 180° (trans,2) |
|  Workspaces:     |   [HUD 24-26px no topo]       |
|  7, 8, 9         |   Primário — Workspaces: 1,2,3|
+------------------+-------------------------------+
```

### Abstração por Papéis Lógicos
Para desacoplar scripts e modos dos nomes físicos de saída (`DP-*`, `HDMI-*`, `eDP-1`, `HEADLESS-*`), o script `scripts/detect-monitors.sh` gera `~/.config/andor/monitors.local.conf` (não versionado) definindo:
- `$MON_BRIDGE`: monitor primário inferior (`transform, 2` no PC final; `eDP-1` no notebook). Workspaces `1, 2, 3` (`persistent:true`).
- `$MON_HOLO`: monitor superior (`transform, 0`; `HEADLESS-2` no modo simulação). Workspaces `4, 5, 6` (`persistent:true`).
- `$MON_DATA`: monitor esquerdo vertical (`transform, 1` ou `3`, escala independente; `HEADLESS-3` no modo simulação). Workspaces `7, 8, 9` (`persistent:true`).

### Perfis de Ambiente
- `profiles/laptop-dev.conf`: ativa apenas `$MON_BRIDGE = eDP-1` com workspaces `1–9` acessíveis localmente (ou mapeados para `HEADLESS-1..3` durante testes via `scripts/test-headless-3mon.sh`).
- `profiles/bridge-3mon.conf`: importa `monitors.local.conf`, fixa os ranges de workspaces por monitor e ativa a barra HUD exclusivamente em `$MON_BRIDGE`.

---

## 5. Modos de Ponte (`Super + F1/F2/F3`) e `HOLOTABLE LOCK` (`Super + T`)

| Modo | Atalho | Cor Borda | `$MON_HOLO` (WS 4–6) | `$MON_BRIDGE` (WS 1–3) | `$MON_DATA` (WS 7–9) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **RADAR OPS** | `Super + F1` | `#D9383A` | Visualizador ASTERIX sem bordas (fullscreen/travado) | Split 50/50: IDE/Código + Terminal UDP (`tcpdump`) | Topo: Specs/Checklists; Base: Logs em tempo real |
| **DEV FORGE** | `Super + F2` | `#F59E0B` | Browser Preview + DevTools | 100% dedicado à IDE / Google Antigravity / PyCharm | Topo: Docs de API; Base: Painel/Terminal Auxiliar |
| **INTEL** | `Super + F3` | `#06B6D4` | Painel leve de telemetria / status | Navegação Internet / Intranet | Planilhas / Referências verticais |

### Semântica de `HOLOTABLE LOCK` (`Super + T`)
- Workspaces `4–6` estão vinculados exclusivamente a `$MON_HOLO` — alternar workspaces em `$MON_BRIDGE` nunca altera `$MON_HOLO`.
- Quando `HOLOTABLE LOCK` está ativo (`lock = true`):
  1. `andor-ctl` bloqueia comandos de troca de workspace, foco forçado ou movimentação de janelas em `$MON_HOLO`.
  2. `andor-daemon` monitora `.socket2.sock`; caso uma janela tente abrir ou roubar foco em `$MON_HOLO` fora da regra do modo ativo, ou ocorra mudança indesejada de workspace, o daemon restaura o workspace travado e redireciona novas janelas para `$MON_BRIDGE`.
  3. O HUD exibe o indicador `[HOLO:LOCK]` em `#F97316`.

---

## 6. Arquitetura de Orquestração e HUD

### `andor-daemon` e `andor-ctl`
- **Comunicação com Hyprland:** leitura de eventos em `$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket2.sock` e envio de comandos batch via `.socket.sock`.
- **Socket do Daemon:** `$XDG_RUNTIME_DIR/andor/daemon.sock` (protocolo JSON por linha: request/response + push de estado para o HUD).
- **Estado Persistido:** `$XDG_STATE_HOME/andor/state.json` (`mode`, `holo_lock`, `locked_ws`).
- **Interface CLI (`andor-ctl`):**
  - `andor-ctl mode <radar|web|intel>` — aplica cor de borda, layouts/regras de janela e foca workspaces alvo nos 3 monitores.
  - `andor-ctl lock [on|off|toggle]` — controla `HOLOTABLE LOCK`.
  - `andor-ctl ws <1-9>` / `andor-ctl move-ws <1-9>` — despacho seguro respeitando `HOLOTABLE LOCK`.
  - `andor-ctl status [--json]` — retorna estado atual (consumido pelo HUD e scripts de teste).

### `andor-hud` (Waybar 24–26 px, apenas em `$MON_BRIDGE`)
- **Esquerda:**
  - Badge do Modo ativo (`RADAR OPS` | `DEV FORGE` | `INTEL`) com cor semântica.
  - Badge `HOLO LOCK` (visível/destacado quando ativo).
  - Indicadores compactos dos 3 monitores e seus workspaces ativos (`[DATA:7] [HOLO:4] [BRIDGE:1]`).
- **Direita:**
  - Tráfego de rede **RX/TX** em tempo real (lido direto de `/proc/net/dev` na interface padrão ativa, sem subprocessos pesados).
  - **CPU / RAM** (lido de `/proc/stat` e `/proc/meminfo`).
  - **CUPS Print Queue:** módulo customizado em Python/shell (`lpstat -o` / `python3-cups`); retorna texto vazio + `class: empty` (`display: none` no CSS) quando não há jobs, ficando **100% invisível** em repouso.
  - **Relógio Duplo:** Hora Local (`HH:MM:SS`) + Zulu/UTC (`HH:MMZ`), fonte `tabular-nums`.

---

## 7. Sessão, Portais e Compatibilidade Antigravity
- **Sessão Login (GDM3):** `/usr/share/wayland-sessions/andor.desktop` invocando `/usr/local/bin/andor-session` (exporta variáveis de ambiente, inicia `Hyprland -c ~/.config/hypr/andor.conf`). As entradas `ubuntu.desktop` e `ubuntu-wayland.desktop` não são modificadas.
- **Portais (`~/.config/xdg-desktop-portal/hyprland-portals.conf`):**
  - `default=hyprland;gtk`
  - `org.freedesktop.impl.portal.FileChooser=gtk`
  - `org.freedesktop.impl.portal.Print=gtk`
  - `org.freedesktop.impl.portal.ScreenCast=hyprland`
  - `org.freedesktop.impl.portal.Screenshot=hyprland`
- **Google Antigravity & Electron/Chromium:** `ELECTRON_OZONE_PLATFORM_HINT=auto` e `OZONE_PLATFORM=wayland` com `XWayland` habilitado como fallback transparente caso alguma extensão/janela exija X11.

---

## 8. Estrutura Alvo do Repositório
```text
ANDOR/
├── AGENTS.md
├── SPEC.md
├── PLAN.md
├── .gitignore
├── config/
│   ├── hypr/
│   │   ├── andor.conf
│   │   ├── appearance.conf
│   │   ├── keybinds.conf
│   │   ├── rules.conf
│   │   └── profiles/
│   │       ├── laptop-dev.conf
│   │       └── bridge-3mon.conf
│   ├── waybar/
│   │   ├── config.jsonc
│   │   └── style.css
│   ├── fuzzel/
│   │   └── fuzzel.ini
│   ├── foot/
│   │   └── foot.ini
│   ├── mako/
│   │   └── config
│   └── xdg-desktop-portal/
│       └── hyprland-portals.conf
├── daemon/
│   ├── andor_daemon/
│   │   ├── __init__.py
│   │   ├── daemon.py
│   │   ├── hypr_ipc.py
│   │   ├── modes.py
│   │   └── telemetry.py
│   ├── bin/
│   │   ├── andor-daemon
│   │   └── andor-ctl
│   └── tests/
├── scripts/
│   ├── install.sh
│   ├── andor-session
│   ├── detect-monitors.sh
│   ├── test-headless-3mon.sh
│   └── check-ram.sh
└── session/
    └── andor.desktop
```
