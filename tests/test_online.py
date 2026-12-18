"""Testes automatizados do Bomb Royale Online (motor, HTTP/assets, lobby e multiplayer assíncrono)."""
from __future__ import annotations

import asyncio
import unittest
from typing import Any

import httpx

from server.config import (
    COOLDOWN_BOLSONARO,
    COOLDOWN_LULA,
    COOLDOWN_PUTIN,
    COOLDOWN_TRUMP,
    DANO_MISSIL_PUTIN,
    DURACAO_JACARE,
)
from server.engine import BlocoState, BombaState, MatchEngine, centro_celula, rects_colidem
from server.lobby import RoomManager
from server.main import app, gerenciador


class FakeWebSocket:
    """WebSocket assíncrono em memória para testar múltiplos clientes no mesmo event loop."""

    def __init__(self) -> None:
        self.enviados: list[dict[str, Any]] = []

    async def send_json(self, payload: dict[str, Any]) -> None:
        self.enviados.append(payload)


def engine_limpo(participantes: list[dict[str, object]]) -> MatchEngine:
    eng = MatchEngine(participantes, mapa_id="classico")
    eng.contagem = 0.0
    eng.pickup = None
    for pos in list(eng.blocos):
        if eng.blocos[pos].destrutivel:
            del eng.blocos[pos]
    return eng


