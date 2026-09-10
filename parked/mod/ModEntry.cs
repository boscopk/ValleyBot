#nullable disable
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
using StardewValley.Menus;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Xna.Framework;
using System.Linq;
using System;
using HarmonyLib;

namespace StardewAgentMod
{
    public class ModEntry : Mod
    {
        private static readonly HttpClient client = new HttpClient();
        private bool chatMode = false;
        private static ModEntry Instance;

        public override void Entry(IModHelper helper)
        {
            Instance = this;
            helper.Events.Input.ButtonPressed += OnButtonPressed;

            // Inicializa o patch Harmony para interceptar mensagens do chat
            var harmony = new Harmony(this.ModManifest.UniqueID);
            harmony.Patch(
                original: AccessTools.Method(typeof(ChatBox), nameof(ChatBox.receiveChatMessage)),
                postfix: new HarmonyMethod(typeof(ModEntry), nameof(After_ReceiveChatMessage))
            );

            this.Monitor.Log("✅ Hook de chat via Harmony inicializado.", LogLevel.Info);
        }

        private void OnButtonPressed(object sender, ButtonPressedEventArgs e)
        {
            if (!Context.IsWorldReady)
                return;

            if (e.Button == SButton.F9)
            {
                chatMode = !chatMode;
                string state = chatMode ? "ativado" : "desativado";
                Game1.chatBox.addMessage($"💬 Modo de conversa {state}! Digite uma mensagem começando com '!' e pressione Enter.", Color.Aqua);
            }
        }

        // ✅ Compatível com Stardew Valley 1.6.15 / SMAPI 4.3.x
        public static void After_ReceiveChatMessage(long sourceFarmer, int chatKind, object language, string message)
        {
            var mod = Instance;
            if (mod == null || !mod.chatMode)
                return;

            if (string.IsNullOrWhiteSpace(message) || !message.StartsWith("!"))
                return;

            string userMessage = message.Substring(1).Trim();
            mod.Monitor.Log($"📥 Capturado via Harmony: \"{userMessage}\"", LogLevel.Info);
            _ = mod.SendMessageToAPI(userMessage);
        }

        // 🚀 Envia mensagem + contexto do jogo para a API
        private async Task SendMessageToAPI(string message)
        {
            try
            {
                var player = Game1.player;
                var world = Game1.currentLocation;
                var season = Game1.currentSeason;
                var weather = Game1.isRaining ? "Chovendo" :
                              Game1.isSnowing ? "Nevando" :
                              Game1.isDebrisWeather ? "Com vento" : "Ensolarado";

                // 📊 Monta o contexto do jogo atual
                var context = new
                {
                    message,
                    player = new
                    {
                        name = player.Name,
                        money = player.Money,
                        energy = player.Stamina,
                        health = player.health,
                        location = world?.Name ?? "Desconhecido",
                        farm = player.farmName,
                        season = season,
                        weather = weather,
                        day = Game1.dayOfMonth,
                        year = Game1.year,
                        inventory = player.Items
                            .Where(i => i != null)
                            .Select(i => new { i.DisplayName, i.Stack })
                            .ToList()
                    }
                };

                string jsonString = JsonSerializer.Serialize(context);
                var content = new StringContent(jsonString, Encoding.UTF8, "application/json");

                var request = new HttpRequestMessage(HttpMethod.Post, "http://localhost:5000/chat/ingame");
                request.Content = content;
                request.Headers.TryAddWithoutValidation("X-Game-Token", "BOK2lgfO");
                var response = await client.SendAsync(request);
                string raw = await response.Content.ReadAsStringAsync();

                string reply = "";
                try
                {
                    using var doc = JsonDocument.Parse(raw);
                    if (doc.RootElement.TryGetProperty("response", out var r))
                        reply = r.GetString() ?? "";
                }
                catch
                {
                    reply = raw;
                }

                if (string.IsNullOrWhiteSpace(reply))
                    reply = "Sem resposta.";

                reply = reply.Replace("\n", " ").Replace("\r", "").Trim();

                Game1.chatBox.addMessage($"🤖 Mentor: {reply}", Color.LightGreen);
            }
            catch (Exception ex)
            {
                Game1.chatBox.addMessage($"[Erro no agente] {ex.Message}", Color.Red);
                this.Monitor.Log($"❌ Erro: {ex}", LogLevel.Error);
            }
        }
    }
}
