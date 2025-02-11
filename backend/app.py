import os
import json
import faiss
import openai
import numpy as np
from flask import Flask, render_template, request, jsonify
from sentence_transformers import SentenceTransformer
import logging
import nltk
import re
from collections import deque

# 🔹 Inicializar NLTK para tokenização de sentenças
nltk.download("punkt")

# 🔹 Configurar Flask
app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), "../frontend/templates"),
    static_folder=os.path.join(os.path.dirname(__file__), "../frontend/static")
)

# 🔹 Configurar logs
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

# 🔹 Carregar o modelo de embeddings
logging.info("Carregando o modelo de embeddings...")
embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# 🔹 Configurar OpenAI (substitua pela sua chave)
openai.api_key = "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"

# 🔹 Caminhos dos arquivos
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VECTOR_DB_PATH = os.path.join(BASE_DIR, "vector_db", "stardew_valley.index")
CHUNKS_METADATA_PATH = os.path.join(BASE_DIR, "vector_db", "chunks_metadata.json")

# Verifica se os arquivos existem
if not os.path.exists(VECTOR_DB_PATH) or not os.path.exists(CHUNKS_METADATA_PATH):
    raise FileNotFoundError(f"Banco vetorial ou metadados dos chunks não encontrados.\n"
                            f"- Banco vetorial: {VECTOR_DB_PATH}\n"
                            f"- Metadados: {CHUNKS_METADATA_PATH}")

# 🔹 Carregar o índice FAISS e os metadados dos chunks
logging.info("Carregando o banco vetorial e os metadados dos chunks...")
vector_db = faiss.read_index(VECTOR_DB_PATH)
with open(CHUNKS_METADATA_PATH, "r", encoding="utf-8") as f:
    metadata = json.load(f)
    chunk_texts = metadata.get("chunks", [])

# 🔹 Histórico de conversas por usuário
chat_histories = {}

def get_chat_history(user_id, max_history=5):
    if user_id not in chat_histories:
        chat_histories[user_id] = deque(maxlen=max_history * 2)
    return chat_histories[user_id]

def add_to_chat_history(user_id, role, message):
    history = get_chat_history(user_id)
    history.append({"role": role, "content": message})

def format_chat_history(user_id):
    return list(get_chat_history(user_id))

def enforce_context_fidelity(answer, context):
    required_terms = []
    if "Fruta-estrela" in context:
        required_terms.extend(["Fruta-estrela", "ConcernedApe"])
    if "regador" in context:
        required_terms.extend(["regador", "aspersores", "ferreiro"])
    if "Spa" in context:
        required_terms.append("Spa")
    missing = [term for term in required_terms if term not in answer]
    if missing:
        return f"{answer} 🔍 Confirme no diário: {', '.join(missing)}"
    return answer

def add_humor(answer):
    humor_map = {
        r'\bFruta-estrela\b': '🍇✨',
        r'\bregador\b': '💦😅',
        r'\bSpa\b': '🧖♂️💆♂️',
        r'\bferreiro\b': '🔨⛏️'
    }
    for pattern, emoji in humor_map.items():
        answer = re.sub(pattern, f'{emoji} \\g<0> ', answer)
    return answer

def generate_response(user_id, prompt, context):
    messages = [{"role": "system", "content": "Você é um assistente especializado em Stardew Valley."}]
    messages.extend(format_chat_history(user_id))
    messages.append({
        "role": "user",
        "content": (
            f"### Contexto Relevante:\n{context}\n\n"
            f"### Pergunta do Usuário:\n{prompt}\n\n"
            f"### Resposta Completa:\n"
            "Forneça uma resposta detalhada com base no contexto. Se houver passos ou dicas, liste-os de forma organizada."
        )
    })
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=400,
            temperature=0.7,
            top_p=0.9
        )
        answer = response.choices[0].message["content"].strip()
        add_to_chat_history(user_id, "assistant", answer)
        return answer
    except Exception as e:
        logging.error(f"Erro na geração de resposta: {e}")
        return "O assistente teve um bug inesperado! Tente novamente. 🐛"

@app.route("/ask", methods=["POST"])
def ask_route():
    data = request.json
    question = data.get("question", "").strip()
    if not question:
        return jsonify({"error": "Nenhuma pergunta fornecida."}), 400

    user_id = request.remote_addr
    add_to_chat_history(user_id, "user", question)
    try:
        # Gerar embedding para a pergunta
        question_embedding = embedding_model.encode([question])
        logging.info("Embedding da pergunta criado com sucesso.")

        # Buscar os chunks mais relevantes
        distances, indices = vector_db.search(question_embedding, k=5)
        chunks = [chunk_texts[idx] for idx in indices[0] if idx < len(chunk_texts)]
        context = " ".join(chunks)
        logging.info(f"Chunks relevantes encontrados: {chunks}")

        # Gerar a resposta com base no contexto
        answer = generate_response(user_id, question, context)
        logging.info(f"Resposta gerada: {answer}")
        return jsonify({"answer": answer})
    except Exception as e:
        logging.error(f"Erro ao processar a pergunta: {e}")
        return jsonify({"error": "Erro interno no servidor."}), 500

@app.route("/")
def home():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True)
