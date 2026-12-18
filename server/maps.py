from __future__ import annotations

from .config import COLUNAS, LINHAS

# '#' = parede indestrutivel, 'B' = bloco destrutivel, '.' = chao livre
MAPAS: dict[str, dict[str, object]] = {
    "classico": {
        "id": "classico",
        "nome": "Clássico",
        "descricao": "Arena tradicional do Bomb Royale",
        "grade": [
            "###############",
            "#...BBB.BBB...#",
            "#.#B#B#B#B#B#.#",
            "#.BB.BBBB.BBB.#",
            "#B#B#B#B#B#.#B#",
            "#B.BBBB.BBBBBB#",
            "#B#B#B#.#B#B#B#",
            "#BBBBB.BBBB.BB#",
            "#B#.#B#B#B#B#B#",
            "#.BBBBBBBB.BB.#",
            "#.#B#B#B#B#B#.#",
            "#...BBB.BBB...#",
            "###############",
        ],
    },
    "aberta": {
        "id": "aberta",
        "nome": "Cúpula Aberta",
        "descricao": "Corredores livres — caos de Mísseis e Jacarés",
        "grade": [
            "###############",
            "#...B..B..B...#",
            "#.#.#B#.#B#.#.#",
            "#..B...B...B..#",
            "#B#.#B#.#B#.#B#",
            "#..B..B.B..B..#",
            "#.#B#.....#B#.#",
            "#..B..B.B..B..#",
            "#B#.#B#.#B#.#B#",
            "#..B...B...B..#",
            "#.#.#B#.#B#.#.#",
            "#...B..B..B...#",
            "###############",
        ],
    },
    "fortaleza": {
        "id": "fortaleza",
        "nome": "Fortaleza",
        "descricao": "Muitos caixotes e combate estratégico",
        "grade": [
            "###############",
            "#..BBBB.BBBB..#",
            "#.#B#B#B#B#B#.#",
            "#BBBB.BBB.BBBB#",
            "#B#B#B#B#B#B#B#",
            "#BB.BBB.BBB.BB#",
            "#B#B#B#.#B#B#B#",
            "#BB.BBB.BBB.BB#",
            "#B#B#B#B#B#B#B#",
            "#BBBB.BBB.BBBB#",
            "#.#B#B#B#B#B#.#",
            "#..BBBB.BBBB..#",
            "###############",
        ],
    },
}


def obter_grade_mapa(mapa_id: str) -> list[str]:
    info = MAPAS.get(mapa_id, MAPAS["classico"])
    grade = info["grade"]
    assert isinstance(grade, list) and len(grade) == LINHAS and all(len(l) == COLUNAS for l in grade)
    return list(grade)


def listar_mapas() -> list[dict[str, str]]:
    return [
        {"id": str(m["id"]), "nome": str(m["nome"]), "descricao": str(m["descricao"])}
        for m in MAPAS.values()
    ]
