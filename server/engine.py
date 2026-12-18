from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from .config import (
    ALCANCE_ROUBO_LULA,
    BOMBA_ALTURA,
    BOMBA_DELAY,
    BOMBA_LARGURA,
    BOMBA_MUNICAO_MAX,
    BOMBA_RAIO,
    CANHAO_DURACAO,
    CANHAO_RESPAWN,
    CENTRO_MAPA,
    COLUNAS,
    COOLDOWN_BOLSONARO,
    COOLDOWN_LULA,
    COOLDOWN_MORDIDA_JACARE,
    COOLDOWN_PUTIN,
    COOLDOWN_TRUMP,
    CORES_SLOTS,
    DANO_MISSIL_PUTIN,
    DURACAO_CONTAGEM,
    DURACAO_JACARE,
    EXPLOSAO_DURACAO,
    LINHAS,
    MAX_MUROS_BOT_TRUMP,
    MIN_CELULAS_LIVRES_BOT_TRUMP,
    MULT_VELOCIDADE_JACARE,
    PRESIDENTES,
    RASTRO_CANHAO_DURACAO,
    RASTRO_MISSIL_DURACAO,
    SPAWNS,
    TAMANHO_CELULA,
    TAMANHO_COMBATENTE,
    TOLERANCIA_QUINA,
    VELOCIDADE_BOT,
    VELOCIDADE_JOGADOR,
    VIDA_INICIAL,
)
from .maps import obter_grade_mapa

Celula = tuple[int, int]
DIRECOES: list[tuple[int, int]] = [(-1, 0), (1, 0), (0, -1), (0, 1)]
DIR_PARA_VETOR: dict[str, tuple[int, int]] = {
    "esquerda": (-1, 0),
    "direita": (1, 0),
    "cima": (0, -1),
    "baixo": (0, 1),
}


def centro_celula(col: int, lin: int) -> tuple[float, float]:
    return col * TAMANHO_CELULA + TAMANHO_CELULA / 2, lin * TAMANHO_CELULA + TAMANHO_CELULA / 2


