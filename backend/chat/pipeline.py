import os
import openai
from typing import List, Dict, Any
from dotenv import load_dotenv
from rag.embeddings import embeddings_manager
from rag.history import chat_history_manager

load_dotenv()

# Carregar configurações
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai.api_key = OPENAI_API_KEY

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

async def generate_response(user_message: str, user_id: str = None) -> str:
    """
    Gera uma resposta para a mensagem do usuário usando RAG
    
    Args:
        user_message: Mensagem do usuário
        user_id: ID do usuário (opcional)
        
    Returns:
        Resposta do assistente
    """
    try:
        # Verificar se o sistema está inicializado
        if not embeddings_manager.is_initialized():
            return "Sistema não inicializado. Execute o pipeline de RAG primeiro para gerar os embeddings."
        
        # Buscar chunks relevantes
        relevant_chunks = embeddings_manager.search_similar_chunks(user_message, k=5)
        context = "\n".join(relevant_chunks)
        
        # Obter histórico de contexto
        conversation_history = chat_history_manager.get_context_history()
        
        # Construir o prompt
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
        
        # Gerar resposta com OpenAI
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
        
        # Extrair a resposta
        assistant_response = response.choices[0].message.content
        
        # Salvar conversa no histórico
        chat_history_manager.add_conversation(user_message, assistant_response, user_id)
        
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
