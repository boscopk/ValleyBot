"""
Módulo para gerenciamento de embeddings e busca vetorial
"""
import os
import json
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
import logging
from typing import List, Tuple, Optional

logger = logging.getLogger(__name__)

class EmbeddingsManager:
    """Gerenciador de embeddings e busca vetorial"""
    
    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, "data")
        self.embeddings_path = os.path.join(self.data_dir, "embeddings.npy")
        self.chunks_path = os.path.join(self.data_dir, "chunks.json")
        
        # Criar diretórios se não existirem
        os.makedirs(self.data_dir, exist_ok=True)
        
        # Carregar modelo de embeddings
        logger.info("Carregando modelo de embeddings...")
        self.embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        
        # Carregar embeddings e chunks
        self.index, self.chunks = self._load_embeddings()
    
    def _load_embeddings(self) -> Tuple[Optional[faiss.Index], Optional[List[str]]]:
        """Carrega embeddings e chunks do disco"""
        try:
            if not os.path.exists(self.embeddings_path) or not os.path.exists(self.chunks_path):
                logger.warning("Arquivos de embeddings não encontrados. Execute o pipeline de RAG primeiro.")
                return None, None

            embeddings = np.load(self.embeddings_path)
            with open(self.chunks_path, "r", encoding="utf-8") as f:
                chunks = json.load(f)
                
            if len(embeddings) == 0 or len(chunks) == 0:
                logger.warning("Embeddings ou chunks vazios.")
                return None, None

            # Criar índice FAISS
            dimension = embeddings.shape[1]
            index = faiss.IndexFlatIP(dimension)  # Inner Product (cosine similarity)
            
            # Normalizar embeddings para cosine similarity
            faiss.normalize_L2(embeddings)
            index.add(embeddings.astype(np.float32))
            
            logger.info(f"Embeddings carregados: {len(chunks)} chunks, dimensão {dimension}")
            return index, chunks
            
        except Exception as e:
            logger.error(f"Erro ao carregar embeddings: {e}")
            return None, None
    
    def search_similar_chunks(self, query: str, k: int = 5) -> List[str]:
        """Busca chunks similares à query"""
        if self.index is None or self.chunks is None:
            raise ValueError("Sistema não inicializado. Execute o pipeline de RAG primeiro.")
        
        # Gerar embedding da query
        query_embedding = self.embedding_model.encode([query])[0]
        query_embedding = query_embedding.reshape(1, -1).astype(np.float32)
        
        # Normalizar para cosine similarity
        faiss.normalize_L2(query_embedding)
        
        # Buscar chunks similares
        distances, indices = self.index.search(query_embedding, k)
        
        # Retornar chunks relevantes
        relevant_chunks = [self.chunks[i] for i in indices[0] if i < len(self.chunks)]
        return relevant_chunks
    
    def is_initialized(self) -> bool:
        """Verifica se o sistema está inicializado"""
        return self.index is not None and self.chunks is not None
    
    def get_stats(self) -> dict:
        """Retorna estatísticas do sistema"""
        if not self.is_initialized():
            return {"initialized": False}
        
        return {
            "initialized": True,
            "total_chunks": len(self.chunks),
            "embedding_dimension": self.index.d,
            "model_name": "sentence-transformers/all-MiniLM-L6-v2"
        }

# Instância global do gerenciador
embeddings_manager = EmbeddingsManager()
