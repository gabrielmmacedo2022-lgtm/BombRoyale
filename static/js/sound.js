// Sintetizador 16-bit procedural com Web Audio API (zero arquivos de áudio externos)
class RetroSound {
  constructor() {
    this.ctx = null;
    this.mutado = false;
  }

  _ensureCtx() {
    if (this.mutado) return null;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  alternarMudo() {
    this.mutado = !this.mutado;
    return this.mutado;
  }

  _sweep(freqIni, freqFim, dur, type = "square", gainVal = 0.16) {
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freqIni, now);
    osc.frequency.exponentialRampToValueAtTime(Math.max(25, freqFim), now + dur);
    gain.gain.setValueAtTime(gainVal, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + dur);
  }

  _noise(dur, gainVal = 0.22, cutoff = 600) {
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const now = ctx.currentTime;
    const length = Math.floor(ctx.sampleRate * dur);
    const buf = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < length; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / length, 1.5);
    }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.setValueAtTime(cutoff, now);
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(gainVal, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
    src.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    src.start(now);
  }

  _arpeggio(notes, stepDur = 0.055, type = "square", gainVal = 0.14) {
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const base = ctx.currentTime;
    notes.forEach((freq, i) => {
      const t = base + i * stepDur;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, t);
      gain.gain.setValueAtTime(gainVal, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + stepDur * 0.95);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t);
      osc.stop(t + stepDur);
    });
  }

  tocar(nome) {
    if (this.mutado) return;
    switch (nome) {
      case "bomba":
        this._sweep(220, 110, 0.09, "square", 0.14);
        break;
      case "explosao":
        this._noise(0.32, 0.28, 700);
        this._sweep(120, 38, 0.25, "sawtooth", 0.16);
        break;
      case "muro":
        this._sweep(165, 72, 0.16, "square", 0.18);
        this._noise(0.08, 0.16, 500);
        break;
      case "missil":
        this._sweep(620, 95, 0.28, "sawtooth", 0.18);
        this._noise(0.22, 0.15, 1400);
        break;
      case "bloqueado":
        this._sweep(620, 310, 0.15, "triangle", 0.2);
        break;
      case "roubar":
        this._arpeggio([440, 587, 784, 1046], 0.05, "square", 0.14);
        break;
      case "jacare":
        this._sweep(165, 85, 0.24, "sawtooth", 0.2);
        break;
      case "mordida":
        this._sweep(320, 90, 0.12, "sawtooth", 0.22);
        break;
      case "canhao":
        this._sweep(760, 110, 0.32, "sawtooth", 0.2);
        this._noise(0.24, 0.18, 1600);
        break;
      case "coletar":
        this._arpeggio([523, 659, 784, 1046], 0.055, "triangle", 0.16);
        break;
      case "dano":
        this._sweep(280, 90, 0.16, "square", 0.18);
        break;
      case "menu":
        this._sweep(520, 680, 0.045, "square", 0.1);
        break;
      case "vitoria":
        this._arpeggio([523, 659, 784, 1046, 784, 1046], 0.09, "square", 0.16);
        break;
      case "derrota":
        this._arpeggio([392, 349, 311, 261], 0.12, "sawtooth", 0.15);
        break;
    }
  }
}

window.retroSound = new RetroSound();