class TestEnginePresidentesOnline(unittest.TestCase):
    def test_trump_muro_sem_limite_na_borda_e_quebra_com_bomba(self) -> None:
        eng = engine_limpo(
            [
                {"id": "p1", "apelido": "Gabi", "presidente": "trump", "eh_bot": False},
                {"id": "p2", "apelido": "BotP", "presidente": "putin", "eh_bot": True},
            ]
        )
        trump = eng.combatentes["p1"]
        cx, cy = centro_celula(2, 1)
        trump.x, trump.y = cx + 22, cy  # encostado na beirada direita da célula
        eng.definir_input("p1", dx=1, dy=0, ability=True)
        eng.atualizar(1 / 60)

        muro = eng.blocos.get((3, 1))
        self.assertIsNotNone(muro)
        assert muro is not None
        self.assertTrue(muro.eh_muro_trump)
        self.assertAlmostEqual(trump.cd_habilidade, COOLDOWN_TRUMP, places=1)
        rx, ry, rw, rh = trump.retangulo
        self.assertFalse(rects_colidem(rx, ry, rw, rh, 3 * 56, 1 * 56, 56, 56))

        # Quebra o muro com bomba
        eng.bombas.append(BombaState(id=999, dono_id="p1", col=4, lin=1, delay=0.05))
        for _ in range(10):
            eng.atualizar(1 / 60)
        self.assertNotIn((3, 1), eng.blocos)

        # Afasta o bot da linha 1 para testar >5 muros livres sem limite artificial
        eng.combatentes["p2"].x, eng.combatentes["p2"].y = centro_celula(13, 11)
        for col in (4, 6, 8, 10, 12, 2):
            lin = 3 if col == 2 else 1
            trump.x, trump.y = centro_celula(col, lin)
            trump.cd_habilidade = 0.0
            eng.definir_input("p1", dx=1, dy=0, ability=True)
            eng.atualizar(1 / 60)
        muros_ativos = [b for b in eng.blocos.values() if b.eh_muro_trump]
        self.assertEqual(len(muros_ativos), 6)

    def test_missil_putin_barra_e_quebra_muro_trump_protegendo_alvo(self) -> None:
        eng = engine_limpo(
            [
                {"id": "p1", "apelido": "PutinP", "presidente": "putin", "eh_bot": False},
                {"id": "p2", "apelido": "TrumpP", "presidente": "trump", "eh_bot": False},
            ]
        )
        putin = eng.combatentes["p1"]
        trump = eng.combatentes["p2"]
        putin.x, putin.y = centro_celula(1, 1)
        trump.x, trump.y = centro_celula(6, 1)
        eng.blocos[(4, 1)] = BlocoState(4, 1, destrutivel=True, estilo="muro_trump")

        eng.definir_input("p1", dx=1, dy=0, ability=True)
        eng.atualizar(1 / 60)

        self.assertAlmostEqual(putin.cd_habilidade, COOLDOWN_PUTIN, places=1)
        self.assertNotIn((4, 1), eng.blocos)  # muro quebrou no impacto
        self.assertEqual(trump.vida, 3)  # mas barrou e protegeu o Trump atrás!
        self.assertTrue(any(r.bloqueado_por_muro for r in eng.rastros))

    def test_missil_putin_tira_2_vidas_sem_muro(self) -> None:
        eng = engine_limpo(
            [
                {"id": "p1", "apelido": "PutinP", "presidente": "putin", "eh_bot": False},
                {"id": "p2", "apelido": "Alvo", "presidente": "bolsonaro", "eh_bot": False},
            ]
        )
        eng.combatentes["p1"].x, eng.combatentes["p1"].y = centro_celula(1, 1)
        eng.combatentes["p2"].x, eng.combatentes["p2"].y = centro_celula(5, 1)

        eng.definir_input("p1", dx=1, dy=0, ability=True)
        eng.atualizar(1 / 60)
        self.assertEqual(eng.combatentes["p2"].vida, 3 - DANO_MISSIL_PUTIN)

    def test_lula_rouba_sem_tirar_e_entra_em_cd_so_ao_usar(self) -> None:
        eng = engine_limpo(
            [
                {"id": "p1", "apelido": "LulaP", "presidente": "lula", "eh_bot": False},
                {"id": "p2", "apelido": "BolsoP", "presidente": "bolsonaro", "eh_bot": False},
            ]
        )
        lula = eng.combatentes["p1"]
        bolso = eng.combatentes["p2"]
        lula.x, lula.y = centro_celula(3, 1)
        bolso.x, bolso.y = centro_celula(5, 1)

        # Passo 1: rouba poder do Bolsonaro (sem tirar dele e sem gastar CD do Lula)
        eng.definir_input("p1", dx=0, dy=0, ability=True)
        eng.atualizar(1 / 60)
        self.assertEqual(lula.habilidade_roubada, "bolsonaro")
        self.assertEqual(lula.cd_habilidade, 0.0)
        self.assertEqual(bolso.cd_habilidade, 0.0)

        # Passo 2: usa o poder roubado -> vira Jacaré e entra em CD de 12s
        eng.definir_input("p1", dx=0, dy=0, ability=True)
        eng.atualizar(1 / 60)
        self.assertTrue(lula.em_modo_jacare)
        self.assertIsNone(lula.habilidade_roubada)
        self.assertAlmostEqual(lula.cd_habilidade, COOLDOWN_LULA, places=1)

    def test_bolsonaro_jacare_morde_1_vida_com_trava(self) -> None:
        eng = engine_limpo(
            [
                {"id": "p1", "apelido": "BolsoP", "presidente": "bolsonaro", "eh_bot": False},
                {"id": "p2", "apelido": "Alvo", "presidente": "putin", "eh_bot": False},
            ]
        )
        bolso = eng.combatentes["p1"]
        alvo = eng.combatentes["p2"]
        bolso.x, bolso.y = centro_celula(5, 1)
        alvo.x, alvo.y = centro_celula(5, 1)

        eng.definir_input("p1", dx=0, dy=0, ability=True)
        for _ in range(10):
            eng.atualizar(1 / 60)

        self.assertTrue(bolso.em_modo_jacare)
        self.assertAlmostEqual(bolso.cd_habilidade, COOLDOWN_BOLSONARO, places=0)
        self.assertEqual(alvo.vida, 2)  # mordeu 1 vida (não matou instantâneo)

        alvo.x, alvo.y = centro_celula(13, 11)
        for _ in range(int((DURACAO_JACARE + 0.2) * 60)):
            eng.atualizar(1 / 60)
        self.assertFalse(bolso.em_modo_jacare)

    def test_simulacao_completa_todos_os_mapas_e_assets_em_disco(self) -> None:
        from pathlib import Path
        from server.maps import listar_mapas
        from server.main import PASTA_STATIC

        esperados = [
            "index.html",
            "css/style.css",
            "js/sound.js",
            "js/renderer.js",
            "js/app.js",
            "assets/player_trump.png",
            "assets/player_putin.png",
            "assets/player_lula.png",
            "assets/player_bolsonaro.png",
            "assets/player_jacare.png",
            "assets/bomb.png",
            "assets/explosion.png",
            "assets/portrait_trump.jpg",
            "assets/portrait_putin.jpg",
            "assets/portrait_lula.jpg",
            "assets/portrait_bolsonaro.jpg",
            "assets/menu_background.jpg",
            "assets/background_grass.jpg",
        ]
        for rel in esperados:
            arq = Path(PASTA_STATIC) / rel
            self.assertTrue(arq.exists(), f"Arquivo ausente: {arq}")
            self.assertGreater(arq.stat().st_size, 200)

        for mapa in listar_mapas():
            eng = MatchEngine(
                [
                    {"id": "b1", "apelido": "Trump", "presidente": "trump", "eh_bot": True},
                    {"id": "b2", "apelido": "Putin", "presidente": "putin", "eh_bot": True},
                    {"id": "b3", "apelido": "Lula", "presidente": "lula", "eh_bot": True},
                    {"id": "b4", "apelido": "Bolsonaro", "presidente": "bolsonaro", "eh_bot": True},
                ],
                mapa_id=mapa["id"],
            )
            eng.contagem = 0.0
            for _ in range(180):
                ev = eng.atualizar(1 / 30)
                snap = eng.serializar(ev)
                self.assertEqual(snap["tipo"], "estado_jogo")
                if eng.encerrada:
                    break

    def test_regras_sincronas_de_sala_e_preenchimento_com_bots(self) -> None:
        from server.lobby import PlayerConn, RoomManager

        mgr = RoomManager()
        sala = mgr.criar_sala(publica=True)
        self.assertEqual(len(sala.codigo), 4)
        p1 = PlayerConn(id="p1", apelido="Gabriel", presidente="trump", ws=FakeWebSocket())  # type: ignore[arg-type]
        p2 = PlayerConn(id="p2", apelido="Lucas", presidente="putin", ws=FakeWebSocket())  # type: ignore[arg-type]
        sala.jogadores["p1"] = p1
        sala.jogadores["p2"] = p2
        sala.host_id = "p1"

        self.assertFalse(sala.escolher_presidente("p2", "trump"))  # ocupado por p1
        self.assertTrue(sala.escolher_presidente("p2", "bolsonaro"))  # livre
        self.assertTrue(sala.definir_mapa("p1", "aberta"))
        self.assertFalse(sala.definir_mapa("p2", "fortaleza"))  # só host

        part = sala._montar_participantes()
        self.assertEqual(len(part), 4)
        self.assertEqual(sum(1 for p in part if not p["eh_bot"]), 2)
        self.assertEqual(sum(1 for p in part if p["eh_bot"]), 2)
        self.assertEqual({p["presidente"] for p in part}, {"trump", "putin", "lula", "bolsonaro"})

        sala.definir_bots("p1", False)
        part_pvp = sala._montar_participantes()
        self.assertEqual(len(part_pvp), 2)
        self.assertTrue(all(not p["eh_bot"] for p in part_pvp))

        lobby_json = sala.serializar_lobby()
        self.assertEqual(lobby_json["total_humanos"], 2)
        self.assertEqual(len(lobby_json["slots"]), 4)


