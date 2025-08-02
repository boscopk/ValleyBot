"""
Rotas do sistema para estatísticas e informações gerais
"""
from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any
from rag.embeddings import embeddings_manager
from rag.history import chat_history_manager
from models import SystemStatus, EmbeddingsStats, HistoryStats

router = APIRouter(prefix="/system", tags=["system"])

@router.get("/status", response_model=SystemStatus)
async def get_system_status():
    """
    Retorna o status geral do sistema
    
    Returns:
        Status do sistema incluindo embeddings e histórico
    """
    try:
        embeddings_stats = embeddings_manager.get_stats()
        history_stats = chat_history_manager.get_stats()
        
        return {
            "status": "online",
            "embeddings": embeddings_stats,
            "history": history_stats,
            "version": "2.0.0"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao obter status do sistema: {str(e)}"
        )

@router.get("/embeddings/stats", response_model=EmbeddingsStats)
async def get_embeddings_stats():
    """
    Retorna estatísticas detalhadas dos embeddings
    
    Returns:
        Estatísticas dos embeddings e busca vetorial
    """
    try:
        stats = embeddings_manager.get_stats()
        return stats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao obter estatísticas dos embeddings: {str(e)}"
        )

@router.get("/history/stats", response_model=HistoryStats)
async def get_history_stats():
    """
    Retorna estatísticas do histórico de conversas
    
    Returns:
        Estatísticas do histórico de conversas
    """
    try:
        stats = chat_history_manager.get_stats()
        return stats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao obter estatísticas do histórico: {str(e)}"
        )
