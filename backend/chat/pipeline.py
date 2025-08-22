import os
import openai
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Any
from dotenv import load_dotenv
from db.pinecone_db import query_stardew_valley_content

load_dotenv()

# Carregar configurações
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai.api_key = OPENAI_API_KEY

# Carregar modelo de embeddings
model = SentenceTransformer('all-MiniLM-L6-v2')

# Persona do assistente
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

# Histórico de contexto para a conversa
context_history = []
MAX_HISTORY_LENGTH = 10

async def generate_embedding(text: str) -> List[float]:
    """Gera um embedding para o texto usando o modelo SentenceTransformer"""
    embedding = model.encode(text)
    return embedding.tolist()

async def generate_response(user_message: str) -> str:
    """
    Gera uma resposta para a mensagem do usuário usando RAG com Pinecone
    """
    global context_history
    
    try:
        # 1. Gerar embedding para a mensagem do usuário
        query_embedding = await generate_embedding(user_message)
        
        # 2. Buscar chunks relevantes no Pinecone
        pinecone_response = await query_stardew_valley_content(query_embedding, top_k=3)

        relevant_chunks = pinecone_response.matches if pinecone_response and hasattr(pinecone_response, 'matches') else []
        
        # O resto do código permanece igual
        context_list = [
            chunk.get("metadata", {}).get("content", "")
            for chunk in relevant_chunks
        ]
        context = "\n".join(context_list)
        
        # 3. Atualizar histórico de contexto
        context_history.append(user_message)
        if len(context_history) > MAX_HISTORY_LENGTH:
            context_history = context_history[-MAX_HISTORY_LENGTH:]
        
        conversation_history = "\n".join(context_history)
        
        # 4. Construir o prompt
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
        
        # 5. Gerar resposta com OpenAI
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": ASSISTANT_PERSONA},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=800,
            top_p=0.9,
            frequency_penalty=0.0,
            presence_penalty=0.6
        )
        
        # 6. Extrair e retornar a resposta
        assistant_response = response.choices[0].message.content
        
        # Adicionar a resposta ao histórico
        context_history.append(assistant_response)
        
        return assistant_response
    
    except Exception as e:
        print(f"Erro ao gerar resposta: {e}")
        return "Desculpe, tive um problema ao processar sua mensagem. Pode tentar novamente?"

# Função para extrair tópicos da mensagem do usuário
async def extract_topics(message: str) -> List[str]:
    """Extrai tópicos principais da mensagem do usuário para estatísticas"""
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "Extraia os principais tópicos de Stardew Valley mencionados na mensagem. Retorne apenas uma lista de tópicos separados por vírgula, sem explicações adicionais."},
                {"role": "user", "content": message}
            ],
            temperature=0.3,
            max_tokens=50
        )
        
        topics_text = response.choices[0].message.content
        topics = [topic.strip() for topic in topics_text.split(',')]
        return topics
    
    except Exception as e:
        print(f"Erro ao extrair tópicos: {e}")
        return []
