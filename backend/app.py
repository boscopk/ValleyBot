import os
from flask import Flask, render_template, request, jsonify
from sentence_transformers import SentenceTransformer
import faiss
import logging
import openai
import nltk
import re
from collections import deque

# 🔹 Inicializar NLTK para tokenização de sentenças
nltk.download('punkt')

# 🔹 Configurar Flask
app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), '../frontend/templates'),
    static_folder=os.path.join(os.path.dirname(__file__), '../frontend/static')
)

# 🔹 Configurar logs
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(message)s')

# 🔹 Carregar o modelo de embeddings
logging.info("Carregando o modelo de embeddings...")
embedding_model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')

# 🔹 Configurar OpenAI
openai.api_key = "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"

# 🔹 Caminhos dos arquivos
BASE_DIR = os.path.dirname(os.path.abspath(__file__))  # Diretório do app.py
VECTOR_DB_PATH = os.path.join(BASE_DIR, "vector_db/guia_introducao.index")
CHUNKS_PATH = os.path.join(BASE_DIR, "vector_db/chunks.txt")

# Verificar se os arquivos existem
if not os.path.exists(VECTOR_DB_PATH) or not os.path.exists(CHUNKS_PATH):
    raise FileNotFoundError(f"Banco vetorial ou arquivo de chunks não encontrado. Verifique os caminhos:\n"
                           f"- Banco vetorial: {VECTOR_DB_PATH}\n"
                           f"- Chunks: {CHUNKS_PATH}")

# 🔹 Carregar o banco vetorial e os chunks
logging.info("Carregando o banco vetorial e os chunks...")
vector_db = faiss.read_index(VECTOR_DB_PATH)
with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
    chunk_texts = [line.strip() for line in f.read().split('\n\n') if line.strip()]

# 🔹 Histórico de conversas por usuário
chat_histories = {}

# 🔹 Funções auxiliares para histórico
def get_chat_history(user_id, max_history=5):
    """Obtém o histórico de conversas do usuário, limitado a um número fixo de interações."""
    if user_id not in chat_histories:
        chat_histories[user_id] = deque(maxlen=max_history * 2)  # Alternância entre usuário e assistente
    return chat_histories[user_id]

def add_to_chat_history(user_id, role, message):
    """Adiciona mensagens ao histórico de conversas do usuário."""
    chat_history = get_chat_history(user_id)
    chat_history.append({"role": role, "content": message})

def format_chat_history(user_id):
    """Formata o histórico para ser incluído no prompt da OpenAI."""
    chat_history = get_chat_history(user_id)
    return [{"role": msg["role"], "content": msg["content"]} for msg in chat_history]

# 🔹 Funções auxiliares de contexto
def enforce_context_fidelity(answer, context):
    """Garante que termos-chave do contexto estejam presentes na resposta"""
    required_terms = []
    if "Fruta-estrela" in context: required_terms.extend(["Fruta-estrela", "ConcernedApe"])
    if "regador" in context: required_terms.extend(["regador", "aspersores", "ferreiro"])
    if "Spa" in context: required_terms.append("Spa")
    
    missing = [term for term in required_terms if term not in answer]
    if missing:
        return f"{answer} 🔍 Confirme no diário: {', '.join(missing)}"
    return answer

def add_humor(answer):
    """Adiciona elementos humorísticos condicionalmente"""
    humor_map = {
        r'\bFruta-estrela\b': '🍇✨',
        r'\bregador\b': '💦😅',
        r'\bSpa\b': '🧖♂️💆♂️',
        r'\bferreiro\b': '🔨⛏️'
    }
    for pattern, emoji in humor_map.items():
        answer = re.sub(pattern, f'{emoji} \\g<0> ', answer)
    return answer

# 🔹 Função principal de geração de resposta
def generate_response(user_id, prompt, context):
    """
    Gera uma resposta usando a API da OpenAI, incluindo o histórico da conversa.
    """
    messages = [{"role": "system", "content": "Você é um assistente especializado em Stardew Valley."}]
    messages.extend(format_chat_history(user_id))  # Adiciona o histórico da conversa
    messages.append({"role": "user", "content": 
        f"### Contexto Relevante:\n{context}\n\n"
        f"### Pergunta do Usuário:\n{prompt}\n\n"
        f"### Resposta Completa:\n"
        "Forneça uma resposta detalhada com base no contexto. Se houver passos ou dicas, liste-os de forma organizada."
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

        # Salvar resposta no histórico
        add_to_chat_history(user_id, "assistant", answer)

        return answer

    except Exception as e:
        logging.error(f"Erro na geração de resposta: {str(e)}")
        return "O assistente teve um bug inesperado! Tente novamente. 🐛"

# 🔹 Rota para perguntas
@app.route('/ask', methods=['POST'])
def ask():
    data = request.json
    question = data.get('question')

    if not question:
        app.logger.warning("Nenhuma pergunta fornecida pelo usuário.")
        return jsonify({"error": "Nenhuma pergunta fornecida."}), 400

    user_id = request.remote_addr  # Identifica o usuário pelo IP

    # Adiciona a pergunta ao histórico
    add_to_chat_history(user_id, "user", question)

    try:
        # 🔹 Gerar embedding para a pergunta
        question_embedding = embedding_model.encode([question])
        app.logger.info("Embedding da pergunta criado com sucesso.")

        # 🔹 Buscar os chunks mais relevantes no FAISS
        distances, indices = vector_db.search(question_embedding, k=5)
        chunks = [chunk_texts[idx] for idx in indices[0] if 0 <= idx < len(chunk_texts)]
        context = " ".join(chunks)

        app.logger.info(f"Chunks relevantes encontrados: {chunks}")

        # 🔹 Gerar a resposta usando a API da OpenAI
        answer = generate_response(user_id, question, context)
        app.logger.info(f"Resposta gerada: {answer}")

        return jsonify({"answer": answer})

    except Exception as e:
        app.logger.error(f"Erro ao processar a pergunta: {str(e)}")
        return jsonify({"error": "Erro interno no servidor."}), 500

# 🔹 Rota principal para o frontend
@app.route('/')
def home():
    return render_template('index.html')

# 🔹 Executar Flask
if __name__ == '__main__':
    app.run(debug=True)