class TestHTTPAndStatic(unittest.IsolatedAsyncioTestCase):
    async def test_rotas_api_e_todos_os_assets_estaticos(self) -> None:
        gerenciador._salas.clear()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            r_home = await client.get("/")
            self.assertEqual(r_home.status_code, 200)
            self.assertIn("BOMB ROYALE", r_home.text)

            r_health = await client.get("/api/health")
            self.assertTrue(r_health.json()["ok"])

            cfg = (await client.get("/api/config")).json()
            self.assertEqual(cfg["ordem_presidentes"], ["trump", "putin", "lula", "bolsonaro"])
            self.assertEqual(len(cfg["mapas"]), 3)

            codigo = (await client.post("/api/salas", json={"publica": True})).json()["codigo"]
            self.assertEqual(len(codigo), 4)

            assets = [
                "/static/css/style.css",
                "/static/js/sound.js",
                "/static/js/renderer.js",
                "/static/js/app.js",
                "/static/assets/player_trump.png",
                "/static/assets/player_putin.png",
                "/static/assets/player_lula.png",
                "/static/assets/player_bolsonaro.png",
                "/static/assets/player_jacare.png",
                "/static/assets/bomb.png",
                "/static/assets/explosion.png",
                "/static/assets/portrait_trump.jpg",
                "/static/assets/portrait_putin.jpg",
                "/static/assets/portrait_lula.jpg",
                "/static/assets/portrait_bolsonaro.jpg",
                "/static/assets/menu_background.jpg",
                "/static/assets/background_grass.jpg",
            ]
            for url in assets:
                r = await client.get(url)
                self.assertEqual(r.status_code, 200, f"Asset falhou: {url}")
                self.assertGreater(len(r.content), 200)


