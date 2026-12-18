from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import ALTURA_TELA, LARGURA_TELA, ORDEM_PRESIDENTES, PRESIDENTES, TAMANHO_CELULA
from .lobby import RoomManager
from .maps import listar_mapas

RAIZ = Path(__file__).resolve().parent.parent
PASTA_STATIC = RAIZ / "static"

app = FastAPI(title="Bomb Royale Online — Cúpula das Bombas")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

gerenciador = RoomManager()


class CriarSalaPayload(BaseModel):
    publica: bool = True


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"ok": True, "salas_ativas": gerenciador.total_salas}


@app.get("/api/config")
async def config() -> dict[str, Any]:
    return {
        "largura": LARGURA_TELA,
        "altura": ALTURA_TELA,
        "celula": TAMANHO_CELULA,
        "ordem_presidentes": list(ORDEM_PRESIDENTES),
        "presidentes": PRESIDENTES,
        "mapas": listar_mapas(),
    }


@app.get("/api/salas")
async def listar_salas() -> dict[str, Any]:
    return {"salas": gerenciador.listar_salas_publicas()}


@app.post("/api/salas")
async def criar_sala(payload: CriarSalaPayload | None = None) -> dict[str, str]:
    publica = payload.publica if payload is not None else True
    sala = gerenciador.criar_sala(publica=publica)
    return {"codigo": sala.codigo}


@app.websocket("/ws/{codigo}")
async def ws_sala(websocket: WebSocket, codigo: str, apelido: str = Query(default="Jogador")) -> None:
    await websocket.accept()
    sala = gerenciador.obter_sala(codigo)
    if sala is None:
        await websocket.send_json(
            {"tipo": "erro", "mensagem": f"Sala '{codigo.upper()}' não encontrada."}
        )
        await websocket.close(code=4004)
        return

    jogador, erro = await sala.adicionar_jogador(websocket, apelido)
    if erro is not None or jogador is None:
        await websocket.send_json({"tipo": "erro", "mensagem": erro or "Não foi possível entrar."})
        await websocket.close(code=4003)
        return

    await sala.enviar(
        websocket,
        {
            "tipo": "boas_vindas",
            "player_id": jogador.id,
            "apelido": jogador.apelido,
            "codigo": sala.codigo,
            "presidentes": PRESIDENTES,
            "ordem_presidentes": list(ORDEM_PRESIDENTES),
            "mapas": listar_mapas(),
        },
    )
    await sala.broadcast_lobby()

    try:
        while True:
            dados = await websocket.receive_json()
            if not isinstance(dados, dict):
                continue
            acao = dados.get("tipo")

            if acao == "ping":
                await sala.enviar(websocket, {"tipo": "pong", "t": dados.get("t", 0)})

            elif acao == "escolher_presidente":
                pres = str(dados.get("presidente", ""))
                if sala.escolher_presidente(jogador.id, pres):
                    await sala.broadcast_lobby()

            elif acao == "toggle_bots":
                if sala.definir_bots(jogador.id, bool(dados.get("ativo", True))):
                    await sala.broadcast_lobby()

            elif acao == "toggle_publica":
                if sala.definir_publica(jogador.id, bool(dados.get("publica", True))):
                    await sala.broadcast_lobby()

            elif acao == "escolher_mapa":
                if sala.definir_mapa(jogador.id, str(dados.get("mapa_id", "classico"))):
                    await sala.broadcast_lobby()

            elif acao == "chat":
                texto = str(dados.get("texto", ""))
                if texto.strip():
                    sala._registrar_chat(jogador.apelido, texto)
                    await sala.broadcast_lobby()

            elif acao == "iniciar_partida":
                msg_erro = await sala.iniciar_partida(jogador.id)
                if msg_erro:
                    await sala.enviar(websocket, {"tipo": "aviso", "mensagem": msg_erro})

            elif acao == "voltar_lobby":
                await sala.voltar_ao_lobby(jogador.id)

            elif acao == "input":
                if sala.estado == "jogando" and sala.engine is not None:
                    dx = dados.get("dx")
                    dy = dados.get("dy")
                    sala.engine.definir_input(
                        jogador.id,
                        dx=int(dx) if dx is not None else None,
                        dy=int(dy) if dy is not None else None,
                        bomb=bool(dados.get("bomb", False)),
                        ability=bool(dados.get("ability", False)),
                    )
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        await sala.remover_jogador(jogador.id)
        gerenciador.limpar_se_vazia(sala.codigo)


app.mount("/static", StaticFiles(directory=str(PASTA_STATIC)), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(PASTA_STATIC / "index.html")
