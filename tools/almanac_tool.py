# -*- coding: utf-8 -*-

"""获取每日黄历信息的工具。"""
import datetime
from lunar_python import Solar

class GetAlmanacRun:
    """
    每日黄历查询工具。
    使用场景：当需要获取当天黄历信息时调用。
    """

    name: str = "get_almanac"
    description: str = (
        "获取当天的详细黄历信息，包括宜、忌、冲煞、吉神、凶神、彭祖百忌等。"
        "此工具不需要任何输入参数。"
    )

    def run(self, *args, **kwargs) -> str:
        """
        获取并格式化当天的黄历信息。

        返回:
        str: 包含当天黄历信息的结构化字符串。
        """
        today = datetime.datetime.now()
        solar_today = Solar.fromDate(today)
        lunar_today = solar_today.getLunar()

        yi_list = ", ".join(lunar_today.getDayYi())
        ji_list = ", ".join(lunar_today.getDayJi())

        output = (
            f"今天是 {lunar_today.toFullString()}。\n"
            f"【今日黄历】\n"
            f"  - 宜：{yi_list if yi_list else '无'}\n"
            f"  - 忌：{ji_list if ji_list else '无'}\n"
            f"  - 冲煞：今日冲{lunar_today.getDayChongDesc()}，煞{lunar_today.getDaySha()}\n"
            f"  - 吉神方位：喜神（{lunar_today.getDayPositionXi()}），财神（{lunar_today.getDayPositionCai()}）\n"
            f"  - 彭祖百忌：{lunar_today.getPengZuGan()}，{lunar_today.getPengZuZhi()}\n"
            f"  - 时辰吉凶：\n"
        )
        for lunar_time in lunar_today.getTimes():
            time_yi_list = ", ".join(lunar_time.getYi())
            output += f"    - {lunar_time.getZhi()}时 ({lunar_time.getGanZhi()}) [{lunar_time.getMinHm()}-{lunar_time.getMaxHm()}]: 宜：{time_yi_list if time_yi_list else '无'}。\n"

        return output