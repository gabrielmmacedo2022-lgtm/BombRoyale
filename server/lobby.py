from __future__ import annotations

import asyncio
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket

from .config import ORDEM_PRESIDENTES, PRESIDENTES, TICK_RATE
from .engine import MatchEngine
from .maps import MAPAS

ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def sanitizar_apelido(bruto: str) -> str:
    limpo = " ".join(bruto.strip().split())[:16]
    return limpo if limpo else f"Jogador{random.randint(10, 99)}"


@dataclass
class PlayerConn:
    id: str
    apelido: str
    presidente: str
    ws: WebSocket
    entrou_em: float = field(default_factory=time.monotonic)


class Room:
    def __init__(self, codigo: str, publica: bool = True) -> None:
        self.codigo: str = codigo
        self.publica: bool = publica
        self.preencher_bots: bool = True
        self.mapa_id: str = "classico"
        self.estado: str = "lobby"  # "lobby" | "jogando"
        self.host_id: str | None = None
        self.jogadores: dict[str, PlayerConn] = {}
        self.chat: list[dict[str, str]] = []
        self.engine: MatchEngine | None = None
        self._loop_task: asyncio.Task[None] | None = None
        self.criada_em: float = time.monotonic()

    @property
    def vazia(self) -> bool:
        return len(self.jogadores) == 0

    def _presidentes_ocupados(self, ignorar_id: str | None = None) -> set[str]:
        return {
            p.presidente
            for pid, p in self.jogadores.items()
            if pid != ignorar_id
        }

    def _primeiro_presidente_livre(self) -> str | None:
        ocupados = self._presidentes_ocupados()
        for pres in ORDEM_PRESIDENTES:
            if pres not in ocupados:
                return pres
        return None

    async def adicionar_jogador(self, ws: WebSocket, apelido: str) -> tuple[PlayerConn | None, str | None]:
        if len(self.jogadores) >= 4:
            return None, "A sala já está cheia (4/4 jogadores)."
        if self.estado == "jogando":
            return None, "Essa sala já está em partida. Aguarde a próxima rodada!"

        pres = self._primeiro_presidente_livre()
        if pres is None:
            return None, "Sem vagas disponíveis na sala."

        pid = uuid.uuid4().hex[:8]
        jogador = PlayerConn(id=pid, apelido=sanitizar_apelido(apelido), presidente=pres, ws=ws)
        self.jogadores[pid] = jogador
        if self.host_id is None:
            self.host_id = pid

        self._registrar_chat("SISTEMA", f"{jogador.apelido} entrou na sala!")
        return jogador, None

    async def remover_jogador(self, player_id: str) -> None:
        jogador = self.jogadores.pop(player_id, None)
        if jogador is None:
            return

        if self.estado == "jogando" and self.engine is not None:
            self.engine.converter_para_bot(player_id)

        self._registrar_chat("SISTEMA", f"{jogador.apelido} saiu da sala.")

        if self.host_id == player_id:
            if self.jogadores:
                proximo = min(self.jogadores.values(), key=lambda p: p.entrou_em)
                self.host_id = proximo.id
                self._registrar_chat("SISTEMA", f"{proximo.apelido} agora é o dono da sala.")
            else:
                self.host_id = None

        if self.vazia:
            self._parar_loop()
            self.engine = None
            self.estado = "lobby"
        else:
            await self.broadcast_lobby()

    def _registrar_chat(self, autor: str, texto: str) -> None:
        msg = texto.strip()[:120]
        if not msg:
            return
        self.chat.append({"autor": autor, "texto": msg})
        if len(self.chat) > 25:
            self.chat = self.chat[-25:]

    def escolher_presidente(self, player_id: str, presidente: str) -> bool:
        if self.estado != "lobby" or presidente not in PRESIDENTES:
            return False
        jogador = self.jogadores.get(player_id)
        if jogador is None:
            return False
        if presidente in self._presidentes_ocupados(ignorar_id=player_id):
            return False
        jogador.presidente = presidente
        return True

    def definir_bots(self, player_id: str, ativo: bool) -> bool:
        if player_id != self.host_id or self.estado != "lobby":
            return False
        self.preencher_bots = bool(ativo)
        return True

    def definir_publica(self, player_id: str, publica: bool) -> bool:
        if player_id != self.host_id or self.estado != "lobby":
            return False
        self.publica = bool(publica)
        return True

    def definir_mapa(self, player_id: str, mapa_id: str) -> bool:
        if player_id != self.host_id or self.estado != "lobby" or mapa_id not in MAPAS:
            return False
        self.mapa_id = mapa_id
        return True

    def _montar_participantes(self) -> list[dict[str, Any]]:
        participantes: list[dict[str, Any]] = []
        usados: set[str] = set()
        ordenados = sorted(self.jogadores.values(), key=lambda p: p.entrou_em)
        for p in ordenados:
            participantes.append(
                {
                    "id": p.id,
                    "apelido": p.apelido,
                    "presidente": p.presidente,
                    "eh_bot": False,
                }
            )
            usados.add(p.presidente)

        if self.preencher_bots:
            for pres in ORDEM_PRESIDENTES:
                if pres not in usados and len(participantes) < 4:
                    participantes.append(
                        {
                            "id": f"bot_{pres}",
                            "apelido": str(PRESIDENTES[pres]["nome_curto"]),
                            "presidente": pres,
                            "eh_bot": True,
                        }
                    )
        return participantes

    async def iniciar_partida(self, player_id: str) -> str | None:
        if player_id != self.host_id:
            return "Apenas o dono da sala pode iniciar a partida."
        if self.estado == "jogando" and (self.engine is None or not self.engine.encerrada):
            return "A partida já está em andamento."

        participantes = self._montar_participantes()
        if len(participantes) < 2:
            return "Precisa de pelo menos 2 jogadores (ou ative 'Completar com Bots')."

        self._parar_loop()
        self.engine = MatchEngine(participantes, mapa_id=self.mapa_id)
        self.estado = "jogando"

        await self.broadcast(
            {
                "tipo": "partida_iniciada",
                "mapa_id": self.mapa_id,
                "estado": self.engine.serializar(),
            }
        )
        self._loop_task = asyncio.create_task(self._rodar_loop_partida())
        return None

    async def voltar_ao_lobby(self, player_id: str) -> bool:
        if player_id != self.host_id:
            return False
        self._parar_loop()
        self.engine = None
        self.estado = "lobby"
        await self.broadcast_lobby()
        return True

    def _parar_loop(self) -> None:
        if self._loop_task is not None and not self._loop_task.done():
            self._loop_task.cancel()
        self._loop_task = None

    async def _rodar_loop_partida(self) -> None:
        intervalo = 1.0 / TICK_RATE
        ultimo = time.monotonic()
        try:
            while self.estado == "jogando" and self.engine is not None and not self.vazia:
                agora = time.monotonic()
                dt = min(0.05, max(0.001, agora - ultimo))
                ultimo = agora

                eventos = self.engine.atualizar(dt)
                snapshot = self.engine.serializar(eventos=eventos)
                await self.broadcast(snapshot)

                if self.engine.encerrada:
                    break

                gasto = time.monotonic() - agora
                await asyncio.sleep(max(0.001, intervalo - gasto))
        except asyncio.CancelledError:
            pass

    def serializar_lobby(self) -> dict[str, Any]:
        ocupados: dict[str, PlayerConn] = {p.presidente: p for p in self.jogadores.values()}
        slots: list[dict[str, Any]] = []
        for pres in ORDEM_PRESIDENTES:
            jog = ocupados.get(pres)
            if jog is not None:
                slots.append(
                    {
                        "presidente": pres,
                        "tipo": "humano",
                        "player_id": jog.id,
                        "apelido": jog.apelido,
                        "eh_host": jog.id == self.host_id,
                    }
                )
            else:
                slots.append(
                    {
                        "presidente": pres,
                        "tipo": "bot" if self.preencher_bots else "vazio",
                        "player_id": None,
                        "apelido": f"{PRESIDENTES[pres]['nome_curto']} (BOT)" if self.preencher_bots else "Vaga aberta",
                        "eh_host": False,
                    }
                )

        return {
            "tipo": "estado_lobby",
            "codigo": self.codigo,
            "estado": self.estado,
            "host_id": self.host_id,
            "publica": self.publica,
            "preencher_bots": self.preencher_bots,
            "mapa_id": self.mapa_id,
            "total_humanos": len(self.jogadores),
            "slots": slots,
            "chat": self.chat[-20:],
        }

    def resumo_publico(self) -> dict[str, Any]:
        host = self.jogadores.get(self.host_id) if self.host_id else None
        return {
            "codigo": self.codigo,
            "host": host.apelido if host else "Anfitrião",
            "jogadores": len(self.jogadores),
            "max_jogadores": 4,
            "mapa": str(MAPAS[self.mapa_id]["nome"]),
            "bots": self.preencher_bots,
        }

    async def enviar(self, ws: WebSocket, payload: dict[str, Any]) -> None:
        try:
            await asyncio.wait_for(ws.send_json(payload), timeout=1.0)
        except Exception:
            pass

    async def broadcast(self, payload: dict[str, Any]) -> None:
        alvos = list(self.jogadores.values())
        if not alvos:
            return
        await asyncio.gather(*(self.enviar(p.ws, payload) for p in alvos), return_exceptions=True)

    async def broadcast_lobby(self) -> None:
        await self.broadcast(self.serializar_lobby())


