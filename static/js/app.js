(() => {
  const views = {
    home: document.getElementById("view-home"),
    lobby: document.getElementById("view-lobby"),
    game: document.getElementById("view-game"),
  };

  const els = {
    apelido: document.getElementById("input-apelido"),
    codigo: document.getElementById("input-codigo"),
    chkPublica: document.getElementById("chk-criar-publica"),
    btnCriar: document.getElementById("btn-criar-sala"),
    btnEntrar: document.getElementById("btn-entrar-codigo"),
    btnAtualizarSalas: document.getElementById("btn-atualizar-salas"),
    listaSalas: document.getElementById("lista-salas"),

    lobbyCodigo: document.getElementById("lobby-codigo"),
    lobbyCards: document.getElementById("lobby-cards"),
    btnCopiarCodigo: document.getElementById("btn-copiar-codigo"),
    btnCopiarLink: document.getElementById("btn-copiar-link"),
    btnSairLobby: document.getElementById("btn-sair-lobby"),
    btnToggleBots: document.getElementById("btn-toggle-bots"),
    btnTogglePublica: document.getElementById("btn-toggle-publica"),
    mapaButtons: document.getElementById("mapa-buttons"),
    btnIniciar: document.getElementById("btn-iniciar-partida"),
    lobbyStatusMsg: document.getElementById("lobby-status-msg"),
    chatMessages: document.getElementById("chat-messages"),
    chatForm: document.getElementById("chat-form"),
    chatInput: document.getElementById("chat-input"),

    canvas: document.getElementById("game-canvas"),
    hudLives: document.getElementById("hud-lives"),
    hudScore: document.getElementById("hud-score"),
    hudWeapon: document.getElementById("hud-weapon"),
    hudPower: document.getElementById("hud-power"),
    hudAlive: document.getElementById("hud-alive"),
    hudPing: document.getElementById("hud-ping"),
    btnSairGame: document.getElementById("btn-sair-game"),
    spectatorBanner: document.getElementById("spectator-banner"),
    gameRoomBadge: document.getElementById("game-room-badge"),

    gameoverOverlay: document.getElementById("gameover-overlay"),
    gameoverTitle: document.getElementById("gameover-title"),
    gameoverRanking: document.getElementById("gameover-ranking"),
    btnRevanche: document.getElementById("btn-revanche"),
    btnVoltarLobby: document.getElementById("btn-voltar-lobby"),
    gameoverWaitMsg: document.getElementById("gameover-wait-msg"),

    toastContainer: document.getElementById("toast-container"),
  };

  const state = {
    view: "home",
    ws: null,
    myId: null,
    codigo: null,
    presidentes: {},
    ordemPresidentes: ["trump", "putin", "lula", "bolsonaro"],
    mapas: [],
    lobby: null,
    emPartida: false,
    pingTimer: null,
    salasTimer: null,
    chibiAnimFrame: 0,
  };

  const renderer = new window.ArenaRenderer(els.canvas);

  // ================= UTILITÁRIOS =================
  function toast(msg, erro = false) {
    const div = document.createElement("div");
    div.className = "toast" + (erro ? " erro" : "");
    div.textContent = msg;
    els.toastContainer.appendChild(div);
    setTimeout(() => div.remove(), 3200);
  }

  function showView(nome) {
    state.view = nome;
    for (const [k, el] of Object.entries(views)) {
      el.classList.toggle("active", k === nome);
    }
    if (nome === "home") {
      atualizarSalasPublicas();
    }
  }

  function atualizarBotoesSom() {
    const mutado = window.retroSound.mutado;
    document.querySelectorAll(".btn-som").forEach((btn) => {
      btn.textContent = mutado ? "SOM: OFF" : "SOM: ON";
      btn.classList.toggle("mutado", mutado);
    });
  }

  document.querySelectorAll(".btn-som").forEach((btn) => {
    btn.addEventListener("click", () => {
      window.retroSound.alternarMudo();
      atualizarBotoesSom();
    });
  });

  function obterApelido() {
    const val = els.apelido.value.trim();
    if (val) {
      localStorage.setItem("bomb_royale_apelido", val);
      return val;
    }
    return "Jogador";
  }

  // Restaurar apelido salvo e ler ?sala=XXXX da URL
  const salvo = localStorage.getItem("bomb_royale_apelido");
  if (salvo) els.apelido.value = salvo;

  const urlParams = new URLSearchParams(window.location.search);
  const salaUrl = urlParams.get("sala");
  if (salaUrl) {
    els.codigo.value = salaUrl.trim().toUpperCase().slice(0, 6);
    toast(`Convite detectado para a sala ${els.codigo.value}! Digite seu apelido e clique em ENTRAR.`);
  }

  // ================= SALAS PÚBLICAS =================
  async function atualizarSalasPublicas() {
    try {
      const resp = await fetch("/api/salas");
      const data = await resp.json();
      const salas = data.salas || [];
      if (salas.length === 0) {
        els.listaSalas.innerHTML =
          '<p class="empty-msg">Nenhuma sala pública aberta no momento. Crie uma acima!</p>';
        return;
      }
      els.listaSalas.innerHTML = "";
      for (const s of salas) {
        const row = document.createElement("div");
        row.className = "room-item";
        row.innerHTML = `
          <div class="room-item-info">
            <span class="room-code-tag">${s.codigo}</span>
            <span>Dono: <strong>${escapeHtml(s.host)}</strong></span>
            <span>Jogadores: <strong>${s.jogadores}/${s.max_jogadores}</strong></span>
            <span>Mapa: <strong>${escapeHtml(s.mapa)}</strong></span>
            <span>Bots: <strong>${s.bots ? "ON" : "OFF"}</strong></span>
          </div>
          <button class="btn-pill btn-cyan">ENTRAR</button>
        `;
        row.querySelector("button").addEventListener("click", () => {
          conectarSala(s.codigo);
        });
        els.listaSalas.appendChild(row);
      }
    } catch {
      // Silencioso se servidor estiver reiniciando
    }
  }

  function escapeHtml(txt) {
    const d = document.createElement("div");
    d.textContent = txt;
    return d.innerHTML;
  }

  els.btnAtualizarSalas.addEventListener("click", () => {
    window.retroSound.tocar("menu");
    atualizarSalasPublicas();
  });

  // ================= CRIAR / ENTRAR NA SALA =================
  els.btnCriar.addEventListener("click", async () => {
    window.retroSound.tocar("menu");
    els.btnCriar.disabled = true;
    const textoOriginal = els.btnCriar.textContent;
    els.btnCriar.textContent = "CRIANDO...";
    try {
      const resp = await fetch("/api/salas", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ publica: els.chkPublica.checked }),
      });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const data = await resp.json();
      if (data.codigo) {
        conectarSala(data.codigo);
      }
    } catch {
      toast("Servidor acordando ou indisponível — tente novamente em alguns segundos.", true);
    } finally {
      els.btnCriar.disabled = false;
      els.btnCriar.textContent = textoOriginal;
    }
  });

  els.btnEntrar.addEventListener("click", () => {
    window.retroSound.tocar("menu");
    const cod = els.codigo.value.trim().toUpperCase();
    if (!cod) {
      toast("Digite o código da sala primeiro!", true);
      els.codigo.focus();
      return;
    }
    conectarSala(cod);
  });

  els.codigo.addEventListener("keydown", (e) => {
    if (e.key === "Enter") els.btnEntrar.click();
  });

  function limparTeclasLocais() {
    teclasAtivas.clear();
    ultimoDx = 0;
    ultimoDy = 0;
    renderer.setLocalInput(0, 0);
  }

  function desconectarSala(silencioso = false) {
    if (state.pingTimer) {
      clearInterval(state.pingTimer);
      state.pingTimer = null;
    }
    if (state.ws) {
      const ws = state.ws;
      state.ws = null;
      ws.onclose = null;
      ws.close();
    }
    state.myId = null;
    state.codigo = null;
    state.lobby = null;
    state.emPartida = false;
    limparTeclasLocais();
    renderer.resetar();
    els.gameoverOverlay.classList.add("hidden");
    els.spectatorBanner.classList.add("hidden");
    showView("home");
    if (!silencioso) toast("Você saiu da sala.");
  }

  function conectarSala(codigo) {
    desconectarSala(true);
    const apelido = obterApelido();
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${window.location.host}/ws/${encodeURIComponent(codigo)}?apelido=${encodeURIComponent(apelido)}`;
    const ws = new WebSocket(url);
    state.ws = ws;

    ws.onopen = () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ tipo: "ping", t: performance.now() }));
      }
      state.pingTimer = setInterval(() => {
        if (state.ws && state.ws.readyState === WebSocket.OPEN) {
          state.ws.send(JSON.stringify({ tipo: "ping", t: performance.now() }));
        }
      }, 2500);
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      tratarMensagem(msg);
    };

    ws.onclose = () => {
      if (state.ws === ws) {
        desconectarSala(true);
        toast("Conexão com a sala encerrada.", true);
      }
    };
  }

  function enviar(obj) {
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify(obj));
    }
  }

  // ================= MENSAGENS DO SERVIDOR =================
  function tratarMensagem(msg) {
    if (msg.tipo === "erro") {
      toast(msg.mensagem, true);
      desconectarSala(true);
      return;
    }
    if (msg.tipo === "aviso") {
      toast(msg.mensagem, true);
      return;
    }
    if (msg.tipo === "pong") {
      const rtt = Math.max(1, Math.round(performance.now() - (msg.t || 0)));
      els.hudPing.textContent = `${rtt} ms`;
      renderer.setRttMs(rtt);
      return;
    }
    if (msg.tipo === "boas_vindas") {
      state.myId = msg.player_id;
      state.codigo = msg.codigo;
      state.presidentes = msg.presidentes;
      state.ordemPresidentes = msg.ordem_presidentes;
      state.mapas = msg.mapas;
      els.lobbyCodigo.textContent = msg.codigo;
      els.gameRoomBadge.textContent = `SALA: ${msg.codigo}`;
      window.history.replaceState({}, "", `/?sala=${msg.codigo}`);
      showView("lobby");
      return;
    }
    if (msg.tipo === "estado_lobby") {
      state.lobby = msg;
      state.emPartida = false;
      limparTeclasLocais();
      els.gameoverOverlay.classList.add("hidden");
      els.spectatorBanner.classList.add("hidden");
      showView("lobby");
      renderLobby();
      return;
    }
    if (msg.tipo === "partida_iniciada") {
      state.emPartida = true;
      limparTeclasLocais();
      renderer.resetar();
      els.gameoverOverlay.classList.add("hidden");
      els.spectatorBanner.classList.add("hidden");
      showView("game");
      if (msg.estado) {
        renderer.aplicarEstado(msg.estado, state.myId);
        atualizarHudJogo(msg.estado);
      }
      return;
    }
    if (msg.tipo === "estado_jogo") {
      renderer.aplicarEstado(msg, state.myId);
      atualizarHudJogo(msg);
    }
  }

  // ================= RENDER DO LOBBY =================
  function renderLobby() {
    const lb = state.lobby;
    if (!lb) return;
    const souHost = lb.host_id === state.myId;

    // Cards dos 4 presidentes
    els.lobbyCards.innerHTML = "";
    for (const slot of lb.slots) {
      const pres = state.presidentes[slot.presidente];
      const ehMeu = slot.player_id === state.myId;
      const ehOutroHumano = slot.tipo === "humano" && !ehMeu;
      const disponivel = slot.tipo !== "humano";

      const card = document.createElement("div");
      card.className = "pres-card";
      if (ehMeu) card.classList.add("meu-slot");
      else if (ehOutroHumano) card.classList.add("outro-humano");
      else if (disponivel) card.classList.add("disponivel");

      let badgeClass = "empty";
      let badgeTxt = "VAGA ABERTA";
      if (ehMeu) {
        badgeClass = "me";
        badgeTxt = (slot.eh_host ? "★ " : "") + `VOCÊ (${slot.apelido})`;
      } else if (ehOutroHumano) {
        badgeClass = "human";
        badgeTxt = (slot.eh_host ? "★ " : "") + slot.apelido;
      } else if (slot.tipo === "bot") {
        badgeClass = "bot";
        badgeTxt = "BOT (CLIQUE P/ PEGAR)";
      }

      card.innerHTML = `
        <div class="pres-portrait-wrap">
          <img class="portrait-img" src="/static/assets/portrait_${slot.presidente}.jpg" alt="${pres.nome}" />
          <div class="slot-badge ${badgeClass}">${escapeHtml(badgeTxt)}</div>
          <div class="chibi-preview">
            <div class="chibi-sprite" data-pres="${slot.presidente}" data-anim="${ehMeu || ehOutroHumano ? 1 : 0}"
                 style="background-image: url('/static/assets/player_${slot.presidente}.png');"></div>
          </div>
        </div>
        <div class="pres-name">${pres.nome.toUpperCase()}</div>
        <div class="pres-country">[${pres.pais}]</div>
        <div class="pres-power-pill" style="color: ${pres.cor}">
          ${pres.poder} • ${pres.cooldown}s
        </div>
        <div class="pres-desc">${pres.descricao.split(" • CD")[0]}</div>
      `;

      if (disponivel) {
        card.addEventListener("click", () => {
          window.retroSound.tocar("menu");
          enviar({ tipo: "escolher_presidente", presidente: slot.presidente });
        });
      }
      els.lobbyCards.appendChild(card);
    }

    // Configurações do Host
    els.btnToggleBots.textContent = lb.preencher_bots ? "ATIVADO" : "DESATIVADO";
    els.btnToggleBots.className = `btn-pill btn-toggle ${lb.preencher_bots ? "on" : "off"}`;
    els.btnToggleBots.disabled = !souHost;

    els.btnTogglePublica.textContent = lb.publica ? "PÚBLICA" : "PRIVADA";
    els.btnTogglePublica.className = `btn-pill btn-toggle ${lb.publica ? "on" : "off"}`;
    els.btnTogglePublica.disabled = !souHost;

    els.mapaButtons.innerHTML = "";
    for (const m of state.mapas) {
      const btn = document.createElement("button");
      btn.className = "btn-pill map-pill" + (m.id === lb.mapa_id ? " active" : "");
      btn.textContent = m.nome;
      btn.title = m.descricao;
      btn.disabled = !souHost;
      btn.addEventListener("click", () => {
        window.retroSound.tocar("menu");
        enviar({ tipo: "escolher_mapa", mapa_id: m.id });
      });
      els.mapaButtons.appendChild(btn);
    }

    const totalCombatentes = lb.preencher_bots ? 4 : lb.total_humanos;
    els.btnIniciar.disabled = !souHost || totalCombatentes < 2;
    if (souHost) {
      els.lobbyStatusMsg.textContent =
        totalCombatentes < 2
          ? "Aguardando mais 1 jogador (ou ative Bots acima)..."
          : `Pronto! ${lb.total_humanos} jogador(es) + ${lb.preencher_bots ? 4 - lb.total_humanos : 0} bot(s) na arena.`;
    } else {
      els.lobbyStatusMsg.textContent = "Aguardando o dono da sala iniciar a batalha...";
    }

    // Chat
    els.chatMessages.innerHTML = "";
    for (const item of lb.chat || []) {
      const line = document.createElement("div");
      const ehSis = item.autor === "SISTEMA";
      line.className = "chat-line" + (ehSis ? " sistema" : "");
      line.innerHTML = ehSis
        ? escapeHtml(item.texto)
        : `<strong>${escapeHtml(item.autor)}:</strong> ${escapeHtml(item.texto)}`;
      els.chatMessages.appendChild(line);
    }
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }

  // Botões do Lobby
  els.btnCopiarCodigo.addEventListener("click", () => {
    if (!state.codigo) return;
    navigator.clipboard?.writeText(state.codigo).catch(() => {});
    window.retroSound.tocar("menu");
    toast(`Código ${state.codigo} copiado!`);
  });

  els.btnCopiarLink.addEventListener("click", () => {
    if (!state.codigo) return;
    const link = `${window.location.origin}/?sala=${state.codigo}`;
    navigator.clipboard?.writeText(link).catch(() => {});
    window.retroSound.tocar("menu");
    toast("Link de convite copiado! Mande pros amigos.");
  });

  els.btnSairLobby.addEventListener("click", () => desconectarSala());
  els.btnSairGame.addEventListener("click", () => desconectarSala());

  els.btnToggleBots.addEventListener("click", () => {
    if (!state.lobby) return;
    window.retroSound.tocar("menu");
    enviar({ tipo: "toggle_bots", ativo: !state.lobby.preencher_bots });
  });

  els.btnTogglePublica.addEventListener("click", () => {
    if (!state.lobby) return;
    window.retroSound.tocar("menu");
    enviar({ tipo: "toggle_publica", publica: !state.lobby.publica });
  });

  els.btnIniciar.addEventListener("click", () => {
    window.retroSound.tocar("menu");
    enviar({ tipo: "iniciar_partida" });
  });

  els.btnRevanche.addEventListener("click", () => {
    window.retroSound.tocar("menu");
    enviar({ tipo: "iniciar_partida" });
  });

  els.btnVoltarLobby.addEventListener("click", () => {
    window.retroSound.tocar("menu");
    enviar({ tipo: "voltar_lobby" });
  });

  els.chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const txt = els.chatInput.value.trim();
    if (!txt) return;
    enviar({ tipo: "chat", texto: txt });
    els.chatInput.value = "";
  });

  // ================= HUD DA PARTIDA =================
  function atualizarHudJogo(st) {
    const eu = st.combatentes.find((c) => c.id === state.myId);
    const vivosCount = st.combatentes.filter((c) => c.ativo).length;
    els.hudAlive.textContent = `VIVOS x${vivosCount}`;

    if (eu) {
      const cheios = "♥".repeat(Math.max(0, eu.vida));
      const vazios = "♡".repeat(Math.max(0, 3 - eu.vida));
      els.hudLives.textContent = cheios + vazios;
      els.hudScore.textContent = String(eu.pts).padStart(6, "0");

      if (eu.canhao > 0) {
        els.hudWeapon.textContent = `CANHÃO ${Math.ceil(eu.canhao)}s`;
        els.hudWeapon.classList.add("canhao");
      } else {
        els.hudWeapon.textContent = `BOMBA x${eu.bombas_disp}`;
        els.hudWeapon.classList.remove("canhao");
      }

      const pres = state.presidentes[eu.pres];
      els.hudPower.classList.remove("cooldown");
      if (eu.jacare > 0) {
        els.hudPower.textContent = `JACARÉ ${Math.ceil(eu.jacare)}s`;
        els.hudPower.style.color = "#6ae87a";
      } else if (eu.roubada && state.presidentes[eu.roubada]) {
        const pRoub = state.presidentes[eu.roubada];
        els.hudPower.textContent = `[E] ${pRoub.poder}!`;
        els.hudPower.style.color = pRoub.cor;
      } else if (eu.cd > 0) {
        els.hudPower.textContent = `[E] ${Math.ceil(eu.cd)}s`;
        els.hudPower.style.color = "";
        els.hudPower.classList.add("cooldown");
      } else if (eu.pres === "lula" && eu.alvo_roubo && state.presidentes[eu.alvo_roubo]) {
        els.hudPower.textContent = `[E] +${state.presidentes[eu.alvo_roubo].poder}`;
        els.hudPower.style.color = "#ffd240";
      } else {
        els.hudPower.textContent = `[E] ${pres ? pres.poder : "OK"}`;
        els.hudPower.style.color = pres ? pres.cor : "#6ae072";
      }

      els.spectatorBanner.classList.toggle("hidden", eu.ativo || st.encerrada);
    }

    if (st.encerrada) {
      els.gameoverOverlay.classList.remove("hidden");
      els.gameoverTitle.textContent = st.mensagem_fim || "FIM DE PARTIDA";
      els.gameoverTitle.style.color = st.vencedor_id === state.myId ? "#ffd240" : "#ff6b5b";

      const ranking = st.ranking || [];
      const posLabels = ["1ST", "2ND", "3RD", "4TH"];
      els.gameoverRanking.innerHTML = ranking
        .map(
          (r, i) => `
          <div class="ranking-row p${i + 1}">
            <span>${posLabels[i] || `${i + 1}TH`}  ${escapeHtml(r.nome)} [${r.pais}]</span>
            <span>${r.pontos} pts ${r.vivo ? "★" : ""}</span>
          </div>`
        )
        .join("");

      const souHost = state.lobby && state.lobby.host_id === state.myId;
      els.btnRevanche.classList.toggle("hidden", !souHost);
      els.btnVoltarLobby.classList.toggle("hidden", !souHost);
      els.gameoverWaitMsg.classList.toggle("hidden", souHost);
    }
  }

  // ================= CONTROLES DE TECLADO (ZERO DELAY) =================
  const teclasAtivas = new Set();
  let ultimoDx = 0;
  let ultimoDy = 0;

  function calcularDir() {
    let dx = 0, dy = 0;
    if (teclasAtivas.has("KeyA") || teclasAtivas.has("ArrowLeft")) dx = -1;
    if (teclasAtivas.has("KeyD") || teclasAtivas.has("ArrowRight")) dx = 1;
    if (teclasAtivas.has("KeyW") || teclasAtivas.has("ArrowUp")) dy = -1;
    if (teclasAtivas.has("KeyS") || teclasAtivas.has("ArrowDown")) dy = 1;
    return [dx, dy];
  }

  window.addEventListener("keydown", (e) => {
    if (state.view !== "game" || !state.emPartida) return;
    if (document.activeElement && document.activeElement.tagName === "INPUT") return;

    if (
      ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"].includes(e.code)
    ) {
      e.preventDefault();
    }

    const ehMov = [
      "KeyW", "KeyA", "KeyS", "KeyD",
      "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
    ].includes(e.code);

    if (ehMov) {
      teclasAtivas.add(e.code);
      const [dx, dy] = calcularDir();
      if (dx !== ultimoDx || dy !== ultimoDy) {
        ultimoDx = dx;
        ultimoDy = dy;
        renderer.setLocalInput(dx, dy);
        enviar({ tipo: "input", dx, dy });
      }
      return;
    }

    if (e.code === "Space" && !e.repeat) {
      const [dx, dy] = calcularDir();
      enviar({ tipo: "input", dx, dy, bomb: true });
    } else if (e.code === "KeyE" && !e.repeat) {
      const [dx, dy] = calcularDir();
      enviar({ tipo: "input", dx, dy, ability: true });
    }
  });

  window.addEventListener("keyup", (e) => {
    if (!teclasAtivas.has(e.code)) return;
    teclasAtivas.delete(e.code);
    if (state.view === "game" && state.emPartida) {
      const [dx, dy] = calcularDir();
      if (dx !== ultimoDx || dy !== ultimoDy) {
        ultimoDx = dx;
        ultimoDy = dy;
        renderer.setLocalInput(dx, dy);
        enviar({ tipo: "input", dx, dy });
      }
    }
  });

  window.addEventListener("blur", () => {
    if (teclasAtivas.size > 0) {
      teclasAtivas.clear();
      ultimoDx = 0;
      ultimoDy = 0;
      renderer.setLocalInput(0, 0);
      if (state.view === "game" && state.emPartida) {
        enviar({ tipo: "input", dx: 0, dy: 0 });
      }
    }
  });

  // ================= LOOP 60 FPS + ANIMAÇÃO CHIBIS DO LOBBY =================
  let lastTs = performance.now();
  let lobbyAnimAcc = 0;

  function frameLoop(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;

    if (state.view === "game") {
      renderer.render(dt);
    } else if (state.view === "lobby") {
      lobbyAnimAcc += dt;
      if (lobbyAnimAcc >= 0.14) {
        lobbyAnimAcc = 0;
        state.chibiAnimFrame = (state.chibiAnimFrame + 1) % 6;
        document.querySelectorAll(".chibi-sprite[data-anim='1']").forEach((el) => {
          el.style.backgroundPosition = `${-state.chibiAnimFrame * 64}px 0px`;
        });
      }
    }
    requestAnimationFrame(frameLoop);
  }
  requestAnimationFrame(frameLoop);

  // Atualizar lista de salas públicas periodicamente na home
  atualizarSalasPublicas();
  state.salasTimer = setInterval(() => {
    if (state.view === "home") atualizarSalasPublicas();
  }, 5000);
})();