def celula_de_pos(x: float, y: float) -> Celula:
    return int(x // TAMANHO_CELULA), int(y // TAMANHO_CELULA)


def rects_colidem(
    ax: float, ay: float, aw: float, ah: float, bx: float, by: float, bw: float, bh: float
) -> bool:
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


@dataclass
class BlocoState:
    col: int
    lin: int
    destrutivel: bool
    estilo: str = "padrao"  # "padrao" | "muro_trump"
    ativo: bool = True

    @property
    def eh_muro_trump(self) -> bool:
        return self.estilo == "muro_trump"


@dataclass
class BombaState:
    id: int
    dono_id: str
    col: int
    lin: int
    delay: float = BOMBA_DELAY
    raio: int = BOMBA_RAIO
    ativo: bool = True

    @property
    def x(self) -> float:
        return self.col * TAMANHO_CELULA + (TAMANHO_CELULA - BOMBA_LARGURA) / 2

    @property
    def y(self) -> float:
        return self.lin * TAMANHO_CELULA + (TAMANHO_CELULA - BOMBA_ALTURA) / 2


@dataclass
class ExplosaoState:
    id: int
    celulas: list[dict[str, Any]]  # {col, lin, tipo, dir}
    tempo: float = EXPLOSAO_DURACAO
    duracao: float = EXPLOSAO_DURACAO


@dataclass
class RastroState:
    id: int
    tipo: str  # "canhao" | "missil"
    celulas: list[list[int]]
    dx: int
    dy: int
    bloqueado_por_muro: bool = False
    celula_bloqueio: list[int] | None = None
    tempo: float = RASTRO_MISSIL_DURACAO
    duracao: float = RASTRO_MISSIL_DURACAO


@dataclass
class PickupState:
    col: int
    lin: int
    ativo: bool = True

    @property
    def x(self) -> float:
        tam = TAMANHO_CELULA // 2
        return self.col * TAMANHO_CELULA + (TAMANHO_CELULA - tam) / 2

    @property
    def y(self) -> float:
        tam = TAMANHO_CELULA // 2
        return self.lin * TAMANHO_CELULA + (TAMANHO_CELULA - tam) / 2


@dataclass
class CombatenteState:
    id: str
    nome: str
    apelido: str
    presidente: str
    pais: str
    slot_idx: int
    cor_tag: str
    eh_bot: bool
    x: float
    y: float
    velocidade: float
    vida: int = VIDA_INICIAL
    ativo: bool = True
    pontuacao: int = 0
    direcao: str = "baixo"
    movendo: bool = False
    # Arma
    bombas_ativas: int = 0
    tem_canhao: bool = False
    tempo_canhao: float = 0.0
    # Habilidades
    cd_habilidade: float = 0.0
    habilidade_roubada: str | None = None
    alvo_roubo_proximo: str | None = None
    tempo_jacare: float = 0.0
    cooldown_mordida: dict[str, float] = field(default_factory=dict)
    muros_criados: list[BlocoState] = field(default_factory=list)
    flash_dano: float = 0.0
    aviso_cd: float = 0.0
    # Input humano
    in_dx: int = 0
    in_dy: int = 0
    pending_bomb: bool = False
    pending_ability: bool = False
    # Estado interno da IA do bot
    bot_dx: int = 0
    bot_dy: int = 0
    bot_tempo_decisao: float = 1.0
    bot_tempo_bomba: float = 2.0
    bot_rota: list[Celula] = field(default_factory=list)
    bot_esperando: bool = False
    bot_tempo_replanejar: float = 0.0
    bot_delay_roubada: float = 0.0

    @property
    def celula(self) -> Celula:
        return celula_de_pos(self.x, self.y)

    @property
    def em_modo_jacare(self) -> bool:
        return self.tempo_jacare > 0

    @property
    def poder_roubavel(self) -> str | None:
        if self.presidente in ("trump", "putin", "bolsonaro"):
            return self.presidente
        if self.presidente == "lula":
            return self.habilidade_roubada
        return None

    @property
    def retangulo(self) -> tuple[float, float, float, float]:
        return (
            self.x - TAMANHO_COMBATENTE / 2,
            self.y - TAMANHO_COMBATENTE / 2,
            TAMANHO_COMBATENTE,
            TAMANHO_COMBATENTE,
        )


class MatchEngine:
    """Simulação autoritativa headless de uma partida de Bomb Royale Online."""

    def __init__(self, participantes: list[dict[str, Any]], mapa_id: str = "classico") -> None:
        self.mapa_id: str = mapa_id
        self.grade: list[str] = obter_grade_mapa(mapa_id)
        self.blocos: dict[Celula, BlocoState] = {}
        self.paredes: set[Celula] = set()
        self.combatentes: dict[str, CombatenteState] = {}
        self.ordem_combatentes: list[str] = []
        self.bombas: list[BombaState] = []
        self.explosoes: list[ExplosaoState] = []
        self.rastros: list[RastroState] = []
        self.pickup: PickupState | None = None
        self.tempo_respawn_canhao: float = CANHAO_RESPAWN
        self.contagem: float = DURACAO_CONTAGEM
        self.encerrada: bool = False
        self.vencedor_id: str | None = None
        self.mensagem_fim: str = ""
        self.tempo_partida: float = 0.0
        self._next_id: int = 1
        self._eventos_tick: list[dict[str, Any]] = []

        self._construir_mapa()
        self._criar_combatentes(participantes)
        self.pickup = PickupState(*CENTRO_MAPA)

    def _gerar_id(self) -> int:
        val = self._next_id
        self._next_id += 1
        return val

    def _emitir(self, evento: dict[str, Any]) -> None:
        self._eventos_tick.append(evento)

    def _popup(self, texto: str, x: float, y: float, cor: str = "#ffe060") -> None:
        self._emitir({"tipo": "popup", "texto": texto, "x": round(x, 1), "y": round(y, 1), "cor": cor})

    def _som(self, nome: str) -> None:
        self._emitir({"tipo": "sfx", "nome": nome})

    def _tremer(self, intensidade: float, duracao: float) -> None:
        self._emitir({"tipo": "shake", "intensidade": intensidade, "duracao": duracao})

    def _construir_mapa(self) -> None:
        for lin in range(LINHAS):
            for col in range(COLUNAS):
                ch = self.grade[lin][col]
                if ch == "#":
                    self.paredes.add((col, lin))
                    self.blocos[(col, lin)] = BlocoState(col, lin, destrutivel=False)
                elif ch == "B":
                    self.blocos[(col, lin)] = BlocoState(col, lin, destrutivel=True)

    def _criar_combatentes(self, participantes: list[dict[str, Any]]) -> None:
        cantos = list(SPAWNS)
        for idx, p in enumerate(participantes[:4]):
            col, lin = cantos[idx]
            x, y = centro_celula(col, lin)
            pres = str(p["presidente"])
            info = PRESIDENTES[pres]
            eh_bot = bool(p.get("eh_bot", False))
            apelido = str(p.get("apelido") or info["nome_curto"])
            cd_inicial = 0.0
            if eh_bot:
                cd_inicial = {"trump": 2.0, "putin": 4.5, "lula": 3.0, "bolsonaro": 3.5}.get(pres, 2.0)

            cid = str(p["id"])
            c = CombatenteState(
                id=cid,
                nome=apelido if not eh_bot else f"{info['nome_curto']} (BOT)",
                apelido=apelido,
                presidente=pres,
                pais=str(info["pais"]),
                slot_idx=idx,
                cor_tag=CORES_SLOTS[idx % len(CORES_SLOTS)],
                eh_bot=eh_bot,
                x=x,
                y=y,
                velocidade=VELOCIDADE_BOT if eh_bot else VELOCIDADE_JOGADOR,
                cd_habilidade=cd_inicial,
                bot_tempo_bomba=random.uniform(1.5, 3.8),
            )
            self.combatentes[cid] = c
            self.ordem_combatentes.append(cid)

    # --- Entrada humana --------------------------------------------------

    def definir_input(
        self,
        player_id: str,
        dx: int | None = None,
        dy: int | None = None,
        bomb: bool = False,
        ability: bool = False,
    ) -> None:
        c = self.combatentes.get(player_id)
        if c is None or not c.ativo or c.eh_bot:
            return
        if dx is not None:
            c.in_dx = -1 if dx < 0 else (1 if dx > 0 else 0)
        if dy is not None:
            c.in_dy = -1 if dy < 0 else (1 if dy > 0 else 0)
        if bomb and self.contagem <= 0:
            c.pending_bomb = True
        if ability and self.contagem <= 0:
            c.pending_ability = True

    def converter_para_bot(self, player_id: str) -> None:
        """Se um jogador desconectar no meio da partida, um bot assume seu lugar."""
        c = self.combatentes.get(player_id)
        if c is None or not c.ativo or c.eh_bot:
            return
        c.eh_bot = True
        c.velocidade = VELOCIDADE_BOT
        c.nome = f"{PRESIDENTES[c.presidente]['nome_curto']} (BOT)"
        c.in_dx = 0
        c.in_dy = 0

    # --- Consultas de grid / colisão -------------------------------------

    def eh_parede(self, col: int, lin: int) -> bool:
        if col < 0 or col >= COLUNAS or lin < 0 or lin >= LINHAS:
            return True
        return (col, lin) in self.paredes

    def celulas_bloqueadas(self) -> set[Celula]:
        bloq = {pos for pos, b in self.blocos.items() if b.ativo}
        for bomba in self.bombas:
            if bomba.ativo:
                bloq.add((bomba.col, bomba.lin))
        return bloq

    def celulas_destrutiveis(self) -> set[Celula]:
        return {pos for pos, b in self.blocos.items() if b.ativo and b.destrutivel}

    def celulas_de_alcance(
        self, col: int, lin: int, raio: int, destrutiveis: set[Celula] | None = None
    ) -> list[Celula]:
        if destrutiveis is None:
            destrutiveis = self.celulas_destrutiveis()
        res: list[Celula] = [(col, lin)]
        for dx, dy in DIRECOES:
            for i in range(1, raio + 1):
                alvo = (col + dx * i, lin + dy * i)
                if self.eh_parede(*alvo):
                    break
                res.append(alvo)
                if alvo in destrutiveis:
                    break
        return res

    def zona_de_perigo(self) -> set[Celula]:
        if not self.bombas:
            return set()
        dest = self.celulas_destrutiveis()
        perigo: set[Celula] = set()
        for b in self.bombas:
            if b.ativo:
                perigo.update(self.celulas_de_alcance(b.col, b.lin, b.raio, dest))
        return perigo

    def _colide_deslocado(self, c: CombatenteState, dx: float, dy: float) -> bool:
        rx, ry, rw, rh = c.retangulo
        bombas_sobrepostas = {
            b.id
            for b in self.bombas
            if b.ativo and rects_colidem(rx, ry, rw, rh, b.x, b.y, BOMBA_LARGURA, BOMBA_ALTURA)
        }
        nx, ny = rx + dx, ry + dy

        # Verifica apenas células ao redor do retângulo
        c0 = max(0, int(nx // TAMANHO_CELULA) - 1)
        c1 = min(COLUNAS - 1, int((nx + rw) // TAMANHO_CELULA) + 1)
        l0 = max(0, int(ny // TAMANHO_CELULA) - 1)
        l1 = min(LINHAS - 1, int((ny + rh) // TAMANHO_CELULA) + 1)
        for lin in range(l0, l1 + 1):
            for col in range(c0, c1 + 1):
                bloco = self.blocos.get((col, lin))
                if bloco is not None and bloco.ativo:
                    if rects_colidem(
                        nx, ny, rw, rh, col * TAMANHO_CELULA, lin * TAMANHO_CELULA, TAMANHO_CELULA, TAMANHO_CELULA
                    ):
                        return True

        for b in self.bombas:
            if not b.ativo or b.id in bombas_sobrepostas:
                continue
            if rects_colidem(nx, ny, rw, rh, b.x, b.y, BOMBA_LARGURA, BOMBA_ALTURA):
                return True
        return False

    def _tentar_mover(self, c: CombatenteState, dx: float, dy: float) -> bool:
        if dx == 0 and dy == 0:
            return False
        if self._colide_deslocado(c, dx, dy):
            return False
        c.x += dx
        c.y += dy
        return True

    def _deslizar_quina(self, c: CombatenteState, dir_x: int, dir_y: int, passo: float) -> bool:
        lat_x, lat_y = (0, 1) if dir_x != 0 else (1, 0)
        for dist in range(1, TOLERANCIA_QUINA + 1):
            for sentido in (-1, 1):
                ax = lat_x * sentido * dist
                ay = lat_y * sentido * dist
                if not self._colide_deslocado(c, ax + dir_x * passo, ay + dir_y * passo) and not self._colide_deslocado(c, ax, ay):
                    deslize = min(passo, dist) * sentido
                    return self._tentar_mover(c, lat_x * deslize, lat_y * deslize)
        return False

    def _atualizar_direcao(self, c: CombatenteState, dx: int, dy: int) -> None:
        if dx > 0:
            c.direcao = "direita"
        elif dx < 0:
            c.direcao = "esquerda"
        elif dy > 0:
            c.direcao = "baixo"
        elif dy < 0:
            c.direcao = "cima"

    def _mover_combatente(self, c: CombatenteState, dir_x: int, dir_y: int, dt: float) -> bool:
        self._atualizar_direcao(c, dir_x, dir_y)
        mult = MULT_VELOCIDADE_JACARE if c.em_modo_jacare else 1.0
        passo = c.velocidade * mult * dt
        mx = self._tentar_mover(c, dir_x * passo, 0)
        my = self._tentar_mover(c, 0, dir_y * passo)
        moveu = mx or my
        if not moveu and (dir_x != 0 or dir_y != 0):
            moveu = self._deslizar_quina(c, dir_x, dir_y, passo)
        c.movendo = moveu
        return moveu

    # --- Dano, Bombas, Explosões e Canhão --------------------------------

    def _aplicar_dano(self, alvo: CombatenteState, qtd: int, autor: CombatenteState | None, pts_hit: int = 50) -> None:
        if not alvo.ativo or qtd <= 0:
            return
        alvo.vida = max(0, alvo.vida - qtd)
        alvo.flash_dano = 0.35
        self._som("dano")
        if alvo.vida == 0:
            alvo.ativo = False
            alvo.movendo = False
            self._popup("ELIMINADO!", alvo.x, alvo.y - 30, "#ff5050")
        if autor is not None and autor is not alvo:
            autor.pontuacao += pts_hit
            if not alvo.ativo:
                autor.pontuacao += 100

    def _disparar_arma(self, c: CombatenteState) -> None:
        if not c.ativo:
            return
        if c.tem_canhao:
            self._disparar_canhao(c)
            return
        if c.bombas_ativas >= BOMBA_MUNICAO_MAX:
            return
        col, lin = c.celula
        if any(b.ativo and b.col == col and b.lin == lin for b in self.bombas):
            return
        bomba = BombaState(id=self._gerar_id(), dono_id=c.id, col=col, lin=lin)
        self.bombas.append(bomba)
        c.bombas_ativas += 1
        self._som("bomba")

    def _explodir_bomba(self, bomba: BombaState) -> None:
        if not bomba.ativo:
            return
        bomba.ativo = False
        autor = self.combatentes.get(bomba.dono_id)
        if autor is not None:
            autor.bombas_ativas = max(0, autor.bombas_ativas - 1)

        celulas_vis: list[dict[str, Any]] = [{"col": bomba.col, "lin": bomba.lin, "tipo": "centro", "dir": -1}]
        atingidas: set[Celula] = {(bomba.col, bomba.lin)}

        for dir_idx, (dx, dy) in enumerate(DIRECOES):
            for i in range(1, bomba.raio + 1):
                c_col, c_lin = bomba.col + dx * i, bomba.lin + dy * i
                if self.eh_parede(c_col, c_lin):
                    if i > 1:
                        celulas_vis[-1]["tipo"] = "ponta"
                    break
                atingidas.add((c_col, c_lin))
                bloco = self.blocos.get((c_col, c_lin))
                if bloco is not None and bloco.ativo and bloco.destrutivel:
                    celulas_vis.append({"col": c_col, "lin": c_lin, "tipo": "ponta", "dir": dir_idx})
                    break
                tipo = "ponta" if i == bomba.raio else "lado"
                celulas_vis.append({"col": c_col, "lin": c_lin, "tipo": tipo, "dir": dir_idx})

        self.explosoes.append(ExplosaoState(id=self._gerar_id(), celulas=celulas_vis))
        self._som("explosao")
        self._tremer(3.8, 0.15)

        # Aplicar efeitos em blocos, bombas (reação em cadeia) e combatentes
        for pos in atingidas:
            bloco = self.blocos.get(pos)
            if bloco is not None and bloco.ativo and bloco.destrutivel:
                bloco.ativo = False
                del self.blocos[pos]
                if autor is not None:
                    autor.pontuacao += 10

        for outra in list(self.bombas):
            if outra.ativo and (outra.col, outra.lin) in atingidas:
                self._explodir_bomba(outra)

        for combatente in self.combatentes.values():
            if combatente.ativo and combatente.celula in atingidas:
                self._aplicar_dano(combatente, 1, autor, pts_hit=50)

    def _disparar_canhao(self, c: CombatenteState) -> None:
        c.tem_canhao = False
        c.tempo_canhao = 0.0
        dx, dy = DIR_PARA_VETOR[c.direcao]
        col, lin = c.celula
        celulas: list[list[int]] = []

        while True:
            col += dx
            lin += dy
            if self.eh_parede(col, lin):
                break
            celulas.append([col, lin])
            parar = False
            bloco = self.blocos.get((col, lin))
            if bloco is not None and bloco.ativo and bloco.destrutivel:
                bloco.ativo = False
                del self.blocos[(col, lin)]
                c.pontuacao += 10
                parar = True
            for b in list(self.bombas):
                if b.ativo and b.col == col and b.lin == lin:
                    self._explodir_bomba(b)
            for alvo in self.combatentes.values():
                if alvo.ativo and alvo is not c and alvo.celula == (col, lin):
                    self._aplicar_dano(alvo, alvo.vida, c, pts_hit=50)
            if parar:
                break

        if celulas:
            self.rastros.append(
                RastroState(
                    id=self._gerar_id(),
                    tipo="canhao",
                    celulas=celulas,
                    dx=dx,
                    dy=dy,
                    tempo=RASTRO_CANHAO_DURACAO,
                    duracao=RASTRO_CANHAO_DURACAO,
                )
            )
            self._tremer(6.5, 0.24)
            self._som("canhao")

    # --- Poderes dos 4 Presidentes ---------------------------------------

    def _mostrar_aviso(self, c: CombatenteState, texto: str) -> None:
        if not c.eh_bot and c.aviso_cd <= 0:
            self._popup(texto, c.x, c.y - 30, "#ffc45c")
            self._som("bloqueado")
            c.aviso_cd = 0.55

    def _executar_muro_trump(self, c: CombatenteState, checar_bot: bool = False) -> bool:
        c.muros_criados = [m for m in c.muros_criados if m.ativo]
        if checar_bot and len(c.muros_criados) >= MAX_MUROS_BOT_TRUMP:
            return False

        dx, dy = DIR_PARA_VETOR[c.direcao]
        col, lin = c.celula
        ac, al = col + dx, lin + dy

        if self.eh_parede(ac, al) or (ac, al) in self.celulas_bloqueadas():
            return False
        if self.pickup is not None and self.pickup.ativo and (self.pickup.col, self.pickup.lin) == (ac, al):
            return False

        if checar_bot:
            livres = self._contar_alcancaveis(c.celula, self.celulas_bloqueadas() | {(ac, al)}, MIN_CELULAS_LIVRES_BOT_TRUMP)
            if livres < MIN_CELULAS_LIVRES_BOT_TRUMP:
                return False

        mx, my = ac * TAMANHO_CELULA, al * TAMANHO_CELULA
        # Bloqueia apenas se OUTRO combatente estiver ocupando/encostando na célula
        for outro in self.combatentes.values():
            if outro.ativo and outro is not c:
                rx, ry, rw, rh = outro.retangulo
                if outro.celula == (ac, al) or rects_colidem(mx, my, TAMANHO_CELULA, TAMANHO_CELULA, rx, ry, rw, rh):
                    return False

        # Se o próprio construtor estava na beirada andando, ajusta suavemente pra fora do muro
        rx, ry, rw, rh = c.retangulo
        if rects_colidem(mx, my, TAMANHO_CELULA, TAMANHO_CELULA, rx, ry, rw, rh):
            meia = TAMANHO_COMBATENTE / 2
            if dx > 0:
                c.x = min(c.x, mx - meia - 1)
            elif dx < 0:
                c.x = max(c.x, mx + TAMANHO_CELULA + meia + 1)
            elif dy > 0:
                c.y = min(c.y, my - meia - 1)
            elif dy < 0:
                c.y = max(c.y, my + TAMANHO_CELULA + meia + 1)

        muro = BlocoState(ac, al, destrutivel=True, estilo="muro_trump")
        self.blocos[(ac, al)] = muro
        c.muros_criados.append(muro)
        self._som("muro")
        cx, cy = centro_celula(ac, al)
        self._popup("MURO!", cx, cy - 12, "#84c4ff")
        return True

    def _executar_missil_putin(self, c: CombatenteState) -> bool:
        dx, dy = DIR_PARA_VETOR[c.direcao]
        col, lin = c.celula
        celulas: list[list[int]] = []
        bloqueado_muro = False
        celula_bloq: list[int] | None = None

        while True:
            col += dx
            lin += dy
            if self.eh_parede(col, lin):
                break

            bloco = self.blocos.get((col, lin))
            if bloco is not None and bloco.ativo and bloco.eh_muro_trump:
                # Muro do Trump barra o míssil (salva quem está atrás) e quebra no impacto!
                bloco.ativo = False
                del self.blocos[(col, lin)]
                c.pontuacao += 10
                bloqueado_muro = True
                celula_bloq = [col, lin]
                bx, by = centro_celula(col, lin)
                self._popup("MURO BARROU!", bx, by - 14, "#78dcff")
                self._som("bloqueado")
                break

            celulas.append([col, lin])
            parar = False
            if bloco is not None and bloco.ativo and bloco.destrutivel:
                bloco.ativo = False
                del self.blocos[(col, lin)]
                c.pontuacao += 10
                parar = True

            for b in list(self.bombas):
                if b.ativo and b.col == col and b.lin == lin:
                    self._explodir_bomba(b)

            for alvo in self.combatentes.values():
                if alvo.ativo and alvo is not c and alvo.celula == (col, lin):
                    self._aplicar_dano(alvo, DANO_MISSIL_PUTIN, c, pts_hit=80)
                    self._popup(f"-{DANO_MISSIL_PUTIN}!", alvo.x, alvo.y - 26, "#ff5848")

            if parar:
                break

        if not celulas and not bloqueado_muro:
            return False

        self.rastros.append(
            RastroState(
                id=self._gerar_id(),
                tipo="missil",
                celulas=celulas,
                dx=dx,
                dy=dy,
                bloqueado_por_muro=bloqueado_muro,
                celula_bloqueio=celula_bloq,
                tempo=RASTRO_MISSIL_DURACAO,
                duracao=RASTRO_MISSIL_DURACAO,
            )
        )
        self._tremer(6.0, 0.22)
        self._som("missil")
        self._popup("MÍSSIL!", c.x, c.y - 30, "#ff6c56")
        return True

    def _executar_modo_jacare(self, c: CombatenteState) -> bool:
        c.tempo_jacare = DURACAO_JACARE
        c.cooldown_mordida.clear()
        self._som("jacare")
        self._popup("MODO JACARÉ!", c.x, c.y - 32, "#6ae87a")
        return True

    def _encontrar_alvo_roubo(self, c: CombatenteState) -> tuple[CombatenteState, str] | None:
        c0, l0 = c.celula
        melhor: tuple[float, CombatenteState, str] | None = None
        for outro in self.combatentes.values():
            if not outro.ativo or outro is c:
                continue
            poder = outro.poder_roubavel
            if poder not in ("trump", "putin", "bolsonaro"):
                continue
            c1, l1 = outro.celula
            dist = math.hypot(c1 - c0, l1 - l0)
            if dist <= ALCANCE_ROUBO_LULA and (melhor is None or dist < melhor[0]):
                melhor = (dist, outro, poder)
        return (melhor[1], melhor[2]) if melhor is not None else None

    def _usar_habilidade(self, c: CombatenteState) -> None:
        if not c.ativo or c.cd_habilidade > 0:
            return

        if c.presidente == "trump":
            if self._executar_muro_trump(c, checar_bot=c.eh_bot):
                c.cd_habilidade = COOLDOWN_TRUMP
            else:
                self._mostrar_aviso(c, "SEM ESPAÇO!")
        elif c.presidente == "putin":
            if self._executar_missil_putin(c):
                c.cd_habilidade = COOLDOWN_PUTIN
            else:
                self._mostrar_aviso(c, "PAREDE NA FRENTE!")
        elif c.presidente == "bolsonaro":
            if self._executar_modo_jacare(c):
                c.cd_habilidade = COOLDOWN_BOLSONARO
        elif c.presidente == "lula":
            if c.habilidade_roubada is None:
                achado = self._encontrar_alvo_roubo(c)
                if achado is None:
                    self._mostrar_aviso(c, "CHEGA MAIS PERTO!")
                    return
                _, poder = achado
                c.habilidade_roubada = poder
                c.bot_delay_roubada = 0.9
                self._som("roubar")
                self._popup(f"ROUBOU: {PRESIDENTES[poder]['poder']}!", c.x, c.y - 32, "#ffd642")
                return

            poder = c.habilidade_roubada
            usou = False
            if poder == "trump":
                usou = self._executar_muro_trump(c, checar_bot=c.eh_bot)
                if not usou:
                    self._mostrar_aviso(c, "SEM ESPAÇO!")
            elif poder == "putin":
                usou = self._executar_missil_putin(c)
                if not usou:
                    self._mostrar_aviso(c, "PAREDE NA FRENTE!")
            elif poder == "bolsonaro":
                usou = self._executar_modo_jacare(c)
            if usou:
                c.habilidade_roubada = None
                c.cd_habilidade = COOLDOWN_LULA

    # --- Navegação BFS & IA dos Bots -------------------------------------

    def _alcancaveis(
        self, origem: Celula, bloqueadas: set[Celula], proibidas: set[Celula], max_passos: int
    ) -> tuple[list[tuple[Celula, int]], dict[Celula, Celula | None]]:
        anteriores: dict[Celula, Celula | None] = {origem: None}
        ordem: list[tuple[Celula, int]] = [(origem, 0)]
        fila: deque[tuple[Celula, int]] = deque([(origem, 0)])
        while fila:
            (col, lin), passos = fila.popleft()
            if passos >= max_passos:
                continue
            for dx, dy in DIRECOES:
                viz = (col + dx, lin + dy)
                if viz in anteriores or self.eh_parede(*viz) or viz in bloqueadas or viz in proibidas:
                    continue
                anteriores[viz] = (col, lin)
                ordem.append((viz, passos + 1))
                fila.append((viz, passos + 1))
        return ordem, anteriores

    def _contar_alcancaveis(self, origem: Celula, bloqueadas: set[Celula], limite: int) -> int:
        visitadas: set[Celula] = {origem}
        fila: deque[Celula] = deque([origem])
        while fila and len(visitadas) < limite:
            col, lin = fila.popleft()
            for dx, dy in DIRECOES:
                viz = (col + dx, lin + dy)
                if viz not in visitadas and not self.eh_parede(*viz) and viz not in bloqueadas:
                    visitadas.add(viz)
                    fila.append(viz)
        return len(visitadas)

    def _caminho_ate(self, destino: Celula, anteriores: dict[Celula, Celula | None]) -> list[Celula]:
        cam: list[Celula] = []
        atual: Celula | None = destino
        while atual is not None:
            cam.append(atual)
            atual = anteriores[atual]
        cam.reverse()
        return cam[1:]

    def _caminho_ate_seguranca(
        self, origem: Celula, bloqueadas: set[Celula], perigo: set[Celula], max_passos: int
    ) -> list[Celula] | None:
        if origem not in perigo:
            return []
        anteriores: dict[Celula, Celula | None] = {origem: None}
        fila: deque[tuple[Celula, int]] = deque([(origem, 0)])
        while fila:
            (col, lin), passos = fila.popleft()
            if passos >= max_passos:
                continue
            for dx, dy in DIRECOES:
                viz = (col + dx, lin + dy)
                if viz in anteriores or self.eh_parede(*viz) or viz in bloqueadas:
                    continue
                anteriores[viz] = (col, lin)
                if viz not in perigo:
                    return self._caminho_ate(viz, anteriores)
                fila.append((viz, passos + 1))
        return None

    def _direcao_para_rival_em_linha(self, c: CombatenteState, atravessar_muro_trump: bool = False) -> tuple[int, int] | None:
        col0, lin0 = c.celula
        rivais = {o.celula for o in self.combatentes.values() if o.ativo and o is not c}
        if not rivais:
            return None
        for dx, dy in DIRECOES:
            col, lin = col0, lin0
            while True:
                col += dx
                lin += dy
                if self.eh_parede(col, lin):
                    break
                if (col, lin) in rivais:
                    return (dx, dy)
                bloco = self.blocos.get((col, lin))
                if bloco is not None and bloco.ativo:
                    if bloco.eh_muro_trump and atravessar_muro_trump:
                        continue
                    break
        return None

    def _tem_rival_perto(self, c: CombatenteState, dist_max: float = 6.5) -> bool:
        c0, l0 = c.celula
        for outro in self.combatentes.values():
            if outro.ativo and outro is not c:
                c1, l1 = outro.celula
                if math.hypot(c1 - c0, l1 - l0) <= dist_max:
                    return True
        return False

    def _atualizar_bot(self, c: CombatenteState, dt: float) -> None:
        c.bot_tempo_bomba = max(0.0, c.bot_tempo_bomba - dt)
        c.bot_delay_roubada = max(0.0, c.bot_delay_roubada - dt)

        # Habilidade específica de cada presidente bot
        if c.cd_habilidade <= 0:
            if c.presidente == "putin":
                d_alvo = self._direcao_para_rival_em_linha(c, atravessar_muro_trump=True)
                if d_alvo is not None:
                    self._atualizar_direcao(c, *d_alvo)
                    self._usar_habilidade(c)
            elif c.presidente == "bolsonaro" and not c.em_modo_jacare:
                if self._tem_rival_perto(c, 6.5):
                    self._usar_habilidade(c)
            elif c.presidente == "lula":
                if c.habilidade_roubada is None:
                    if self._encontrar_alvo_roubo(c) is not None:
                        self._usar_habilidade(c)
                elif c.bot_delay_roubada <= 0:
                    if c.habilidade_roubada == "putin":
                        d_alvo = self._direcao_para_rival_em_linha(c, atravessar_muro_trump=True)
                        if d_alvo is not None:
                            self._atualizar_direcao(c, *d_alvo)
                            self._usar_habilidade(c)
                    elif c.habilidade_roubada == "bolsonaro":
                        if self._tem_rival_perto(c, 6.5):
                            self._usar_habilidade(c)
                    elif c.habilidade_roubada == "trump":
                        self._usar_habilidade(c)

        # Disparar canhão se tiver coletado
        if c.tem_canhao:
            d_alvo = self._direcao_para_rival_em_linha(c, atravessar_muro_trump=False)
            if d_alvo is not None:
                self._atualizar_direcao(c, *d_alvo)
                self._disparar_arma(c)

        perigo = self.zona_de_perigo()
        bloqueadas = self.celulas_bloqueadas()
        fugindo = c.celula in perigo

        if fugindo:
            c.bot_rota = []
            c.bot_esperando = False
            c.bot_tempo_replanejar = 0.0
            cam = self._caminho_ate_seguranca(c.celula, bloqueadas, perigo, max_passos=12)
            if cam:
                c.bot_dx = cam[0][0] - c.celula[0]
                c.bot_dy = cam[0][1] - c.celula[1]
            else:
                c.bot_dx, c.bot_dy = random.choice(DIRECOES)
        elif c.em_modo_jacare and self._perseguir_rival_jacare(c, bloqueadas, perigo):
            self._evitar_perigo_bot(c, bloqueadas, perigo)
        else:
            c.bot_tempo_decisao += dt
            if c.bot_tempo_decisao >= 1.0:
                c.bot_dx, c.bot_dy = random.choice(DIRECOES)
                c.bot_tempo_decisao = 0.0
                if c.presidente == "trump" and c.cd_habilidade <= 0 and random.random() < 0.55:
                    self._atualizar_direcao(c, c.bot_dx, c.bot_dy)
                    self._usar_habilidade(c)

            self._seguir_rota_ataque_bot(c, dt, bloqueadas, perigo)
            self._evitar_perigo_bot(c, bloqueadas, perigo)
            self._tentar_soltar_bomba_bot(c, bloqueadas, perigo)

        moveu = self._mover_combatente(c, c.bot_dx, c.bot_dy, dt)
        if not fugindo and not c.bot_esperando and not moveu:
            c.bot_rota = []
            c.bot_tempo_replanejar = 0.0
            c.bot_dx, c.bot_dy = random.choice(DIRECOES)
            self._evitar_perigo_bot(c, bloqueadas, perigo)

    def _evitar_perigo_bot(self, c: CombatenteState, bloqueadas: set[Celula], perigo: set[Celula]) -> None:
        if (c.bot_dx, c.bot_dy) == (0, 0):
            return
        viz = (c.celula[0] + c.bot_dx, c.celula[1] + c.bot_dy)
        if viz not in perigo:
            return
        seguras = [
            d
            for d in DIRECOES
            if (c.celula[0] + d[0], c.celula[1] + d[1]) not in perigo
            and (c.celula[0] + d[0], c.celula[1] + d[1]) not in bloqueadas
            and not self.eh_parede(c.celula[0] + d[0], c.celula[1] + d[1])
        ]
        c.bot_dx, c.bot_dy = random.choice(seguras) if seguras else (0, 0)

    def _perseguir_rival_jacare(self, c: CombatenteState, bloqueadas: set[Celula], perigo: set[Celula]) -> bool:
        rivais = {o.celula for o in self.combatentes.values() if o.ativo and o is not c}
        if not rivais:
            return False
        ordem, anteriores = self._alcancaveis(c.celula, bloqueadas, perigo, max_passos=16)
        melhor: Celula | None = None
        melhor_dist = 999
        for cel, _ in ordem:
            if cel in rivais:
                melhor = cel
                break
            d = min(abs(cel[0] - r[0]) + abs(cel[1] - r[1]) for r in rivais)
            if d < melhor_dist:
                melhor_dist = d
                melhor = cel
        if melhor is None or melhor == c.celula:
            return False
        cam = self._caminho_ate(melhor, anteriores)
        if not cam:
            return False
        c.bot_dx = cam[0][0] - c.celula[0]
        c.bot_dy = cam[0][1] - c.celula[1]
        return True

    def _avaliar_ponto_bomba(
        self, cel: Celula, dest: set[Celula], rivais: set[Celula], bloq: set[Celula], perigo: set[Celula]
    ) -> str | None:
        alc = self.celulas_de_alcance(*cel, BOMBA_RAIO, dest)
        if any(a in rivais for a in alc):
            alvo = "rival"
        elif any(a in dest for a in alc if a != cel):
            alvo = "bloco"
        else:
            return None
        rota = self._caminho_ate_seguranca(cel, bloq, perigo | set(alc), max_passos=4)
        return alvo if rota is not None else None

    def _seguir_rota_ataque_bot(
        self, c: CombatenteState, dt: float, bloq: set[Celula], perigo: set[Celula]
    ) -> None:
        if c.tem_canhao or c.bombas_ativas >= BOMBA_MUNICAO_MAX:
            c.bot_rota = []
            c.bot_esperando = False
            return
        c.bot_tempo_replanejar -= dt
        rota_invalida = bool(c.bot_rota) and (c.bot_rota[0] in perigo or c.bot_rota[0] in bloq)
        if c.bot_tempo_replanejar <= 0 or rota_invalida:
            dest = self.celulas_destrutiveis()
            rivais = {o.celula for o in self.combatentes.values() if o.ativo and o is not c}
            ordem, anteriores = self._alcancaveis(c.celula, bloq, perigo, max_passos=14)
            melhor: Celula | None = None
            melhor_pts = 999
            for cel, passos in ordem:
                if melhor is not None and passos - 4 >= melhor_pts:
                    break
                alvo = self._avaliar_ponto_bomba(cel, dest, rivais, bloq, perigo)
                if alvo is None:
                    continue
                pts = passos - (4 if alvo == "rival" else 0)
                if melhor is None or pts < melhor_pts:
                    melhor, melhor_pts = cel, pts
            if melhor is None:
                c.bot_rota = []
                c.bot_esperando = False
            else:
                c.bot_rota = self._caminho_ate(melhor, anteriores)
                c.bot_esperando = not c.bot_rota
            c.bot_tempo_replanejar = 0.6

        tol = max(4.0, 1.6 * c.velocidade * dt)
        while c.bot_rota:
            cx, cy = centro_celula(*c.bot_rota[0])
            dx, dy = cx - c.x, cy - c.y
            if abs(dx) > tol or abs(dy) > tol:
                if abs(dx) >= abs(dy):
                    c.bot_dx, c.bot_dy = (1 if dx > 0 else -1), 0
                else:
                    c.bot_dx, c.bot_dy = 0, (1 if dy > 0 else -1)
                return
            c.bot_rota.pop(0)
            c.bot_esperando = not c.bot_rota
        if c.bot_esperando:
            c.bot_dx, c.bot_dy = 0, 0

    def _tentar_soltar_bomba_bot(
        self, c: CombatenteState, bloq: set[Celula], perigo: set[Celula]
    ) -> None:
        if c.bot_tempo_bomba > 0 or c.tem_canhao or c.bombas_ativas >= BOMBA_MUNICAO_MAX:
            return
        dest = self.celulas_destrutiveis()
        rivais = {o.celula for o in self.combatentes.values() if o.ativo and o is not c}
        if self._avaliar_ponto_bomba(c.celula, dest, rivais, bloq, perigo) is None:
            return
        self._disparar_arma(c)
        c.bot_tempo_bomba = random.uniform(1.5, 4.0)

    # --- Loop de simulação (step) ----------------------------------------

    def atualizar(self, dt: float) -> list[dict[str, Any]]:
        self._eventos_tick = []
        if self.encerrada:
            return self._eventos_tick

        if self.contagem > 0:
            self.contagem = max(0.0, self.contagem - dt)
            return self._eventos_tick

        self.tempo_partida += dt

        # 1. Atualizar combatentes
        for cid in self.ordem_combatentes:
            c = self.combatentes[cid]
            if not c.ativo:
                continue
            c.cd_habilidade = max(0.0, c.cd_habilidade - dt)
            c.flash_dano = max(0.0, c.flash_dano - dt)
            c.aviso_cd = max(0.0, c.aviso_cd - dt)
            if c.tem_canhao:
                c.tempo_canhao = max(0.0, c.tempo_canhao - dt)
                if c.tempo_canhao <= 0:
                    c.tem_canhao = False

            for k in list(c.cooldown_mordida):
                rest = c.cooldown_mordida[k] - dt
                if rest <= 0:
                    del c.cooldown_mordida[k]
                else:
                    c.cooldown_mordida[k] = rest

            if c.tempo_jacare > 0:
                c.tempo_jacare = max(0.0, c.tempo_jacare - dt)

            if c.presidente == "lula" and c.cd_habilidade <= 0 and c.habilidade_roubada is None:
                achado = self._encontrar_alvo_roubo(c)
                c.alvo_roubo_proximo = achado[1] if achado is not None else None
            else:
                c.alvo_roubo_proximo = None

            if c.eh_bot:
                self._atualizar_bot(c, dt)
            else:
                self._atualizar_direcao(c, c.in_dx, c.in_dy)
                if c.pending_bomb:
                    c.pending_bomb = False
                    self._disparar_arma(c)
                if c.pending_ability:
                    c.pending_ability = False
                    self._usar_habilidade(c)
                self._mover_combatente(c, c.in_dx, c.in_dy, dt)

            # Mordida do Modo Jacaré
            if c.ativo and c.em_modo_jacare:
                rx, ry, rw, rh = c.retangulo
                for outro in self.combatentes.values():
                    if not outro.ativo or outro is c or outro.id in c.cooldown_mordida:
                        continue
                    ox, oy, ow, oh = outro.retangulo
                    if rects_colidem(rx, ry, rw, rh, ox, oy, ow, oh):
                        c.cooldown_mordida[outro.id] = COOLDOWN_MORDIDA_JACARE
                        self._aplicar_dano(outro, 1, c, pts_hit=50)
                        self._som("mordida")
                        self._tremer(4.0, 0.14)
                        self._popup("NHAC! -1", outro.x, outro.y - 28, "#7cf570")

        # 2. Pickup do Canhão Direcional
        if self.pickup is not None and self.pickup.ativo:
            tam = TAMANHO_CELULA // 2
            px, py = self.pickup.x, self.pickup.y
            for c in self.combatentes.values():
                if not c.ativo:
                    continue
                rx, ry, rw, rh = c.retangulo
                if rects_colidem(px, py, tam, tam, rx, ry, rw, rh):
                    c.tem_canhao = True
                    c.tempo_canhao = CANHAO_DURACAO
                    self.pickup.ativo = False
                    self.pickup = None
                    self._som("coletar")
                    self._popup("CANHÃO!", c.x, c.y - 30, "#5ce4ff")
                    break
        else:
            canhao_em_mao = any(c.ativo and c.tem_canhao for c in self.combatentes.values())
            if canhao_em_mao:
                self.tempo_respawn_canhao = CANHAO_RESPAWN
            else:
                self.tempo_respawn_canhao -= dt
                if self.tempo_respawn_canhao <= 0:
                    bloq = self.celulas_bloqueadas()
                    ocup = {c.celula for c in self.combatentes.values() if c.ativo}
                    livres = [
                        (col, lin)
                        for lin in range(LINHAS)
                        for col in range(COLUNAS)
                        if not self.eh_parede(col, lin) and (col, lin) not in bloq and (col, lin) not in ocup
                    ]
                    if livres:
                        self.pickup = PickupState(*random.choice(livres))
                    self.tempo_respawn_canhao = CANHAO_RESPAWN

        # 3. Atualizar bombas
        for bomba in list(self.bombas):
            if not bomba.ativo:
                continue
            bomba.delay -= dt
            if bomba.delay <= 0:
                self._explodir_bomba(bomba)
        self.bombas = [b for b in self.bombas if b.ativo]

        # 4. Atualizar explosões e rastros
        for exp in self.explosoes:
            exp.tempo -= dt
        self.explosoes = [e for e in self.explosoes if e.tempo > 0]

        for rastro in self.rastros:
            rastro.tempo -= dt
        self.rastros = [r for r in self.rastros if r.tempo > 0]

        # 5. Checar fim de partida
        self._verificar_fim()
        return self._eventos_tick

    def _verificar_fim(self) -> None:
        vivos = [c for c in self.combatentes.values() if c.ativo]
        humanos_vivos = [c for c in vivos if not c.eh_bot]
        tem_humanos_na_partida = any(not c.eh_bot for c in self.combatentes.values())

        if len(vivos) == 0:
            self.encerrada = True
            self.vencedor_id = None
            self.mensagem_fim = "EMPATE EXPLOSIVO!"
            self._som("derrota")
        elif len(vivos) == 1:
            vencedor = vivos[0]
            self.encerrada = True
            self.vencedor_id = vencedor.id
            self.mensagem_fim = f"{vencedor.nome.upper()} VENCEU!"
            self._som("vitoria" if not vencedor.eh_bot else "derrota")
        elif tem_humanos_na_partida and len(humanos_vivos) == 0:
            self.encerrada = True
            self.vencedor_id = None
            self.mensagem_fim = "BOTS VENCERAM A CÚPULA!"
            self._som("derrota")

    def obter_ranking(self) -> list[dict[str, Any]]:
        ordenados = sorted(
            self.combatentes.values(),
            key=lambda c: (1 if c.ativo else 0, c.pontuacao),
            reverse=True,
        )
        return [
            {
                "id": c.id,
                "nome": c.nome,
                "presidente": c.presidente,
                "pais": c.pais,
                "pontos": c.pontuacao,
                "vivo": c.ativo,
                "eh_bot": c.eh_bot,
            }
            for c in ordenados
        ]

    def serializar(self, eventos: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {
            "tipo": "estado_jogo",
            "contagem": round(self.contagem, 2),
            "tempo": round(self.tempo_partida, 1),
            "encerrada": self.encerrada,
            "mensagem_fim": self.mensagem_fim,
            "vencedor_id": self.vencedor_id,
            "ranking": self.obter_ranking() if self.encerrada else None,
            "blocos": [
                [b.col, b.lin, 1 if b.destrutivel else 0, 1 if b.eh_muro_trump else 0]
                for b in self.blocos.values()
                if b.ativo
            ],
            "pickup": [self.pickup.col, self.pickup.lin] if (self.pickup and self.pickup.ativo) else None,
            "bombas": [
                {"id": b.id, "col": b.col, "lin": b.lin, "delay": round(b.delay, 2)}
                for b in self.bombas
                if b.ativo
            ],
            "explosoes": [
                {
                    "id": e.id,
                    "celulas": e.celulas,
                    "prog": round(max(0.0, e.tempo / e.duracao), 2),
                }
                for e in self.explosoes
            ],
            "rastros": [
                {
                    "id": r.id,
                    "tipo": r.tipo,
                    "celulas": r.celulas,
                    "dx": r.dx,
                    "dy": r.dy,
                    "bloq": r.bloqueado_por_muro,
                    "cbloq": r.celula_bloqueio,
                    "prog": round(max(0.0, r.tempo / r.duracao), 2),
                }
                for r in self.rastros
            ],
            "combatentes": [
                {
                    "id": c.id,
                    "nome": c.nome,
                    "apelido": c.apelido,
                    "pres": c.presidente,
                    "pais": c.pais,
                    "slot": c.slot_idx,
                    "cor": c.cor_tag,
                    "bot": c.eh_bot,
                    "x": round(c.x, 1),
                    "y": round(c.y, 1),
                    "vida": c.vida,
                    "ativo": c.ativo,
                    "pts": c.pontuacao,
                    "dir": c.direcao,
                    "mov": c.movendo,
                    "canhao": round(c.tempo_canhao, 1) if c.tem_canhao else 0,
                    "bombas_disp": max(0, BOMBA_MUNICAO_MAX - c.bombas_ativas),
                    "cd": round(c.cd_habilidade, 1),
                    "roubada": c.habilidade_roubada,
                    "alvo_roubo": c.alvo_roubo_proximo,
                    "jacare": round(c.tempo_jacare, 1),
                    "flash": c.flash_dano > 0,
                }
                for c in (self.combatentes[cid] for cid in self.ordem_combatentes)
            ],
            "eventos": eventos or [],
        }
