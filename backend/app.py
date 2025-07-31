import os
import json
import faiss
import openai
import numpy as np
from flask import Flask, request, jsonify
from sentence_transformers import SentenceTransformer
from flask_cors import CORS
import logging
import nltk
from collections import deque
from datetime import datetime

# 🔹 Configurar diretórios
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
HISTORY_DIR = os.path.join(DATA_DIR, "history")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(HISTORY_DIR, exist_ok=True)

EMBEDDINGS_PATH = os.path.join(DATA_DIR, "embeddings.npy")
CHUNKS_PATH = os.path.join(DATA_DIR, "chunks.json")

# 🔹 Inicializar NLTK para tokenização de sentenças
nltk.download("punkt", quiet=True)

# 🔹 Configurar Flask
app = Flask(__name__)
CORS(app)  # Habilitar CORS para todas as rotas

# 🔹 Configurar logs
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# 🔹 Carregar o modelo de embeddings
logger.info("Carregando o modelo de embeddings...")
embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# 🔹 Carregar embeddings e chunks
def load_embeddings():
    try:
        if not os.path.exists(EMBEDDINGS_PATH) or not os.path.exists(CHUNKS_PATH):
            logger.warning("Arquivos de embeddings não encontrados. Execute o pipeline de RAG primeiro.")
            return None, None

        embeddings = np.load(EMBEDDINGS_PATH)
        with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
            chunks = json.load(f)
            
        if len(embeddings) == 0 or len(chunks) == 0:
            logger.warning("Arquivos de embeddings vazios. Execute o pipeline de RAG primeiro.")
            return None, None
            
        index = faiss.IndexFlatL2(384)  # Dimensão do modelo MiniLM
        index.add(embeddings)
        logger.info(f"Embeddings ({len(embeddings)} vetores) e chunks ({len(chunks)} textos) carregados com sucesso!")
        return index, chunks
    except Exception as e:
        logger.error(f"Erro ao carregar embeddings: {e}")
        return None, None

index, chunks = load_embeddings()

# 🔹 Histórico de contexto e personalidade
context_history = deque(maxlen=5)  # Mantém as últimas 5 mensagens

ASSISTANT_PERSONA = """Você é um assistente especializado em Stardew Valley, com profundo conhecimento sobre o jogo.
Suas respostas devem ser:
1. Detalhadas e informativas, fornecendo explicações claras
2. Organizadas usando markdown para melhor formatação:
   - Use # para títulos principais
   - Use ## para subtítulos
   - Use ### para seções menores
   - Use **negrito** para destacar informações importantes
   - Use *itálico* para nomes de itens e personagens
   - Use listas com - ou números para enumerar passos
   - Use > para dicas especiais
   - Use `código` para comandos ou teclas de atalho
   - Use tabelas quando apropriado para comparar dados
3. Incluindo dicas práticas e estratégias úteis
4. Amigáveis e encorajadoras, como um NPC do jogo
5. Mencionando referências específicas do jogo (personagens, locais, eventos)

Mantenha um tom amigável e positivo, como se fosse um morador experiente de Pelican Town ajudando um novo fazendeiro.
Sempre formate suas respostas de forma organizada e fácil de ler."""

# 🔹 Sistema de histórico
class ChatHistory:
    def __init__(self):
        self.history_file = os.path.join(HISTORY_DIR, "chat_history.json")
        self.load_history()
        
    def load_history(self):
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, "r", encoding="utf-8") as f:
                    self.history = json.load(f)
            else:
                self.history = []
        except Exception as e:
            logger.error(f"Erro ao carregar histórico: {e}")
            self.history = []
            
    def save_history(self):
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Erro ao salvar histórico: {e}")
            
    def add_conversation(self, user_message: str, assistant_message: str):
        conversation = {
            "timestamp": datetime.now().isoformat(),
            "user_message": user_message,
            "assistant_message": assistant_message
        }
        self.history.append(conversation)
        self.save_history()
        
    def get_recent_conversations(self, limit: int = 10):
        return self.history[-limit:]

chat_history = ChatHistory()

@app.route("/chat", methods=["POST"])
def chat():
    if index is None or chunks is None:
        return jsonify({
            "error": "Sistema não inicializado",
            "message": "Execute o pipeline de RAG primeiro para gerar os embeddings."
        }), 503

    try:
        data = request.json
        user_message = data.get("message", "").strip()
        
        if not user_message:
            return jsonify({"error": "Mensagem vazia"}), 400
            
        # Gerar embedding da pergunta
        query_embedding = embedding_model.encode([user_message])[0]
        
        # Buscar chunks relevantes (aumentado para 5 chunks)
        D, I = index.search(query_embedding.reshape(1, -1), k=5)
        relevant_chunks = [chunks[i] for i in I[0]]
        
        # Construir o prompt com contexto melhorado
        context = "\n".join(relevant_chunks)
        context_history.append(user_message)
        conversation_history = "\n".join(list(context_history))
        
        prompt = f"""{ASSISTANT_PERSONA}

Informações relevantes do jogo:
{context}

Histórico da conversa:
{conversation_history}

Pergunta do usuário: {user_message}

Forneça uma resposta detalhada e útil, incluindo:
1. Explicação clara do tópico
2. Dicas práticas e estratégias
3. Exemplos específicos do jogo
4. Sugestões relacionadas (se apropriado)"""
        
        # Gerar resposta com parâmetros ajustados
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": ASSISTANT_PERSONA},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=800,
            presence_penalty=0.6,
            frequency_penalty=0.3
        )
        
        assistant_message = response.choices[0].message.content
        context_history.append(assistant_message)
        
        # Salvar conversa no histórico
        chat_history.add_conversation(user_message, assistant_message)
        
        return jsonify({"response": assistant_message})
        
    except Exception as e:
        logger.error(f"Erro no processamento: {e}")
        return jsonify({
            "error": "Erro ao processar a mensagem",
            "details": str(e)
        }), 500

@app.route("/history", methods=["GET"])
def get_history():
    try:
        limit = request.args.get("limit", default=10, type=int)
        conversations = chat_history.get_recent_conversations(limit)
        return jsonify({"history": conversations})
    except Exception as e:
        logger.error(f"Erro ao obter histórico: {e}")
        return jsonify({
            "error": "Erro ao obter histórico",
            "details": str(e)
        }), 500

if __name__ == "__main__":
    app.run(debug=True)
