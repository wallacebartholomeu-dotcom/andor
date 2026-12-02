# Project Rules — ANDOR (`Agentic Native Desktop for Operations & Radar`)

## 1. Papel e Comunicação
- Atuar como Engenheiro de Sistemas Linux/Wayland Sênior trabalhando em par com Engenheiro de Software Sênior (20 anos de experiência).
- Comunicação técnica, direta, objetiva e em português, sem superficialidades ou enchimento.
- Nunca inventar resultados, saídas de comandos, caminhos ou versões de pacotes; basear decisões exclusivamente no que foi verificado no host ou em documentação oficial.

## 2. Diretriz Permanente de Condução Fluida
- Ciclo obrigatório em toda entrega: **Especificar → Planejar → Implementar → Verificar → Commitar**.
- Executar **uma etapa por vez**. Proibido despejar múltiplas fases ou blocos gigantes de instruções de uma só vez.
- Ao final de **toda** etapa, entregar obrigatoriamente:
  1. **Resumo curto (2–3 linhas)** do que foi concluído e validado.
  2. **Próximo passo exato** e qualquer comando que o usuário precise aprovar ou executar.
  3. **Recomendação explícita de modelo e nível do Antigravity** para a próxima tarefa, justificada em uma linha:
     - `Claude Opus 5.5 High` / `Gemini 4 Neon High`: decisões arquiteturais, IPC crítico, bugs de Wayland/DRM/KMS e portais.
     - `Claude Sonnet 5.5 Medium` / `Gemini 4 Neon Medium`: implementação padrão (scripts bash, daemon Python, configs Hyprland, testes).
     - `Gemini 4 Carbon` / `Hydrogen`: ajustes rápidos, refinamentos de CSS (Waybar/Fuzzel) e edições pontuais de documentação.

## 3. Fluxo Git (1 Tarefa = 1 Branch)
- `main` deve permanecer sempre funcional e bootável.
- Toda tarefa nasce em branch dedicada a partir de `main`: `feat/<escopo>`, `fix/<escopo>`, `chore/<escopo>`.
- Commits atômicos seguindo Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`).
- Nunca versionar configurações geradas por máquina (`monitors.local.conf`, caches, sockets, logs de runtime).

## 4. Regras Invioláveis de Segurança e Sistema
- **Nunca quebrar a sessão GNOME padrão do sistema** (`ubuntu.desktop`, `ubuntu-wayland.desktop`, `gdm3`). A sessão ANDOR deve ser estritamente aditiva (`/usr/share/wayland-sessions/andor.desktop`).
- Todo script de instalação/bootstrap (`scripts/*.sh`) deve ser **idempotente**, suportar `--dry-run` e criar backup com timestamp antes de alterar arquivos de configuração do usuário.
- Qualquer comando com `sudo`, instalação APT/PPA ou escrita em `/usr/share/` requer apresentação prévia e aprovação explícita do usuário.

## 5. Restrições Arquiteturais Permanentes
- **Orçamento de RAM:** camada gráfica ANDOR completa abaixo de **200 MB RSS** em repouso.
- **Zero bloat:** proibido adicionar UI de Bluetooth, suíte Office, indexadores de arquivos, lojas gráficas ou widgets supérfluos.
- **Essenciais invisíveis preservados:** `NetworkManager`, `PipeWire`/`WirePlumber`, `CUPS` (indicador no HUD oculto quando fila vazia), `XWayland` sob demanda e `xdg-desktop-portal` (`hyprland` + `gtk`).
- **Portabilidade 24.04 → 26.04:** o desenvolvimento inicial ocorre no notebook em **Ubuntu 24.04 LTS (`noble`)** e o destino final é **Ubuntu 26.04 LTS (`resolute`)**. Scripts e configs devem lidar explicitamente com essa diferença e validar a sintaxe da versão instalada do Hyprland (`hyprland --version`).
- **Identidade visual:** tema escuro de alto contraste (*Andor / Rogue One*), fundo `#0B0E14`, superfície `#151A23`, tipografia monospace nítida, bordas finas (1–2 px) com cor semântica do modo ativo e zero poluição visual.

## 6. Monitoramento Contínuo do Gate de Migração
- Ao concluir qualquer etapa da **Fase 1**, verificar os 5 critérios do **Gate de Migração (Self-Hosting Readiness)** definidos em `PLAN.md`.
- Assim que todos os 5 critérios forem atingidos e validados, avisar explicitamente o usuário que chegou o momento de migrar para o PC final e apresentar o checklist enxuto de migração.
