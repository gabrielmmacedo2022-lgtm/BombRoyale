// Renderizador HTML5 Canvas 60 FPS fiel ao estilo 16-bit do Bomb Royale
const CELL = 56;
const W = 15 * CELL;
const H = 13 * CELL;
const COMBATENTE_TAM = 36;
const BOMBA_TAM = 36;
const TOLERANCIA_QUINA = 18;
const VEL_JOGADOR = 180;
const MULT_JACARE = 1.4;
const DIR_ROW = { baixo: 0, cima: 1, direita: 2, esquerda: 3 };

function rectsColidem(ax, ay, aw, ah, bx, by, bw, bh) {
  return ax < bx + bw && ax + aw > bx && ay < by + bh && ay + ah > by;
}

class ArenaRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.ctx.imageSmoothingEnabled = false;
    this.imgs = {};
    this.loaded = false;
    this.state = null;
    this.myId = null;
    this.lerpPos = new Map();
    this.blocosSet = new Set();
    this.localInput = { dx: 0, dy: 0 };
    this.rttMs = 150;
    this.pred = null;
    this.stopTimer = 0;
    this.popups = [];
    this.shakeTime = 0;
    this.shakeAmp = 0;
    this.time = 0;
    this._carregarAssets();
  }

  _carregarAssets() {
    const mapa = {
      grass: "/static/assets/background_grass.jpg",
      trump: "/static/assets/player_trump.png",
      putin: "/static/assets/player_putin.png",
      lula: "/static/assets/player_lula.png",
      bolsonaro: "/static/assets/player_bolsonaro.png",
      jacare: "/static/assets/player_jacare.png",
      bomb: "/static/assets/bomb.png",
      explosion: "/static/assets/explosion.png",
    };
    let faltam = Object.keys(mapa).length;
    for (const [k, url] of Object.entries(mapa)) {
      const img = new Image();
      img.onload = () => {
        faltam--;
        if (faltam <= 0) this.loaded = true;
      };
      img.src = url;
      this.imgs[k] = img;
    }
  }

  resetar() {
    this.state = null;
    this.lerpPos.clear();
    this.blocosSet.clear();
    this.localInput = { dx: 0, dy: 0 };
    this.pred = null;
    this.stopTimer = 0;
    this.popups = [];
    this.shakeTime = 0;
    this.shakeAmp = 0;
  }

  setLocalInput(dx, dy) {
    this.localInput.dx = dx;
    this.localInput.dy = dy;
    if (dx !== 0 || dy !== 0) {
      this.stopTimer = 0;
    }
  }

  setRttMs(rtt) {
    if (Number.isFinite(rtt) && rtt > 0) {
      this.rttMs = rtt;
    }
  }

  aplicarEstado(estado, myId) {
    this.state = estado;
    this.myId = myId;
    this.blocosSet.clear();
    if (estado.blocos) {
      for (const [col, lin] of estado.blocos) {
        this.blocosSet.add(`${col},${lin}`);
      }
    }

    const eu = estado.combatentes ? estado.combatentes.find((c) => c.id === myId) : null;
    if (!eu || !eu.ativo || estado.encerrada) {
      this.pred = null;
    } else if (!this.pred) {
      this.pred = { x: eu.x, y: eu.y, dir: eu.dir, mov: eu.mov };
    } else {
      const vel = VEL_JOGADOR * (eu.jacare > 0 ? MULT_JACARE : 1.0);
      const rttSec = Math.max(0.05, Math.min(0.6, this.rttMs / 1000));
      const movingLocally = (this.localInput.dx !== 0 || this.localInput.dy !== 0) && (estado.contagem || 0) <= 0;
      const dist = Math.hypot(this.pred.x - eu.x, this.pred.y - eu.y);

      if (dist > 105 || this._colideDeslocadoLocal(this.pred.x, this.pred.y, 0, 0)) {
        this.pred.x = eu.x;
        this.pred.y = eu.y;
      } else if (movingLocally) {
        const maxLead = vel * (rttSec + 0.08) + 12;
        if (dist > maxLead) {
          const pull = Math.min(0.45, (dist - maxLead) / 40 + 0.15);
          this.pred.x += (eu.x - this.pred.x) * pull;
          this.pred.y += (eu.y - this.pred.y) * pull;
        }
      }
    }

    if (estado.eventos) {
      for (const ev of estado.eventos) {
        if (ev.tipo === "popup") {
          this.popups.push({
            texto: ev.texto,
            x: ev.x,
            y: ev.y,
            cor: ev.cor || "#ffe060",
            tempo: 1.05,
            duracao: 1.05,
          });
        } else if (ev.tipo === "shake") {
          this.shakeAmp = Math.max(this.shakeAmp, ev.intensidade || 4);
          this.shakeTime = Math.max(this.shakeTime, ev.duracao || 0.16);
        } else if (ev.tipo === "sfx") {
          window.retroSound.tocar(ev.nome);
        }
      }
    }
  }

  _colideDeslocadoLocal(px, py, dx, dy) {
    if (!this.state) return false;
    const rx = px - COMBATENTE_TAM / 2;
    const ry = py - COMBATENTE_TAM / 2;
    const rw = COMBATENTE_TAM;
    const rh = COMBATENTE_TAM;
    const offB = (CELL - BOMBA_TAM) / 2;

    const bombasSobrepostas = new Set();
    for (const b of this.state.bombas || []) {
      const bx = b.col * CELL + offB;
      const by = b.lin * CELL + offB;
      if (rectsColidem(rx, ry, rw, rh, bx, by, BOMBA_TAM, BOMBA_TAM)) {
        bombasSobrepostas.add(b.id);
      }
    }

    const nx = rx + dx;
    const ny = ry + dy;
    const c0 = Math.max(0, Math.floor(nx / CELL) - 1);
    const c1 = Math.min(14, Math.floor((nx + rw) / CELL) + 1);
    const l0 = Math.max(0, Math.floor(ny / CELL) - 1);
    const l1 = Math.min(12, Math.floor((ny + rh) / CELL) + 1);
    for (let lin = l0; lin <= l1; lin++) {
      for (let col = c0; col <= c1; col++) {
        if (this.blocosSet.has(`${col},${lin}`)) {
          if (rectsColidem(nx, ny, rw, rh, col * CELL, lin * CELL, CELL, CELL)) {
            return true;
          }
        }
      }
    }

    for (const b of this.state.bombas || []) {
      if (bombasSobrepostas.has(b.id)) continue;
      const bx = b.col * CELL + offB;
      const by = b.lin * CELL + offB;
      if (rectsColidem(nx, ny, rw, rh, bx, by, BOMBA_TAM, BOMBA_TAM)) {
        return true;
      }
    }
    return false;
  }

  _tentarMoverLocal(pred, dx, dy) {
    if (dx === 0 && dy === 0) return false;
    if (this._colideDeslocadoLocal(pred.x, pred.y, dx, dy)) return false;
    pred.x += dx;
    pred.y += dy;
    return true;
  }

  _deslizarQuinaLocal(pred, dirX, dirY, passo) {
    const latX = dirX !== 0 ? 0 : 1;
    const latY = dirX !== 0 ? 1 : 0;
    for (let dist = 1; dist <= TOLERANCIA_QUINA; dist++) {
      for (const sentido of [-1, 1]) {
        const ax = latX * sentido * dist;
        const ay = latY * sentido * dist;
        if (
          !this._colideDeslocadoLocal(pred.x, pred.y, ax + dirX * passo, ay + dirY * passo) &&
          !this._colideDeslocadoLocal(pred.x, pred.y, ax, ay)
        ) {
          const deslize = Math.min(passo, dist) * sentido;
          return this._tentarMoverLocal(pred, latX * deslize, latY * deslize);
        }
      }
    }
    return false;
  }

  _atualizarPredicaoLocal(dt, eu) {
    if (!this.pred || !this.state) return;
    if ((this.state.contagem || 0) > 0 || this.state.encerrada) {
      this.pred.x = eu.x;
      this.pred.y = eu.y;
      this.pred.dir = eu.dir;
      this.pred.mov = eu.mov;
      return;
    }

    const { dx, dy } = this.localInput;
    if (dx > 0) this.pred.dir = "direita";
    else if (dx < 0) this.pred.dir = "esquerda";
    else if (dy > 0) this.pred.dir = "baixo";
    else if (dy < 0) this.pred.dir = "cima";

    if (dx !== 0 || dy !== 0) {
      this.stopTimer = 0;
      const mult = eu.jacare > 0 ? MULT_JACARE : 1.0;
      const passo = VEL_JOGADOR * mult * dt;
      const mx = this._tentarMoverLocal(this.pred, dx * passo, 0);
      const my = this._tentarMoverLocal(this.pred, 0, dy * passo);
      let moveu = mx || my;
      if (!moveu) {
        moveu = this._deslizarQuinaLocal(this.pred, dx, dy, passo);
      }
      this.pred.mov = moveu;
    } else {
      this.pred.mov = false;
      this.stopTimer += dt;
      const rttSec = Math.max(0.05, Math.min(0.6, this.rttMs / 1000));
      if (this.stopTimer > rttSec * 0.55 + 0.04 || !eu.mov) {
        const dxErr = eu.x - this.pred.x;
        const dyErr = eu.y - this.pred.y;
        if (Math.hypot(dxErr, dyErr) < 0.6) {
          this.pred.x = eu.x;
          this.pred.y = eu.y;
        } else {
          const f = Math.min(1, dt * 14);
          this.pred.x += dxErr * f;
          this.pred.y += dyErr * f;
        }
      }
    }
  }

  render(dt) {
    this.time += dt;
    const ctx = this.ctx;
    ctx.imageSmoothingEnabled = false;

    // Atualiza popups e tremor
    for (const p of this.popups) {
      p.tempo -= dt;
      p.y -= 36 * dt;
    }
    this.popups = this.popups.filter((p) => p.tempo > 0);
    if (this.shakeTime > 0) {
      this.shakeTime = Math.max(0, this.shakeTime - dt);
      if (this.shakeTime === 0) this.shakeAmp = 0;
    }

    ctx.save();
    ctx.fillStyle = "#14100e";
    ctx.fillRect(0, 0, W, H);

    if (this.shakeTime > 0 && this.shakeAmp > 0) {
      const ox = (Math.random() * 2 - 1) * this.shakeAmp;
      const oy = (Math.random() * 2 - 1) * this.shakeAmp;
      ctx.translate(Math.round(ox), Math.round(oy));
    }

    // 1. Grama de fundo
    if (this.imgs.grass && this.imgs.grass.complete) {
      ctx.drawImage(this.imgs.grass, 0, 0, W, H);
    } else {
      ctx.fillStyle = "#488f3b";
      ctx.fillRect(0, 0, W, H);
    }

    if (!this.state) {
      ctx.restore();
      return;
    }

    // 2. Blocos (paredes 16-bit, caixotes e Muros do Trump)
    for (const [col, lin, dest, ehTrump] of this.state.blocos) {
      const x = col * CELL;
      const y = lin * CELL;
      if (!dest) {
        this._desenharParedePedra(ctx, x, y);
      } else if (ehTrump) {
        this._desenharMuroTrump(ctx, x, y);
      } else {
        this._desenharCaixote(ctx, x, y);
      }
    }

    // 3. Canhão Pickup flutuante
    if (this.state.pickup) {
      this._desenharPickupCanhao(ctx, this.state.pickup[0], this.state.pickup[1]);
    }

    // 4. Bombas animadas
    for (const b of this.state.bombas) {
      this._desenharBomba(ctx, b);
    }

    // 5. Explosões em cruz
    for (const exp of this.state.explosoes) {
      this._desenharExplosao(ctx, exp);
    }

    // 6. Rastros (Míssil da Rússia e Canhão Direcional)
    for (const r of this.state.rastros) {
      this._desenharRastro(ctx, r);
    }

    // 7. Combatentes ordenados por Y (predição local 0ms p/ você + interpolação p/ rivais)
    const vivos = this.state.combatentes.filter((c) => c.ativo);
    const euVivo = vivos.find((c) => c.id === this.myId);
    if (euVivo && this.pred) {
      this._atualizarPredicaoLocal(dt, euVivo);
    }

    const interpolados = vivos.map((c) => {
      if (c.id === this.myId && this.pred) {
        const cLocal = { ...c, dir: this.pred.dir, mov: this.pred.mov };
        this.lerpPos.set(c.id, { x: this.pred.x, y: this.pred.y });
        return { c: cLocal, x: this.pred.x, y: this.pred.y };
      }
      let pos = this.lerpPos.get(c.id);
      if (!pos || Math.hypot(c.x - pos.x, c.y - pos.y) > 95) {
        pos = { x: c.x, y: c.y };
      } else {
        const f = Math.min(1, dt * 20);
        pos.x += (c.x - pos.x) * f;
        pos.y += (c.y - pos.y) * f;
      }
      this.lerpPos.set(c.id, pos);
      return { c, x: pos.x, y: pos.y };
    });
    interpolados.sort((a, b) => a.y - b.y);

    for (const item of interpolados) {
      this._desenharCombatente(ctx, item.c, item.x, item.y);
    }

    // 8. Plaquinhas (bandeirinha + nome + mini corações + barra jacaré)
    for (const item of interpolados) {
      this._desenharIdentificacao(ctx, item.c, item.x, item.y);
    }

    // 9. Popups flutuantes
    for (const p of this.popups) {
      this._desenharPopup(ctx, p);
    }

    // 10. Contagem regressiva 3-2-1-BOMBA!
    if (this.state.contagem > 0) {
      this._desenharContagem(ctx, this.state.contagem);
    }

    ctx.restore();
  }

  _desenharParedePedra(ctx, x, y) {
    ctx.fillStyle = "#5a5a64";
    ctx.fillRect(x, y, CELL, CELL);
    ctx.fillStyle = "#848692";
    ctx.fillRect(x, y, CELL, 3);
    ctx.fillRect(x, y, 3, CELL);
    ctx.fillStyle = "#383a42";
    ctx.fillRect(x, y + CELL - 3, CELL, 3);
    ctx.fillRect(x + CELL - 3, y, 3, CELL);
    ctx.fillStyle = "#40424a";
    ctx.fillRect(x + 3, y + CELL / 2 - 1, CELL - 6, 2);
    ctx.fillRect(x + CELL / 2 - 1, y + 3, 2, CELL / 2 - 3);
    ctx.fillRect(x + CELL / 4, y + CELL / 2, 2, CELL / 2 - 3);
    ctx.fillRect(x + (3 * CELL) / 4, y + CELL / 2, 2, CELL / 2 - 3);
    ctx.strokeStyle = "#202026";
    ctx.lineWidth = 2;
    ctx.strokeRect(x + 1, y + 1, CELL - 2, CELL - 2);
  }

  _desenharCaixote(ctx, x, y) {
    ctx.fillStyle = "#9c663a";
    ctx.fillRect(x, y, CELL, CELL);
    ctx.fillStyle = "#c28a56";
    ctx.fillRect(x, y, CELL, 3);
    ctx.fillRect(x, y, 3, CELL);
    ctx.fillStyle = "#5e3a1e";
    ctx.fillRect(x, y + CELL - 3, CELL, 3);
    ctx.fillRect(x + CELL - 3, y, 3, CELL);
    ctx.strokeStyle = "#2a1a10";
    ctx.lineWidth = 2;
    ctx.strokeRect(x + 1, y + 1, CELL - 2, CELL - 2);
    ctx.strokeStyle = "#5e3a1e";
    ctx.strokeRect(x + 8, y + 8, CELL - 16, CELL - 16);
    ctx.beginPath();
    ctx.moveTo(x + 8, y + 8);
    ctx.lineTo(x + CELL - 8, y + CELL - 8);
    ctx.stroke();
  }

  _desenharMuroTrump(ctx, x, y) {
    ctx.fillStyle = "#9498a2";
    ctx.fillRect(x, y, CELL, CELL);
    ctx.fillStyle = "#606470";
    for (const oy of [14, 28, 42]) {
      ctx.fillRect(x + 3, y + oy, CELL - 6, 2);
    }
    ctx.fillRect(x + CELL / 2 - 1, y + 14, 2, 14);
    ctx.fillRect(x + 16, y + 28, 2, 14);
    ctx.fillRect(x + CELL - 16, y + 28, 2, 14);
    // Topo metálico
    ctx.fillStyle = "#c0c6d2";
    ctx.fillRect(x + 2, y + 2, CELL - 4, 10);
    ctx.strokeStyle = "#3e424c";
    ctx.lineWidth = 2;
    for (let rx = x + 6; rx < x + CELL - 6; rx += 10) {
      ctx.beginPath();
      ctx.moveTo(rx, y + 3);
      ctx.lineTo(rx + 5, y + 10);
      ctx.stroke();
    }
    // Faixa EUA na base
    const fy = y + CELL - 12;
    ctx.fillStyle = "#224a9c";
    ctx.fillRect(x + 3, fy, 16, 9);
    ctx.fillStyle = "#d82e34";
    ctx.fillRect(x + 19, fy, CELL - 22, 3);
    ctx.fillStyle = "#f5f5f5";
    ctx.fillRect(x + 19, fy + 3, CELL - 22, 3);
    ctx.fillStyle = "#d82e34";
    ctx.fillRect(x + 19, fy + 6, CELL - 22, 3);
    ctx.strokeStyle = "#1c1e26";
    ctx.strokeRect(x + 1, y + 1, CELL - 2, CELL - 2);
  }

  _desenharPickupCanhao(ctx, col, lin) {
    const cx = col * CELL + CELL / 2;
    const bob = Math.sin(this.time * 5.2) * 3.5;
    const cy = lin * CELL + CELL / 2 + bob;

    ctx.fillStyle = "rgba(0,0,0,0.42)";
    ctx.beginPath();
    ctx.ellipse(cx, lin * CELL + CELL - 12, 15, 5, 0, 0, Math.PI * 2);
    ctx.fill();

    const rHalo = 17 + Math.sin(this.time * 6.5) * 2.5;
    ctx.fillStyle = "rgba(82, 216, 255, 0.28)";
    ctx.beginPath();
    ctx.arc(cx, cy, rHalo, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(180, 245, 255, 0.7)";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.fillStyle = "#14100e";
    ctx.fillRect(cx - 12, cy - 7, 24, 14);
    ctx.fillStyle = "#48cef8";
    ctx.fillRect(cx - 10, cy - 5, 18, 10);
    ctx.fillStyle = "#dcfaff";
    ctx.fillRect(cx - 8, cy - 4, 12, 3);
    ctx.fillStyle = "#2870a4";
    ctx.fillRect(cx - 10, cy + 2, 18, 3);
    ctx.fillStyle = "#14100e";
    ctx.fillRect(cx + 8, cy - 6, 6, 12);
    ctx.fillStyle = "#ffd642";
    ctx.fillRect(cx + 9, cy - 4, 3, 8);
    ctx.fillStyle = "#14100e";
    ctx.beginPath();
    ctx.arc(cx - 5, cy + 7, 5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#e8a838";
    ctx.beginPath();
    ctx.arc(cx - 5, cy + 7, 3, 0, Math.PI * 2);
    ctx.fill();
  }

  _desenharBomba(ctx, b) {
    const img = this.imgs.bomb;
    const x = b.col * CELL;
    const y = b.lin * CELL;
    if (img && img.complete) {
      const urgencia = b.delay <= 1.1;
      const base = urgencia ? 3 : 0;
      const frame = base + (Math.floor(this.time * 7) % 3);
      ctx.drawImage(img, frame * 56, 0, 56, 56, x, y, CELL, CELL);
    } else {
      ctx.fillStyle = b.delay <= 1.1 ? "#d83030" : "#222";
      ctx.beginPath();
      ctx.arc(x + CELL / 2, y + CELL / 2, 16, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  _desenharExplosao(ctx, exp) {
    const img = this.imgs.explosion;
    const frame = Math.min(3, Math.floor((1 - exp.prog) * 4));
    for (const c of exp.celulas) {
      const cx = c.col * CELL + CELL / 2;
      const cy = c.lin * CELL + CELL / 2;
      if (img && img.complete) {
        let row = 0;
        let angle = 0;
        if (c.tipo === "lado") {
          row = 1;
          angle = c.dir === 2 || c.dir === 3 ? Math.PI / 2 : 0;
        } else if (c.tipo === "ponta") {
          row = 2;
          // dir: 0=esq, 1=dir, 2=cima, 3=baixo (conforme DIRECOES = [(-1,0),(1,0),(0,-1),(0,1)])
          if (c.dir === 0) angle = Math.PI;
          else if (c.dir === 1) angle = 0;
          else if (c.dir === 2) angle = -Math.PI / 2;
          else if (c.dir === 3) angle = Math.PI / 2;
        }
        ctx.save();
        ctx.translate(cx, cy);
        if (angle) ctx.rotate(angle);
        ctx.drawImage(img, frame * 56, row * 56, 56, 56, -CELL / 2, -CELL / 2, CELL, CELL);
        ctx.restore();
      } else {
        ctx.fillStyle = "rgba(255, 160, 40, 0.85)";
        ctx.fillRect(c.col * CELL + 4, c.lin * CELL + 4, CELL - 8, CELL - 8);
      }
    }
  }

  _desenharRastro(ctx, r) {
    const prog = Math.max(0.05, r.prog);
    const ehCanhao = r.tipo === "canhao";
    const corExt = ehCanhao ? "#38b6ff" : "#e04022";
    const corInt = ehCanhao ? "#dcf8ff" : "#ffd656";
    const espExt = Math.max(6, Math.round(24 * prog));
    const espInt = Math.max(3, Math.round(12 * prog));

    r.celulas.forEach(([col, lin], idx) => {
      const cx = col * CELL + CELL / 2;
      const cy = lin * CELL + CELL / 2;
      if (r.dx !== 0) {
        ctx.fillStyle = corExt;
        ctx.fillRect(col * CELL, cy - espExt / 2, CELL, espExt);
        ctx.fillStyle = corInt;
        ctx.fillRect(col * CELL, cy - espInt / 2, CELL, espInt);
      } else {
        ctx.fillStyle = corExt;
        ctx.fillRect(cx - espExt / 2, lin * CELL, espExt, CELL);
        ctx.fillStyle = corInt;
        ctx.fillRect(cx - espInt / 2, lin * CELL, espInt, CELL);
      }

      if (!ehCanhao && idx === r.celulas.length - 1 && prog > 0.25) {
        this._desenharOgiva(ctx, cx, cy, r.dx, r.dy);
      }
    });

    if (r.bloq && r.cbloq) {
      const bx = r.cbloq[0] * CELL + CELL / 2;
      const by = r.cbloq[1] * CELL + CELL / 2;
      const raio = 14 + (1 - prog) * 18;
      ctx.strokeStyle = "#6ed2ff";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(bx, by, raio, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeStyle = "#fff08c";
      ctx.lineWidth = 2;
      for (let a = 0; a < 360; a += 45) {
        const rad = (a * Math.PI) / 180;
        ctx.beginPath();
        ctx.moveTo(bx + Math.cos(rad) * (raio - 6), by + Math.sin(rad) * (raio - 6));
        ctx.lineTo(bx + Math.cos(rad) * (raio + 6), by + Math.sin(rad) * (raio + 6));
        ctx.stroke();
      }
    }
  }

  _desenharOgiva(ctx, cx, cy, dx, dy) {
    ctx.save();
    ctx.translate(cx, cy);
    let ang = 0;
    if (dx < 0) ang = Math.PI;
    else if (dy > 0) ang = Math.PI / 2;
    else if (dy < 0) ang = -Math.PI / 2;
    ctx.rotate(ang);

    ctx.fillStyle = "#d7dce4";
    ctx.fillRect(-14, -8, 28, 16);
    ctx.strokeStyle = "#1c1818";
    ctx.lineWidth = 2;
    ctx.strokeRect(-14, -8, 28, 16);
    ctx.fillStyle = "#d22a2a";
    ctx.fillRect(-4, -6, 8, 12);

    ctx.beginPath();
    ctx.moveTo(14, -8);
    ctx.lineTo(26, 0);
    ctx.lineTo(14, 8);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  _desenharCombatente(ctx, c, x, y) {
    const ehJacare = c.jacare > 0;
    const ehEu = c.id === this.myId;

    // Aura no chão
    if (ehJacare) {
      const pulso = Math.sin(this.time * 12) * 1.5;
      ctx.fillStyle = "rgba(84, 240, 108, 0.45)";
      ctx.beginPath();
      ctx.ellipse(x, y + 22 + pulso, 27, 11, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#dcffa0";
      ctx.lineWidth = 2;
      ctx.stroke();
    } else if (!c.bot) {
      ctx.fillStyle = ehEu ? "rgba(92, 224, 255, 0.38)" : "rgba(255, 190, 90, 0.28)";
      ctx.beginPath();
      ctx.ellipse(x, y + 22, 22, 9, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = ehEu ? "#5ce0ff" : c.cor;
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    const sheet = this.imgs[ehJacare ? "jacare" : c.pres];
    if (sheet && sheet.complete) {
      const row = DIR_ROW[c.dir] ?? 0;
      const col = c.mov ? Math.floor(this.time * 10) % 6 : 0;
      const piscando = c.flash && Math.floor(this.time * 24) % 2 === 0;
      if (piscando) ctx.filter = "brightness(1.9) saturate(1.8)";
      ctx.drawImage(sheet, col * 64, row * 64, 64, 64, Math.round(x - 32), Math.round(y - 34), 64, 64);
      if (piscando) ctx.filter = "none";
    }
  }

  _desenharBandeirinha(ctx, pais, x, y) {
    const w = 14, h = 9;
    ctx.fillStyle = "#14100e";
    ctx.fillRect(x - 1, y - 1, w + 2, h + 2);
    if (pais === "EUA") {
      for (let i = 0; i < 5; i++) {
        ctx.fillStyle = i % 2 === 0 ? "#d62a2e" : "#f6f6f6";
        ctx.fillRect(x, y + i * 2, w, i < 4 ? 2 : 1);
      }
      ctx.fillStyle = "#204298";
      ctx.fillRect(x, y, 6, 5);
    } else if (pais === "RU") {
      ctx.fillStyle = "#f6f6f6"; ctx.fillRect(x, y, w, 3);
      ctx.fillStyle = "#2456c4"; ctx.fillRect(x, y + 3, w, 3);
      ctx.fillStyle = "#d62a2e"; ctx.fillRect(x, y + 6, w, 3);
    } else if (pais === "BR") {
      ctx.fillStyle = "#189a44"; ctx.fillRect(x, y, w, h);
      ctx.fillStyle = "#f8d62a";
      ctx.beginPath();
      ctx.moveTo(x + w / 2, y + 1);
      ctx.lineTo(x + w - 2, y + h / 2);
      ctx.lineTo(x + w / 2, y + h - 2);
      ctx.lineTo(x + 2, y + h / 2);
      ctx.closePath();
      ctx.fill();
      ctx.fillStyle = "#2048a8";
      ctx.beginPath();
      ctx.arc(x + w / 2, y + h / 2, 2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  _desenharIdentificacao(ctx, c, x, y) {
    const ehEu = c.id === this.myId;
    const rotulo = ehEu ? `VOCÊ (${c.apelido})` : c.nome;
    ctx.font = "bold 11px Consolas, monospace";
    const txtW = Math.ceil(ctx.measureText(rotulo).width);
    const totalW = txtW + 18;
    const bx = Math.max(8, Math.min(W - totalW - 8, Math.round(x - totalW / 2)));
    const abaixo = y < 98;
    const by = abaixo ? Math.round(y + 30) : Math.round(y - 46);

    ctx.fillStyle = "rgba(18, 14, 12, 0.74)";
    ctx.fillRect(bx - 4, by - 2, totalW + 8, 15);
    if (!c.bot) {
      ctx.strokeStyle = ehEu ? "#5ce0ff" : c.cor;
      ctx.lineWidth = 1;
      ctx.strokeRect(bx - 4, by - 2, totalW + 8, 15);
    }

    this._desenharBandeirinha(ctx, c.pais, bx, by + 1);
    ctx.fillStyle = "#120e0c";
    ctx.fillText(rotulo, bx + 18, by + 10);
    ctx.fillStyle = ehEu ? "#5ce0ff" : c.bot ? "#f8f2e0" : c.cor;
    ctx.fillText(rotulo, bx + 17, by + 9);

    // Mini corações de vida
    const totalV = Math.max(3, c.vida);
    const vw = totalV * 8 - 2;
    const vx0 = Math.round(x - vw / 2);
    const vy = by + 15;
    for (let i = 0; i < totalV; i++) {
      ctx.fillStyle = "#120e0c";
      ctx.fillRect(vx0 + i * 8 - 1, vy - 1, 7, 6);
      ctx.fillStyle = i < c.vida ? "#ec3838" : "#362e2a";
      ctx.fillRect(vx0 + i * 8, vy, 5, 4);
    }

    if (c.jacare > 0) {
      const bw = 36;
      const barX = Math.round(x - bw / 2);
      const barY = abaixo ? by + 23 : by - 8;
      const frac = Math.max(0, Math.min(1, c.jacare / 5.0));
      ctx.fillStyle = "#120e0c";
      ctx.fillRect(barX - 1, barY - 1, bw + 2, 6);
      ctx.fillStyle = "#60f072";
      ctx.fillRect(barX, barY, Math.round(bw * frac), 4);
    } else if (c.canhao > 0) {
      const cyInd = abaixo ? by + 25 : by - 6;
      ctx.fillStyle = "#52e0ff";
      ctx.beginPath();
      ctx.arc(x, cyInd, 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#14100e";
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  _desenharPopup(ctx, p) {
    const alpha = Math.max(0, Math.min(1, (p.tempo / p.duracao) * 1.4));
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = "bold 15px Consolas, monospace";
    ctx.textAlign = "center";
    const px = Math.max(60, Math.min(W - 60, Math.round(p.x)));
    const py = Math.max(32, Math.round(p.y));
    ctx.fillStyle = "#100c0a";
    ctx.fillText(p.texto, px + 2, py + 2);
    ctx.fillStyle = p.cor;
    ctx.fillText(p.texto, px, py);
    ctx.restore();
  }

  _desenharContagem(ctx, tempo) {
    let txt = "BOMBA!";
    let cor = "#6ae072";
    if (tempo > 1.7) { txt = "3"; cor = "#ffd240"; }
    else if (tempo > 1.0) { txt = "2"; cor = "#e87a2a"; }
    else if (tempo > 0.35) { txt = "1"; cor = "#e03838"; }

    const bw = txt.length > 1 ? 280 : 130;
    const bh = 96;
    const bx = (W - bw) / 2;
    const by = (H - bh) / 2;
    ctx.fillStyle = "rgba(22, 17, 15, 0.88)";
    ctx.fillRect(bx, by, bw, bh);
    ctx.strokeStyle = "#b08658";
    ctx.lineWidth = 3;
    ctx.strokeRect(bx, by, bw, bh);
    ctx.font = "bold 62px Consolas, monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#100c0a";
    ctx.fillText(txt, W / 2 + 3, H / 2 + 5);
    ctx.fillStyle = cor;
    ctx.fillText(txt, W / 2, H / 2 + 2);
    ctx.textBaseline = "alphabetic";
    ctx.textAlign = "start";
  }
}

window.ArenaRenderer = ArenaRenderer;
