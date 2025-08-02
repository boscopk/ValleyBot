"""
Módulo para gerenciamento de histórico de conversas
"""
import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Any
from collections import deque

logger = logging.getLogger(__name__)

class ChatHistoryManager:
    """Gerenciador de histórico de conversas"""
    
    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.base_dir = base_dir
        self.history_dir = os.path.join(base_dir, "data", "history")
        self.history_file = os.path.join(self.history_dir, "chat_history.json")
        
        # Criar diretórios se não existirem
        os.makedirs(self.history_dir, exist_ok=True)
        
        # Histórico de contexto para manter as últimas mensagens
        self.context_history = deque(maxlen=5)
        
        # Carregar histórico existente
        self.load_history()
    
    def load_history(self):
        """Carrega histórico do disco"""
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
        """Salva histórico no disco"""
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Erro ao salvar histórico: {e}")
    
    def add_conversation(self, user_message: str, assistant_message: str, user_id: str = None):
        """Adiciona uma conversa ao histórico"""
        conversation = {
            "timestamp": datetime.now().isoformat(),
            "user_message": user_message,
            "assistant_message": assistant_message,
            "user_id": user_id
        }
        
        self.history.append(conversation)
        self.context_history.append(user_message)
        self.context_history.append(assistant_message)
        
        self.save_history()
    
    def get_recent_conversations(self, limit: int = 10, user_id: str = None) -> List[Dict[str, Any]]:
        """Retorna conversas recentes"""
        conversations = self.history
        
        # Filtrar por usuário se especificado
        if user_id:
            conversations = [conv for conv in conversations if conv.get("user_id") == user_id]
        
        # Retornar as mais recentes
        return conversations[-limit:]
    
    def get_context_history(self) -> str:
        """Retorna o histórico de contexto como string"""
        return "\n".join(list(self.context_history))
    
    def clear_context(self):
        """Limpa o contexto atual"""
        self.context_history.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do histórico"""
        return {
            "total_conversations": len(self.history),
            "context_size": len(self.context_history),
            "max_context_size": self.context_history.maxlen
        }

# Instância global do gerenciador
chat_history_manager = ChatHistoryManager()
