# Bomb Royale Online — Cúpula das Bombas

Versão multiplayer online no navegador do **Bomb Royale**, com salas por código de 4 letras, link de convite, até **4 jogadores simultâneos**, preenchimento automático com **Bots** e os 4 presidentes jogáveis (**Donald Trump**, **Vladimir Putin**, **Lula** e **Jair Bolsonaro**).

## Como rodar localmente

```powershell
cd C:\Users\gabri\.gemini\antigravity\scratch\Bomb-Royale-Online
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000
```

Depois abra no navegador: **http://localhost:8000**

> Para testar 2, 3 ou 4 jogadores sozinho, basta abrir várias abas do navegador e entrar no mesmo código de sala!

### Jogar com amigos na mesma rede Wi-Fi
1. Rode o comando acima (`--host 0.0.0.0`).
2. Descubra seu IP local com `ipconfig` (ex.: `192.168.0.15`).
3. Mande `http://192.168.0.15:8000` (ou o link de convite da sala) para quem estiver no mesmo Wi-Fi.

## Como hospedar grátis online (Render.com)
1. Suba esta pasta (`Bomb-Royale-Online`) em um repositório no GitHub.
2. Crie conta grátis em https://render.com → **New +** → **Blueprint** (ou **Web Service**).
3. Conecte o repositório: o Render detecta automaticamente o `render.yaml` (`pip install -r requirements.txt` e `uvicorn server.main:app --host 0.0.0.0 --port $PORT`).
4. Em ~2 minutos você recebe um link HTTPS público (ex.: `https://bomb-royale-online.onrender.com`) com suporte a WebSockets para mandar no grupo da turma!

*(Também inclui `Dockerfile` pronto caso prefira hospedar no Fly.io, Railway ou Koyeb.)*

## Controles
- **Mover:** `W/A/S/D` ou `Setas`
- **Soltar Bomba / Disparar Canhão:** `Espaço`
- **Poder Especial:** `E`

## Rodar os testes automatizados

```powershell
python -m unittest discover -s tests -t . -v
```
