import os
import pinecone
from dotenv import load_dotenv
from typing import List, Dict, Any
import json
import numpy as np
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer

load_dotenv()

# Carregar configurações do Pinecone
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_ENVIRONMENT = os.getenv("PINECONE_ENVIRONMENT", "gcp-starter")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "valleybot-index")

# Inicializar Pinecone com a nova sintaxe
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(PINECONE_INDEX_NAME)

# Inicializar o modelo de embeddings
model = SentenceTransformer('all-MiniLM-L6-v2')

# Verificar se o índice existe, caso contrário, criar
def ensure_index_exists(dimension=384):
    """Garante que o índice Pinecone existe, criando-o se necessário"""
    try:
        if PINECONE_INDEX_NAME not in pc.list_indexes().names():
            print(f"Criando índice '{PINECONE_INDEX_NAME}'...")
            pc.create_index(
                name=PINECONE_INDEX_NAME,
                dimension=dimension,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-west-1"
                )
            )
            print(f"Índice '{PINECONE_INDEX_NAME}' criado com sucesso!")
        return pc.Index(PINECONE_INDEX_NAME)
    except Exception as e:
        print(f"Erro ao inicializar Pinecone: {e}")
        raise

# Obter o índice
def get_index():
    """Retorna o índice Pinecone"""
    return index

# Funções para gerenciar embeddings
def upsert_embeddings(vectors: List[Dict[str, Any]]):
    """
    Insere ou atualiza embeddings no Pinecone
    
    Args:
        vectors: Lista de dicionários com id, values (embedding) e metadata
    """
    try:
        index.upsert(vectors=vectors)
        return True
    except Exception as e:
        print(f"Erro ao inserir embeddings: {e}")
        return False

def query_embeddings(query_vector: List[float], top_k: int = 5, filter: Dict = None):
    """
    Consulta embeddings similares no Pinecone
    
    Args:
        query_vector: Vetor de embedding da consulta
        top_k: Número de resultados a retornar
        filter: Filtro opcional para a consulta
        
    Returns:
        Lista de resultados com id, score e metadata
    """
    try:
        results = index.query(
            vector=query_vector,
            top_k=top_k,
            include_values=False,
            include_metadata=True,
            filter=filter
        )
        return results.matches
    except Exception as e:
        print(f"Erro ao consultar embeddings: {e}")
        return []

def delete_embeddings(ids: List[str]):
    """
    Exclui embeddings do Pinecone
    
    Args:
        ids: Lista de IDs a serem excluídos
    """
    try:
        index.delete(ids=ids)
        return True
    except Exception as e:
        print(f"Erro ao excluir embeddings: {e}")
        return False

def delete_embeddings_by_filter(filter: Dict):
    """
    Exclui embeddings do Pinecone usando um filtro
    
    Args:
        filter: Filtro para selecionar os embeddings a serem excluídos
    """
    try:
        index.delete(filter=filter)
        return True
    except Exception as e:
        print(f"Erro ao excluir embeddings por filtro: {e}")
        return False

# Funções específicas para o ValleyBot
def store_stardew_valley_chunk(chunk_id: str, content: str, embedding: List[float], metadata: Dict[str, Any]):
    """
    Armazena um chunk de conteúdo do Stardew Valley no Pinecone
    
    Args:
        chunk_id: ID único do chunk
        content: Texto do chunk
        embedding: Vetor de embedding do chunk
        metadata: Metadados adicionais (categoria, fonte, etc.)
    """
    vector = {
        "id": chunk_id,
        "values": embedding,
        "metadata": {
            "content": content,
            **metadata
        }
    }
    return upsert_embeddings([vector])

async def query_stardew_valley_content(query: str, top_k: int = 3):
    """
    Consulta o conteúdo relacionado ao Stardew Valley no Pinecone
    """
    # Gerar embedding para a query
    query_embedding = model.encode(query).tolist()
    
    # Consultar o Pinecone
    results = index.query(
        vector=query_embedding,
        top_k=top_k,
        include_metadata=True
    )
    
    return results['matches'] if 'matches' in results else []

# Inicializar o índice se necessário
try:
    index = ensure_index_exists()
    print(f"Conexão com Pinecone estabelecida. Índice: {PINECONE_INDEX_NAME}")
except Exception as e:
    print(f"Erro ao inicializar Pinecone: {e}")
