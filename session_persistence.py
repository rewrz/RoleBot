# -*- coding: utf-8 -*-

import sqlite3
import json
import time
import logging
import os
from typing import List, Dict, Optional, Any

class SessionPersistenceManager:
    """
    会话持久化管理器。
    使用SQLite数据库来存储、加载和管理每个用户每个角色的对话历史。
    这是一个可插拔的模块，将持久化逻辑与核心聊天机器人逻辑解耦。
    """

    def __init__(self, db_path: str = "user_data/sessions.db"):
        """
        初始化持久化管理器。

        Args:
            db_path: SQLite数据库文件路径。
        """
        self.db_path = db_path
        self._ensure_data_directory()
        self._initialize_db()
        logging.info(f"会话持久化模块已初始化，数据库路径: {self.db_path}")

    def _ensure_data_directory(self):
        """确保数据库所在的目录存在。"""
        data_dir = os.path.dirname(self.db_path)
        if not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)
            logging.info(f"已创建数据目录: {data_dir}")

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接。"""
        return sqlite3.connect(self.db_path)

    def _initialize_db(self):
        """初始化数据库，创建表结构（如果不存在）。"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    user_id TEXT NOT NULL,
                    persona_name TEXT NOT NULL,
                    session_content TEXT NOT NULL,
                    last_updated INTEGER NOT NULL,
                    PRIMARY KEY (user_id, persona_name)
                );
                """)
                conn.commit()
        except Exception as e:
            logging.error(f"初始化会话数据库失败: {e}")
            raise

    def load_session(self, user_id: str, persona_name: str) -> Optional[List[Dict[str, Any]]]:
        """
        从数据库加载指定用户和角色的会话历史。

        Returns:
            如果找到，返回消息列表；否则返回 None。
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT session_content FROM conversations WHERE user_id = ? AND persona_name = ?",
                    (user_id, persona_name)
                )
                row = cursor.fetchone()
                if row:
                    logging.info(f"成功从数据库加载用户 {user_id} (角色: {persona_name}) 的会话。")
                    return json.loads(row[0])
            return None
        except Exception as e:
            logging.error(f"从数据库加载会话失败 (用户: {user_id}, 角色: {persona_name}): {e}")
            return None

    def save_session(self, user_id: str, persona_name: str, session_data: List[Dict[str, Any]]):
        """
        保存或更新会话历史到数据库。
        """
        try:
            session_json = json.dumps(session_data, ensure_ascii=False)
            current_timestamp = int(time.time())
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                INSERT OR REPLACE INTO conversations (user_id, persona_name, session_content, last_updated)
                VALUES (?, ?, ?, ?)
                """, (user_id, persona_name, session_json, current_timestamp))
                conn.commit()
            logging.debug(f"已将会话保存到数据库 (用户: {user_id}, 角色: {persona_name})")
        except Exception as e:
            logging.error(f"保存会话到数据库失败 (用户: {user_id}, 角色: {persona_name}): {e}")

    def delete_session(self, user_id: str, persona_name: str):
        """删除指定用户和角色的会话记录。"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM conversations WHERE user_id = ? AND persona_name = ?", (user_id, persona_name))
                conn.commit()
            logging.info(f"已从数据库删除会话 (用户: {user_id}, 角色: {persona_name})")
        except Exception as e:
            logging.error(f"从数据库删除会话失败 (用户: {user_id}, 角色: {persona_name}): {e}")
