# parked/ — código congelado

Coisas que **não fazem parte do escopo atual** (backend web público do ValleyBot),
mas que a gente não quer perder.

## `parked/mod/` — Stardew Agent Mod (C# / SMAPI)

Mod de Stardew Valley que capturava mensagens do chat do jogo (tecla `F9`, prefixo `!`)
e mandava pra API local (`POST http://localhost:5000/chat/ingame`) junto com o contexto
do jogador (dinheiro, energia, local, estação, clima, inventário), exibindo a resposta
no chat do jogo.

**Por que foi parqueado:** o foco do projeto passou a ser 100% a aplicação web. A curva
de instalação/uso do mod (SMAPI + build .NET) é alta demais pro público-alvo.

**Estado:** funcional na última vez que rodou — Stardew Valley 1.6.15 / SMAPI 4.3.x.

**Para retomar:**
- O endpoint `POST /chat/ingame` ainda existe no backend (`backend/chat/routes.py`),
  protegido pelo header `X-Game-Token` (env `MOD_API_TOKEN`).
- O token está **hardcoded** em `ModEntry.cs` (`"BOK2lgfO"`) — trocar por leitura de
  config antes de qualquer distribuição.
- Abrir `parked/mod/StardewAgentMod.csproj` no Visual Studio, ajustar a referência ao
  `Stardew Valley.dll` local, e buildar.