class RoomManager:
    def __init__(self) -> None:
        self._salas: dict[str, Room] = {}

    def _gerar_codigo(self) -> str:
        for _ in range(100):
            codigo = "".join(random.choice(ALFABETO_CODIGO) for _ in range(4))
            if codigo not in self._salas:
                return codigo
        return uuid.uuid4().hex[:6].upper()

    def criar_sala(self, publica: bool = True) -> Room:
        codigo = self._gerar_codigo()
        sala = Room(codigo=codigo, publica=publica)
        self._salas[codigo] = sala
        return sala

    def obter_sala(self, codigo: str) -> Room | None:
        return self._salas.get(codigo.strip().upper())

    def limpar_se_vazia(self, codigo: str) -> None:
        sala = self._salas.get(codigo)
        if sala is not None and sala.vazia:
            sala._parar_loop()
            self._salas.pop(codigo, None)

    def listar_salas_publicas(self) -> list[dict[str, Any]]:
        res: list[dict[str, Any]] = []
        for sala in list(self._salas.values()):
            if sala.vazia and (time.monotonic() - sala.criada_em) > 30:
                self.limpar_se_vazia(sala.codigo)
                continue
            if sala.publica and sala.estado == "lobby" and 0 < len(sala.jogadores) < 4:
                res.append(sala.resumo_publico())
        return res

    @property
    def total_salas(self) -> int:
        return len(self._salas)
