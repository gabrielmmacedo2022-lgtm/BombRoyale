from __future__ import annotations

COLUNAS = 15
LINHAS = 13
TAMANHO_CELULA = 56
LARGURA_TELA = COLUNAS * TAMANHO_CELULA
ALTURA_TELA = LINHAS * TAMANHO_CELULA

TAMANHO_COMBATENTE = 36
TOLERANCIA_QUINA = TAMANHO_COMBATENTE // 2
VELOCIDADE_JOGADOR = 180.0
VELOCIDADE_BOT = 128.0
VIDA_INICIAL = 3

BOMBA_LARGURA = 36
BOMBA_ALTURA = 36
BOMBA_DELAY = 3.0
BOMBA_RAIO = 2
BOMBA_MUNICAO_MAX = 3
EXPLOSAO_DURACAO = 0.42

CANHAO_DURACAO = 70.0
CANHAO_RESPAWN = 10.0
RASTRO_CANHAO_DURACAO = 0.34
RASTRO_MISSIL_DURACAO = 0.38

# Balanceamento dos 4 Presidentes
COOLDOWN_TRUMP = 8.0
MAX_MUROS_BOT_TRUMP = 5
MIN_CELULAS_LIVRES_BOT_TRUMP = 10
COOLDOWN_PUTIN = 20.0
DANO_MISSIL_PUTIN = 2
COOLDOWN_LULA = 12.0
ALCANCE_ROUBO_LULA = 6.5
COOLDOWN_BOLSONARO = 18.0
DURACAO_JACARE = 5.0
MULT_VELOCIDADE_JACARE = 1.4
COOLDOWN_MORDIDA_JACARE = 1.2

DURACAO_CONTAGEM = 2.4
TICK_RATE = 30.0
BROADCAST_RATE = 30.0

SPAWNS: list[tuple[int, int]] = [
    (1, 1),
    (13, 1),
    (1, 11),
    (13, 11),
]
CENTRO_MAPA: tuple[int, int] = (7, 6)

ORDEM_PRESIDENTES: tuple[str, ...] = ("trump", "putin", "lula", "bolsonaro")

PRESIDENTES: dict[str, dict[str, str | float]] = {
    "trump": {
        "id": "trump",
        "nome": "Donald Trump",
        "nome_curto": "Trump",
        "pais": "EUA",
        "poder": "MURO",
        "cooldown": COOLDOWN_TRUMP,
        "cor": "#84c4ff",
        "descricao": "Sobe muro na frente (barra o Míssil; quebra com bomba/míssil) • CD 8s",
    },
    "putin": {
        "id": "putin",
        "nome": "Vladimir Putin",
        "nome_curto": "Putin",
        "pais": "RU",
        "poder": "MÍSSIL",
        "cooldown": COOLDOWN_PUTIN,
        "cor": "#ff6c56",
        "descricao": "Míssil em linha reta (-2 vidas; muro do Trump barra) • CD 20s",
    },
    "lula": {
        "id": "lula",
        "nome": "Lula",
        "nome_curto": "Lula",
        "pais": "BR",
        "poder": "ROUBAR",
        "cooldown": COOLDOWN_LULA,
        "cor": "#ffd642",
        "descricao": "Rouba 1 uso do poder do rival mais próximo (sem tirar dele) • CD 12s",
    },
    "bolsonaro": {
        "id": "bolsonaro",
        "nome": "Jair Bolsonaro",
        "nome_curto": "Bolsonaro",
        "pais": "BR",
        "poder": "JACARÉ",
        "cooldown": COOLDOWN_BOLSONARO,
        "cor": "#6ae87a",
        "descricao": "Vira Jacaré por 5s (+vel, encostar tira 1 vida) • CD 18s",
    },
}

CORES_SLOTS: list[str] = ["#5ce0ff", "#ff7656", "#ffd240", "#a6ff6e"]
