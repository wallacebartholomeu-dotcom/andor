#!/usr/bin/env python3
"""Gera o manual de bolso mobile-friendly do ANDOR (ANDOR_ATALHOS_CELULAR.pdf) via Chromium headless."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ANDOR_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ANDOR_ROOT / "docs" / "ANDOR_ATALHOS_CELULAR.pdf"

HTML_DOC = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>ANDOR // Manual de Bolso</title>
<style>
  @page {
    size: 112mm 310mm;
    margin: 0;
  }
  * {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }
  html, body {
    background: #0B0E14;
    color: #E6EDF3;
    font-family: 'IBM Plex Sans', 'DejaVu Sans', Arial, sans-serif;
    font-size: 9.2px;
    line-height: 1.34;
  }
  .page {
    width: 112mm;
    height: 310mm;
    padding: 4.5mm 4.8mm;
    background: #0B0E14;
    page-break-after: always;
    display: flex;
    flex-direction: column;
    gap: 2.5mm;
    overflow: hidden;
  }
  .page:last-child {
    page-break-after: auto;
  }
  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #151A23;
    border: 1px solid #263042;
    border-radius: 4px;
    padding: 3.2mm 3.6mm;
  }
  .header-title {
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.6px;
    color: #E6EDF3;
  }
  .header-sub {
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 7.4px;
    color: #8B949E;
    letter-spacing: 0.8px;
    margin-top: 1px;
  }
  .page-badge {
    background: #06B6D4;
    color: #06131A;
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 8.5px;
    font-weight: 800;
    padding: 2.2mm 3.2mm;
    border-radius: 3px;
    white-space: nowrap;
  }
  .card {
    background: #151A23;
    border: 1px solid #263042;
    border-radius: 4px;
    padding: 2.2mm 3mm;
  }
  .card-title {
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 8.2px;
    font-weight: 700;
    color: #06B6D4;
    letter-spacing: 0.8px;
    border-bottom: 1px solid #263042;
    padding-bottom: 1.2mm;
    margin-bottom: 1.5mm;
  }
  .row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 0.6mm 0;
  }
  .kbd {
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 8px;
    font-weight: 700;
    color: #E6EDF3;
    background: #0B0E14;
    border: 1px solid #303D54;
    border-radius: 3px;
    padding: 0.65mm 2mm;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .kbd.amber { border-color: #F59E0B; color: #FDE68A; }
  .kbd.red   { border-color: #D9383A; color: #FCA5A5; }
  .kbd.cyan  { border-color: #06B6D4; color: #A5F3FC; }
  .kbd.orange{ border-color: #F97316; color: #FDBA74; }
  .desc {
    text-align: right;
    color: #C9D1D9;
    font-size: 8.6px;
  }
  .desc b { color: #E6EDF3; }
  .modes-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 2.2mm;
  }
  .mode-box {
    background: #0B0E14;
    border: 1px solid #263042;
    border-top-width: 2.5px;
    border-radius: 3px;
    padding: 2.2mm 1.5mm;
    text-align: center;
  }
  .mode-box.red   { border-top-color: #D9383A; }
  .mode-box.amber { border-top-color: #F59E0B; }
  .mode-box.cyan  { border-top-color: #06B6D4; }
  .mode-key {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.6px;
    font-weight: 800;
    color: #E6EDF3;
  }
  .mode-name {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.2px;
    font-weight: 800;
    margin-top: 1px;
  }
  .mode-box.red .mode-name   { color: #F87171; }
  .mode-box.amber .mode-name { color: #FBBF24; }
  .mode-box.cyan .mode-name  { color: #22D3EE; }
  .mode-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.2px;
    color: #8B949E;
    margin-top: 1px;
  }
  .footer-bar {
    margin-top: auto;
    background: #101620;
    border: 1px solid #263042;
    border-radius: 4px;
    padding: 2.4mm 3mm;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.6px;
    color: #9FB0C3;
    line-height: 1.4;
  }
  .footer-bar b { color: #E6EDF3; }
  .diagram {
    display: grid;
    grid-template-columns: 34% 66%;
    grid-template-rows: 1fr 1fr;
    gap: 2mm;
    margin: 1.5mm 0 2.5mm 0;
  }
  .mon {
    background: #0B0E14;
    border: 1.2px solid #303D54;
    border-radius: 3px;
    padding: 2.2mm 2mm;
    display: flex;
    flex-direction: column;
    justify-content: center;
    text-align: center;
  }
  .mon.datapad {
    grid-row: 1 / span 2;
    border-color: #06B6D4;
  }
  .mon.holo { border-color: #D9383A; }
  .mon.bridge { border-color: #F59E0B; }
  .mon-title {
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.3px;
    font-weight: 800;
    color: #E6EDF3;
  }
  .mon.datapad .mon-title { color: #22D3EE; }
  .mon.holo .mon-title    { color: #F87171; }
  .mon.bridge .mon-title  { color: #FBBF24; }
  .mon-ws {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.4px;
    color: #E6EDF3;
    margin-top: 1mm;
  }
  .mon-note {
    font-size: 7.5px;
    color: #8B949E;
    margin-top: 0.8mm;
  }
  p.txt {
    color: #C9D1D9;
    font-size: 8.6px;
    margin-bottom: 1.8mm;
  }
  p.txt:last-child { margin-bottom: 0; }
  p.txt b { color: #E6EDF3; }
  .tag-red   { color: #F87171; font-weight: 700; }
  .tag-amber { color: #FBBF24; font-weight: 700; }
  .tag-cyan  { color: #22D3EE; font-weight: 700; }
  .tag-org   { color: #FB923C; font-weight: 700; }
  table.tbl {
    width: 100%;
    border-collapse: collapse;
    font-size: 8px;
    margin-top: 1mm;
  }
  table.tbl th, table.tbl td {
    border-bottom: 1px solid #263042;
    padding: 1.4mm 1.2mm;
    text-align: left;
    vertical-align: top;
  }
  table.tbl th {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    color: #06B6D4;
    background: #0F141D;
  }
  table.tbl tr:last-child td { border-bottom: none; }
  .code-line {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.7px;
    background: #0B0E14;
    border: 1px solid #263042;
    border-radius: 3px;
    padding: 1.8mm 2.2mm;
    color: #A5F3FC;
    margin-top: 1.5mm;
    line-height: 1.45;
  }
</style>
</head>
<body>

<!-- ===================== PÁGINA 1 ===================== -->
<div class="page">
  <div class="header">
    <div>
      <div class="header-title">ANDOR // ATALHOS</div>
      <div class="header-sub">MANUAL DE BOLSO • HYPRLAND 0.57</div>
    </div>
    <div class="page-badge">PÁG 1 / 3</div>
  </div>

  <div class="card">
    <div class="card-title">APPS DIRETOS, LAUNCHER &amp; REDE</div>
    <div class="row"><span class="kbd">Super + Space</span><span class="desc"><b>Command Deck</b> (Fuzzel — qualquer app)</span></div>
    <div class="row"><span class="kbd amber">Super + A</span><span class="desc">Abrir <b>Antigravity</b> (→ DEV FORGE)</span></div>
    <div class="row"><span class="kbd amber">Super + P</span><span class="desc">Abrir <b>PyCharm</b> (→ DEV FORGE)</span></div>
    <div class="row"><span class="kbd red">Super + T</span><span class="desc">Abrir <b>TARIS SDDS</b> (→ RADAR OPS)</span></div>
    <div class="row"><span class="kbd red">Super + R</span><span class="desc">Abrir <b>BOBAFETT</b> (→ RADAR OPS)</span></div>
    <div class="row"><span class="kbd cyan">Super + C</span><span class="desc">Abrir <b>Google Chrome</b> (→ INTEL)</span></div>
    <div class="row"><span class="kbd cyan">Super + F</span><span class="desc">Abrir <b>Firefox</b> (→ INTEL)</span></div>
    <div class="row"><span class="kbd">Super + E</span><span class="desc">Abrir <b>Text Editor</b></span></div>
    <div class="row"><span class="kbd">Super + Enter</span><span class="desc">Abrir terminal <b>foot</b></span></div>
    <div class="row"><span class="kbd">Super + ' (abaixo Esc)</span><span class="desc"><b>Scratchpad</b> rápido (terminal foot)</span></div>
    <div class="row"><span class="kbd cyan">Super + N</span><span class="desc"><b>Wi-Fi / Rede</b> (nmtui flutuante)</span></div>
    <div class="row"><span class="kbd cyan">Super + Shift + N</span><span class="desc"><b>VPN OpenVPN</b> (ligar/desligar)</span></div>
    <div class="row"><span class="kbd orange">Super + Shift + S</span><span class="desc"><b>Acesso SSH</b> (ativar / desativar)</span></div>
    <div class="row"><span class="kbd orange">Super + Shift + H</span><span class="desc"><b>Teste HTTP</b> (portas 80 e 8080)</span></div>
    <div class="row"><span class="kbd">Super + Shift + V</span><span class="desc">Histórico do Clipboard (cliphist)</span></div>
  </div>

  <div class="card">
    <div class="card-title">MODOS DE PONTE (COR DA BORDA + WS)</div>
    <div class="modes-grid">
      <div class="mode-box red">
        <div class="mode-key">Super + F1</div>
        <div class="mode-name">RADAR OPS</div>
        <div class="mode-sub">WS 1 • #D9383A</div>
      </div>
      <div class="mode-box amber">
        <div class="mode-key">Super + F2</div>
        <div class="mode-name">DEV FORGE</div>
        <div class="mode-sub">WS 2 • #F59E0B</div>
      </div>
      <div class="mode-box cyan">
        <div class="mode-key">Super + F3</div>
        <div class="mode-name">INTEL</div>
        <div class="mode-sub">WS 3 • #06B6D4</div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="card-title">JANELAS &amp; LAYOUT</div>
    <div class="row"><span class="kbd">Super + Q</span><span class="desc">Fechar janela ativa</span></div>
    <div class="row"><span class="kbd">Super + M</span><span class="desc"><b>Monocle / Maximizar</b> (mantém HUD)</span></div>
    <div class="row"><span class="kbd">Super + Shift + F</span><span class="desc">Tela cheia real (oculta HUD)</span></div>
    <div class="row"><span class="kbd">Super + V</span><span class="desc">Alternar janela flutuante (float)</span></div>
    <div class="row"><span class="kbd">Super + S</span><span class="desc">Inverter split (horizontal / vertical)</span></div>
    <div class="row"><span class="kbd">Super + Shift + '</span><span class="desc">Enviar janela para o Scratchpad</span></div>
    <div class="row"><span class="kbd">Super + ← → ↑ ↓</span><span class="desc">Mover foco entre janelas</span></div>
    <div class="row"><span class="kbd">Super + Shift + Setas</span><span class="desc">Trocar posição da janela</span></div>
    <div class="row"><span class="kbd">Super + Mouse Esq/Dir</span><span class="desc">Arrastar / Redimensionar janela</span></div>
  </div>

  <div class="card">
    <div class="card-title">WORKSPACES (1 A 9) &amp; SESSÃO</div>
    <div class="row"><span class="kbd">Super + 1..9</span><span class="desc">Ir p/ WS 1–9 (1/2/3 sincronizam modo)</span></div>
    <div class="row"><span class="kbd">Super + Shift + 1..9</span><span class="desc">Mover janela ativa para WS 1–9</span></div>
    <div class="row"><span class="kbd orange">Super + L</span><span class="desc"><b>Holotable Lock</b> (só 3 monitores)</span></div>
    <div class="row"><span class="kbd">Fn + Brilho / Volume</span><span class="desc">Brilho ±5% / Áudio + popup OSD</span></div>
    <div class="row"><span class="kbd">Print / Shift+Print</span><span class="desc">Screenshot área / tela → Clipboard</span></div>
    <div class="row"><span class="kbd">Super + Shift + R</span><span class="desc">Recarregar ANDOR (Hyprland + HUD)</span></div>
    <div class="row"><span class="kbd cyan">Ctrl + Alt + L</span><span class="desc"><b>Travar tela</b> (hyprlock / senha)</span></div>
    <div class="row"><span class="kbd red">Super + Esc</span><span class="desc"><b>Desligar / Reiniciar</b> (menu energia)</span></div>
    <div class="row"><span class="kbd red">Super + Shift + E</span><span class="desc"><b>Sair do ANDOR</b> (volta ao GDM3)</span></div>
  </div>

  <div class="footer-bar">
    <b>HUD Superior:</b> Modo • Workspaces • VPN • RX/TX (clique p/ Wi-Fi) • CPU% / RAM (GB + %) • DSK (GB + % I/O) • BAT • Relógio Local + Zulu.
  </div>
</div>

<!-- ===================== PÁGINA 2 ===================== -->
<div class="page">
  <div class="header">
    <div>
      <div class="header-title">ANDOR // 1 vs 3 TELAS</div>
      <div class="header-sub">NOTEBOOK • ESTAÇÃO DE COMANDO 3 MONITORES</div>
    </div>
    <div class="page-badge">PÁG 2 / 3</div>
  </div>

  <div class="card">
    <div class="card-title">ARQUITETURA DOS 3 MONITORES (PAPÉIS FIXOS)</div>
    <p class="txt">No PC com 3 telas, cada monitor tem <b>sua própria faixa de 3 workspaces</b> (9 no total) e um papel operacional fixo, independente da porta HDMI/DP:</p>
    <div class="diagram">
      <div class="mon datapad">
        <div class="mon-title">DATAPAD</div>
        <div class="mon-ws">WS 7 • 8 • 9</div>
        <div class="mon-note">Monitor Esquerdo<br>Vertical (Retrato)<br>Logs, docs, planilhas</div>
      </div>
      <div class="mon holo">
        <div class="mon-title">HOLOTABLE</div>
        <div class="mon-ws">WS 4 • 5 • 6</div>
        <div class="mon-note">Monitor Superior (Paisagem)<br>Quadro situacional: BOBAFETT / TARIS</div>
      </div>
      <div class="mon bridge">
        <div class="mon-title">BRIDGE CONSOLE</div>
        <div class="mon-ws">WS 1 • 2 • 3</div>
        <div class="mon-note">Monitor Inferior + Waybar (Principal)<br>Interação ativa: IDE, terminal, browser</div>
      </div>
    </div>
    <p class="txt"><span class="tag-red">HOLOTABLE</span> = "mesa tática" na linha de visão alta, para <b>monitoramento contínuo</b> (radar em tela cheia). <span class="tag-amber">BRIDGE CONSOLE</span> = "console de comando" à frente do teclado, onde você <b>digita e opera</b>. <span class="tag-cyan">DATAPAD</span> = "prancheta vertical" para <b>leitura e logs</b>.</p>
  </div>

  <div class="card">
    <div class="card-title">SUPER + F1/F2/F3 vs. SUPER + 1/2/3</div>
    <table class="tbl">
      <thead>
        <tr>
          <th style="width:28%;">ATALHO</th>
          <th style="width:34%;">1 MONITOR (NOTEBOOK)</th>
          <th style="width:38%;">3 MONITORES (PC FINAL)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><b>Super + F1 / F2 / F3</b></td>
          <td>Troca para WS <b>1 / 2 / 3</b>, muda cor da borda, título no HUD e notifica.</td>
          <td><b>Troca os 3 monitores juntos</b>:<br>• <span class="tag-red">F1</span>: WS 1 + 4 + 7<br>• <span class="tag-amber">F2</span>: WS 2 + 5 + 8<br>• <span class="tag-cyan">F3</span>: WS 3 + 6 + 9</td>
        </tr>
        <tr>
          <td><b>Super + 1 / 2 / 3</b><br>(ou clique no HUD)</td>
          <td>Comportamento <b>idêntico</b> ao F1/F2/F3 (sincroniza cor, HUD e toast).</td>
          <td>Troca <b>apenas o monitor inferior (Bridge)</b> para WS 1/2/3, <b>sem mexer</b> no Holotable nem no Datapad.</td>
        </tr>
        <tr>
          <td><b>Super + 4..6</b><br><b>Super + 7..9</b></td>
          <td>Workspaces extras livres na única tela.</td>
          <td>Trocam isoladamente o <b>Holotable</b> (4–6) ou o <b>Datapad</b> (7–9).</td>
        </tr>
        <tr>
          <td><span class="tag-org">Super + L</span><br>(Holotable Lock)</td>
          <td>Desativado automaticamente (não necessário em 1 tela).</td>
          <td><b>Trava o monitor superior</b> (ex.: BOBAFETT no WS 4). Mesmo ao usar F2/F3, o radar não sai da tela de cima.</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="card">
    <div class="card-title">ONDE CADA APP ABRE AUTOMATICAMENTE</div>
    <p class="txt">As regras se adaptam automaticamente ao perfil ativo (<code>laptop-single.lua</code> no notebook vs. <code>bridge-3mon.lua</code> no PC de 3 telas):</p>
    <table class="tbl">
      <thead>
        <tr>
          <th style="width:36%;">APLICATIVO</th>
          <th style="width:26%;">1 MONITOR</th>
          <th style="width:38%;">3 MONITORES</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><b>BOBAFETT</b> (Super+R)<br><b>TARIS</b> (Super+T)</td>
          <td><span class="tag-red">WS 1</span><br>(RADAR OPS)</td>
          <td><span class="tag-red">WS 4 — HOLOTABLE</span><br>(Monitor superior; WS 1 fica livre)</td>
        </tr>
        <tr>
          <td><b>Antigravity</b> (Super+A)<br><b>PyCharm</b> (Super+P)</td>
          <td><span class="tag-amber">WS 2</span><br>(DEV FORGE)</td>
          <td><span class="tag-amber">WS 2 — BRIDGE</span><br>(Monitor inferior principal)</td>
        </tr>
        <tr>
          <td><b>Chrome</b> (Super+C)<br><b>Firefox</b> (Super+F)</td>
          <td><span class="tag-cyan">WS 3</span><br>(INTEL)</td>
          <td><span class="tag-cyan">WS 3 — BRIDGE</span><br>(Monitor inferior principal)</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="footer-bar">
    <b>Exemplo prático (3 telas):</b> deixe o <b>BOBAFETT</b> no monitor superior (<b>WS 4</b>), ative <b>Super + L</b> e aperte <b>Super + F2</b> para programar no Antigravity (<b>WS 2</b>) sem tirar o radar de vista.
  </div>
</div>

<!-- ===================== PÁGINA 3 ===================== -->
<div class="page">
  <div class="header">
    <div>
      <div class="header-title">ANDOR // GUIA PRÁTICO</div>
      <div class="header-sub">MODOS • COPIAR/COLAR • WI-FI • HUD</div>
    </div>
    <div class="page-badge">PÁG 3 / 3</div>
  </div>

  <div class="card">
    <div class="card-title">1. COMO FUNCIONAM OS 3 MODOS DE PONTE</div>
    <p class="txt">Cada modo é uma mesa de trabalho com cor própria na borda e no HUD. Trocar de modo <b>não fecha nada</b> — apenas alterna o contexto instantaneamente:</p>
    <p class="txt"><span class="tag-red">RADAR OPS (Super+F1 / Super+1, Vermelho):</span> <b>BOBAFETT</b> (Super+R) e <b>TARIS</b> (Super+T) abrem aqui silenciosamente com notificação, junto de scripts ASTERIX e <code>tcpdump</code> UDP.</p>
    <p class="txt"><span class="tag-amber">DEV FORGE (Super+F2 / Super+2, Âmbar):</span> <b>Antigravity</b> (Super+A) e <b>PyCharm</b> (Super+P) abrem aqui para desenvolvimento e testes.</p>
    <p class="txt"><span class="tag-cyan">INTEL (Super+F3 / Super+3, Ciano):</span> <b>Chrome</b> (Super+C) e <b>Firefox</b> (Super+F) abrem aqui para intranet, docs e pesquisas.</p>
    <p class="txt"><b>Dica:</b> abriu uma janela no workspace errado? Aperte <b>Super + Shift + 1..9</b> para enviá-la à mesa certa sem trocar seu modo atual.</p>
  </div>

  <div class="card">
    <div class="card-title">2. COPIAR, COLAR &amp; HISTÓRICO</div>
    <div class="row"><span class="kbd">Ctrl + C / Ctrl + V</span><span class="desc">Apps normais (Antigravity, PyCharm, Chrome)</span></div>
    <div class="row"><span class="kbd">Ctrl + Shift + C</span><span class="desc">Copiar no terminal <b>foot</b></span></div>
    <div class="row"><span class="kbd">Ctrl + Shift + V</span><span class="desc">Colar no terminal <b>foot</b></span></div>
    <div class="row"><span class="kbd">Selecionar + Botão Meio</span><span class="desc">Seleção rápida (cola com scroll click)</span></div>
    <div class="row"><span class="kbd">Super + Shift + V</span><span class="desc">Histórico de textos e prints copiados</span></div>
    <p class="txt" style="margin-top:1.5mm;"><b>Screenshots:</b> <code>Print</code> (região) e <code>Shift+Print</code> (tela cheia) copiam direto para o clipboard — basta dar <code>Ctrl+V</code>.</p>
  </div>

  <div class="card">
    <div class="card-title">3. CONECTAR E GERENCIAR WI-FI / VPN</div>
    <div class="row"><span class="kbd cyan">Super + N</span><span class="desc">Abre menu Wi-Fi flutuante (<b>nmtui</b>)</span></div>
    <div class="row"><span class="kbd cyan">Super + Shift + N</span><span class="desc">Liga/desliga <b>VPN</b> (OpenVPN/WG)</span></div>
    <div class="row"><span class="kbd orange">Super + Shift + S</span><span class="desc">Ativa/desativa <b>SSH</b> (todas as redes)</span></div>
    <div class="row"><span class="kbd orange">Super + Shift + H</span><span class="desc">Página teste <b>HTTP</b> (portas 80/8080)</span></div>
    <div class="row"><span class="kbd">Clique Esq. em RX/TX</span><span class="desc">Abre nmtui direto pelo HUD</span></div>
    <div class="row"><span class="kbd">Clique Dir. em RX/TX</span><span class="desc">Editor gráfico (IP fixo, DNS, VPN)</span></div>
    <p class="txt" style="margin-top:1.5mm;">No <b>nmtui</b>: escolha <i>Activate a connection</i> → selecione a rede → Enter → senha. Ou via terminal:</p>
    <div class="code-line">nmcli dev wifi rescan &amp;&amp; nmcli dev wifi list<br>nmcli dev wifi connect "NOME_DO_WIFI" --ask</div>
  </div>

  <div class="card">
    <div class="card-title">4. TELEMETRIA DO HUD SUPERIOR</div>
    <p class="txt"><b>SSH:</b> laranja quando porta 22 está ativa • <b>VPN:</b> verde quando ativa (ambos invisíveis se desligados) • <b>RX/TX:</b> rede em tempo real • <b>CPU/RAM:</b> carga %, GiB e % de RAM • <b>DSK:</b> consumo GB + % de atividade I/O (alerta &gt;85%) • <b>BAT:</b> bateria/AC • <b>CUPS:</b> só aparece com fila de impressão ativa.</p>
    <div class="code-line">andor-ctl status • andor-ctl telemetry<br>andor-check-ram • andor-reload</div>
  </div>

  <div class="card">
    <div class="card-title">5. TERMINAL NORMAL vs. SCRATCHPAD</div>
    <p class="txt"><b>Super + Enter:</b> abre um <b>foot</b> novo, preso ao workspace atual (tiling).</p>
    <p class="txt"><b>Super + ':</b> mostra/esconde o <b>Scratchpad</b> global (camada flutuante persistente acessível de qualquer workspace).</p>
    <p class="txt"><b>Mover p/ lá:</b> <b>Super + Shift + '</b> • <b>Tirar de lá:</b> abra com <b>Super + '</b>, foque a janela e aperte <b>Super + Shift + 1..9</b>.</p>
  </div>

  <div class="footer-bar">
    <b>ANDOR</b> — Agentic Native Desktop for Operations &amp; Radar • Atualizado para <b>BOBAFETT</b> e operação em <b>1 ou 3 monitores</b>.
  </div>
</div>

</body>
</html>
"""


def main() -> int:
    chrome = shutil.which("google-chrome-stable") or shutil.which("chromium") or shutil.which("google-chrome")
    if not chrome:
        raise RuntimeError("google-chrome-stable ou chromium não encontrado no PATH.")

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="andor_pdf_") as tmp:
        html_path = Path(tmp) / "manual.html"
        html_path.write_text(HTML_DOC, encoding="utf-8")
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={OUT_PDF}",
            f"file://{html_path}",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not OUT_PDF.is_file():
            raise RuntimeError(f"Falha ao gerar PDF ({res.returncode}): {res.stderr}")
    print(f"PDF gerado com sucesso: {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