class TestLobbyEMultiplayerAsync(unittest.IsolatedAsyncioTestCase):
    async def test_lobby_4_jogadores_rejeita_quinto_e_troca_host(self) -> None:
        mgr = RoomManager()
        sala = mgr.criar_sala(publica=True)
        ws_list = [FakeWebSocket() for _ in range(5)]

        p1, e1 = await sala.adicionar_jogador(ws_list[0], "Gabriel")  # type: ignore[arg-type]
        p2, e2 = await sala.adicionar_jogador(ws_list[1], "Lucas")  # type: ignore[arg-type]
        p3, e3 = await sala.adicionar_jogador(ws_list[2], "Matheus")  # type: ignore[arg-type]
        p4, e4 = await sala.adicionar_jogador(ws_list[3], "Gustavo")  # type: ignore[arg-type]
        p5, e5 = await sala.adicionar_jogador(ws_list[4], "Extra")  # type: ignore[arg-type]

        self.assertIsNone(e1)
        self.assertIsNone(e2)
        self.assertIsNone(e3)
        self.assertIsNone(e4)
        self.assertIsNone(p5)
        self.assertIsNotNone(e5)
        self.assertIn("cheia", (e5 or "").lower())
        assert p1 and p2 and p3 and p4

        # Todos ganharam presidentes distintos automaticamente
        self.assertEqual(
            {p1.presidente, p2.presidente, p3.presidente, p4.presidente},
            {"trump", "putin", "lula", "bolsonaro"},
        )

        # Não permite roubar presidente já ocupado por outro humano
        self.assertFalse(sala.escolher_presidente(p2.id, p1.presidente))

        # Ao sair o host, o próximo jogador assume como host
        await sala.remover_jogador(p1.id)
        self.assertEqual(sala.host_id, p2.id)

    async def test_partida_2_humanos_com_bots_loop_real_desconexao_e_voltar_lobby(self) -> None:
        mgr = RoomManager()
        sala = mgr.criar_sala(publica=True)
        ws1, ws2 = FakeWebSocket(), FakeWebSocket()
        p1, _ = await sala.adicionar_jogador(ws1, "Gabriel")  # type: ignore[arg-type]
        p2, _ = await sala.adicionar_jogador(ws2, "Amigo")  # type: ignore[arg-type]
        assert p1 and p2

        # Jogador 2 troca para Bolsonaro (livre)
        self.assertTrue(sala.escolher_presidente(p2.id, "bolsonaro"))
        # Apenas host pode mudar mapa e bots
        self.assertFalse(sala.definir_mapa(p2.id, "aberta"))
        self.assertTrue(sala.definir_mapa(p1.id, "aberta"))

        # Inicia partida -> 2 humanos + 2 bots completando os 4 presidentes!
        erro = await sala.iniciar_partida(p1.id)
        self.assertIsNone(erro)
        self.assertEqual(sala.estado, "jogando")
        assert sala.engine is not None
        self.assertEqual(len(sala.engine.combatentes), 4)
        self.assertEqual(sum(1 for c in sala.engine.combatentes.values() if not c.eh_bot), 2)
        self.assertEqual(sum(1 for c in sala.engine.combatentes.values() if c.eh_bot), 2)
        self.assertEqual(
            {c.presidente for c in sala.engine.combatentes.values()},
            {"trump", "putin", "lula", "bolsonaro"},
        )

        # Deixa o loop real rodar alguns ticks e verifica broadcasts recebidos por ambos
        await asyncio.sleep(0.12)
        self.assertTrue(any(m["tipo"] == "partida_iniciada" for m in ws1.enviados))
        self.assertTrue(any(m["tipo"] == "estado_jogo" for m in ws1.enviados))
        self.assertTrue(any(m["tipo"] == "estado_jogo" for m in ws2.enviados))

        # Se jogador 2 desconectar durante a partida, vira bot em vez de quebrar a partida
        await sala.remover_jogador(p2.id)
        self.assertTrue(sala.engine.combatentes[p2.id].eh_bot)

        # Host volta ao lobby e limpa o loop
        self.assertTrue(await sala.voltar_ao_lobby(p1.id))
        self.assertEqual(sala.estado, "lobby")
        self.assertIsNone(sala.engine)

    async def test_pvp_sem_bots_exige_pelo_menos_2_jogadores(self) -> None:
        mgr = RoomManager()
        sala = mgr.criar_sala(publica=False)
        ws1, ws2 = FakeWebSocket(), FakeWebSocket()
        p1, _ = await sala.adicionar_jogador(ws1, "Solo")  # type: ignore[arg-type]
        assert p1
        sala.definir_bots(p1.id, False)

        # 1 jogador sem bots -> recusa iniciar
        erro = await sala.iniciar_partida(p1.id)
        self.assertIsNotNone(erro)

        # Entra o 2º jogador -> inicia 1x1 puro sem bots!
        p2, _ = await sala.adicionar_jogador(ws2, "Rival")  # type: ignore[arg-type]
        assert p2
        erro2 = await sala.iniciar_partida(p1.id)
        self.assertIsNone(erro2)
        assert sala.engine is not None
        self.assertEqual(len(sala.engine.combatentes), 2)
        self.assertTrue(all(not c.eh_bot for c in sala.engine.combatentes.values()))
        await sala.voltar_ao_lobby(p1.id)


if __name__ == "__main__":
    unittest.main()
