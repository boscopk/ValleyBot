#!/usr/bin/env python3
"""
Script de migração do Supabase para Neon DB

Este script ajuda na migração dos dados do backup do Supabase para o Neon DB.
Pode ser usado para importar dados de um arquivo .gz de backup.

Uso:
    python scripts/migrate_to_neon.py --backup-file backup.sql.gz
    python scripts/migrate_to_neon.py --init-only  # Apenas inicializar tabelas
"""

import asyncio
import argparse
import gzip
import os
import sys
from pathlib import Path

# Adicionar o diretório backend ao path
sys.path.append(str(Path(__file__).parent.parent))

from db.neon import init_database, get_pool, close_pool
import asyncpg

async def init_tables_only():
    """Inicializa apenas as tabelas do banco de dados"""
    print("🔧 Inicializando tabelas do Neon DB...")
    try:
        await init_database()
        print("✅ Tabelas inicializadas com sucesso!")
    except Exception as e:
        print(f"❌ Erro ao inicializar tabelas: {e}")
        raise

async def import_backup_file(backup_file_path: str):
    """Importa dados de um arquivo de backup SQL"""
    print(f"📥 Importando backup de: {backup_file_path}")
    
    if not os.path.exists(backup_file_path):
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {backup_file_path}")
    
    # Verificar se é um arquivo .gz
    is_gzipped = backup_file_path.endswith('.gz')
    
    try:
        # Ler o arquivo de backup
        if is_gzipped:
            print("📦 Descomprimindo arquivo .gz...")
            with gzip.open(backup_file_path, 'rt', encoding='utf-8') as f:
                sql_content = f.read()
        else:
            with open(backup_file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
        
        print(f"📄 Arquivo lido com sucesso ({len(sql_content)} caracteres)")
        
        # Conectar ao banco
        pool = await get_pool()
        
        async with pool.acquire() as conn:
            # Dividir o SQL em comandos individuais
            commands = [cmd.strip() for cmd in sql_content.split(';') if cmd.strip()]
            
            print(f"🔄 Executando {len(commands)} comandos SQL...")
            
            success_count = 0
            error_count = 0
            
            for i, command in enumerate(commands, 1):
                try:
                    # Pular comentários e comandos vazios
                    if command.startswith('--') or not command:
                        continue
                    
                    # Executar comando
                    await conn.execute(command)
                    success_count += 1
                    
                    if i % 100 == 0:
                        print(f"⏳ Processados {i}/{len(commands)} comandos...")
                        
                except Exception as e:
                    error_count += 1
                    print(f"⚠️  Erro no comando {i}: {str(e)[:100]}...")
                    
                    # Se for um erro crítico, parar
                    if "does not exist" in str(e) and "table" in str(e):
                        print("❌ Erro crítico: tabela não existe. Execute --init-only primeiro.")
                        raise
            
            print(f"✅ Importação concluída!")
            print(f"   - Comandos executados com sucesso: {success_count}")
            print(f"   - Comandos com erro: {error_count}")
            
    except Exception as e:
        print(f"❌ Erro durante a importação: {e}")
        raise

async def verify_migration():
    """Verifica se a migração foi bem-sucedida"""
    print("🔍 Verificando migração...")
    
    try:
        pool = await get_pool()
        
        async with pool.acquire() as conn:
            # Verificar tabelas existentes
            tables_query = """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """
            tables = await conn.fetch(tables_query)
            
            print(f"📊 Tabelas encontradas ({len(tables)}):")
            for table in tables:
                table_name = table['table_name']
                
                # Contar registros em cada tabela
                try:
                    count = await conn.fetchval(f"SELECT COUNT(*) FROM {table_name}")
                    print(f"   - {table_name}: {count} registros")
                except Exception as e:
                    print(f"   - {table_name}: erro ao contar ({e})")
            
            print("✅ Verificação concluída!")
            
    except Exception as e:
        print(f"❌ Erro durante a verificação: {e}")
        raise

async def clean_database():
    """Limpa todas as tabelas do banco de dados"""
    print("🧹 Limpando banco de dados...")
    
    response = input("⚠️  Tem certeza que deseja limpar TODOS os dados? (digite 'CONFIRMAR'): ")
    if response != 'CONFIRMAR':
        print("❌ Operação cancelada.")
        return
    
    try:
        pool = await get_pool()
        
        async with pool.acquire() as conn:
            # Listar todas as tabelas
            tables_query = """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """
            tables = await conn.fetch(tables_query)
            
            # Deletar dados de todas as tabelas
            for table in tables:
                table_name = table['table_name']
                try:
                    await conn.execute(f"TRUNCATE TABLE {table_name} CASCADE")
                    print(f"   - {table_name}: limpo")
                except Exception as e:
                    print(f"   - {table_name}: erro ({e})")
            
            print("✅ Banco de dados limpo!")
            
    except Exception as e:
        print(f"❌ Erro durante a limpeza: {e}")
        raise

async def main():
    parser = argparse.ArgumentParser(description='Migração do Supabase para Neon DB')
    parser.add_argument('--backup-file', help='Caminho para o arquivo de backup (.sql ou .sql.gz)')
    parser.add_argument('--init-only', action='store_true', help='Apenas inicializar tabelas')
    parser.add_argument('--verify', action='store_true', help='Verificar migração')
    parser.add_argument('--clean', action='store_true', help='Limpar banco de dados')
    
    args = parser.parse_args()
    
    try:
        print("🌾 ValleyBot - Migração para Neon DB")
        print("=" * 50)
        
        if args.clean:
            await clean_database()
        elif args.init_only:
            await init_tables_only()
        elif args.verify:
            await verify_migration()
        elif args.backup_file:
            # Primeiro inicializar as tabelas
            await init_tables_only()
            print()
            
            # Depois importar o backup
            await import_backup_file(args.backup_file)
            print()
            
            # Verificar a migração
            await verify_migration()
        else:
            print("❌ Nenhuma ação especificada. Use --help para ver as opções.")
            return
        
        print("\n🎉 Operação concluída com sucesso!")
        
    except Exception as e:
        print(f"\n💥 Erro fatal: {e}")
        sys.exit(1)
    finally:
        await close_pool()

if __name__ == "__main__":
    asyncio.run(main())
