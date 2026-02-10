# -*- coding: utf-8 -*-

import json
import os
import logging
from typing import Dict, Optional, List
from config import PERSONAS, ACTIVE_PERSONA_NAME

class UserPersonaManager:
    """
    用户角色管理器，管理用户与角色卡的映射关系。
    提供用户角色偏好设置、查询和切换功能。
    """

    def __init__(self, data_file: str = "./user_data/user_personas.json"):
        """
        初始化用户角色管理器。

        Args:
            data_file: 用户角色数据文件路径
        """
        self.data_file = data_file
        self.user_personas: Dict[str, str] = {}
        self._ensure_data_directory()
        self._load_user_personas()

    def _ensure_data_directory(self):
        """
        确保数据目录存在。
        """
        data_dir = os.path.dirname(self.data_file)
        if not os.path.exists(data_dir):
            os.makedirs(data_dir, exist_ok=True)

    def _load_user_personas(self):
        """
        从文件加载用户角色数据。
        """
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.user_personas = json.load(f)
                logging.info(f"已加载 {len(self.user_personas)} 个用户的角色偏好设置")
            else:
                logging.info("用户角色数据文件不存在，将创建新的文件")
                # 创建初始的空数据结构
                self.user_personas = {}
                self._save_user_personas()
        except Exception as e:
            logging.error(f"加载用户角色数据失败: {e}")
            self.user_personas = {}

    def _save_user_personas(self):
        """
        保存用户角色数据到文件。
        """
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.user_personas, f, ensure_ascii=False, indent=2)
            logging.debug("用户角色数据已保存")
        except Exception as e:
            logging.error(f"保存用户角色数据失败: {e}")

    def get_user_persona(self, user_jid: str) -> str:
        """
        获取指定用户的角色名称。

        Args:
            user_jid: 用户JID

        Returns:
            角色名称，如果未设置则返回默认角色
        """
        return self.user_personas.get(user_jid, ACTIVE_PERSONA_NAME)

    def set_user_persona(self, user_jid: str, persona_name: str) -> bool:
        """
        为用户设置角色。

        Args:
            user_jid: 用户JID
            persona_name: 角色名称

        Returns:
            是否设置成功
        """
        if persona_name not in PERSONAS:
            logging.warning(f"用户 {user_jid} 尝试设置不存在的角色: {persona_name}")
            return False

        self.user_personas[user_jid] = persona_name
        self._save_user_personas()
        logging.info(f"用户 {user_jid} 已设置角色为: {persona_name}")
        return True

    def reset_user_persona(self, user_jid: str):
        """
        重置用户的角色为默认角色。

        Args:
            user_jid: 用户JID
        """
        if user_jid in self.user_personas:
            del self.user_personas[user_jid]
            self._save_user_personas()
            logging.info(f"用户 {user_jid} 的角色已重置为默认角色")

    def get_user_persona_info(self, user_jid: str) -> Dict:
        """
        获取用户的角色信息。

        Args:
            user_jid: 用户JID

        Returns:
            包含角色信息的字典
        """
        persona_name = self.get_user_persona(user_jid)

        if persona_name not in PERSONAS:
            return {
                "persona_name": "未知",
                "assistant_name": "未知",
                "user_name": "未知",
                "is_default": True
            }

        persona_config = PERSONAS[persona_name]
        metadata = persona_config.get("metadata", {})

        return {
            "persona_name": persona_name,
            "assistant_name": metadata.get("assistant_name", "助手"),
            "user_name": metadata.get("user_name", "用户"),
            "user_nickname": metadata.get("user_nickname", ""),
            "is_default": persona_name == ACTIVE_PERSONA_NAME
        }

    def get_all_personas(self) -> List[Dict]:
        """
        获取所有可用角色的信息。

        Returns:
            角色信息列表
        """
        personas_info = []
        for name, config in PERSONAS.items():
            metadata = config.get("metadata", {})
            personas_info.append({
                "name": name,
                "assistant_name": metadata.get("assistant_name", "助手"),
                "user_name": metadata.get("user_name", "用户"),
                "user_nickname": metadata.get("user_nickname", ""),
                "is_default": name == ACTIVE_PERSONA_NAME
            })

        return personas_info

    def get_users_count(self) -> int:
        """
        获取设置了自定义角色的用户数量。

        Returns:
            用户数量
        """
        return len(self.user_personas)

    def cleanup_user_persona(self, user_jid: str):
        """
        清理指定用户的角色设置（如果需要的话）。

        Args:
            user_jid: 用户JID
        """
        if user_jid in self.user_personas:
            del self.user_personas[user_jid]
            self._save_user_personas()
            logging.info(f"已清理用户 {user_jid} 的角色设置")
