# -*- coding: utf-8 -*-

"""获取当前天气的工具."""
import requests
import logging

class GetWeatherRun():
    """
    天气查询工具。
    使用场景：当需要回答有关天气信息的问题时调用。
    """

    name: str = "get_weather"
    description: str = (
        "当你需要回答有关天气信息的问题时非常有用。"
        "输入应该是城市名称的字符串，例如 ‘南京’，如没有提供城市名称，则默认城市是北京。"
    )

    def run(self, *args, **kwargs) -> str:
        """
        天气查询工具：根据输入的城市名称获取并返回当天的天气信息。

        参数:
        city (str): 要查询天气的城市名称，默认为"北京"。

        返回:
        str: 包含天气信息的字符串。
        """
        # 首先检查args是否有值，如果有，则赋值给city
        if args:
            city = args[0]
        else:
            # 如果args为空，检查kwargs是否有值，并将第一个键值对的值赋给city
            city = next(iter(kwargs.values()), "北京")  # 默认值为"北京"，如果kwargs为空则使用默认值
        
        # 获取当天天气的工具
        base_url = 'http://shanhe.kim/api/za/tianqi.php?city='
        url = f"{base_url}{city}"
        try:
            res = requests.get(url, timeout=10)
            if res.status_code == 200:
                weather = res.json()
                if weather["code"] == 1:
                    data = weather["data"]
                    current = data["current"]
                    living = data["living"]
                    
                    all_day_temp = data["temp"]
                    all_day_weather_cond = data["weather"]
                    all_day_wind = data["wind"]
                    all_day_wind_speed = data["windSpeed"]
                    
                    temp = current["temp"]
                    humidity = current["humidity"].strip('%')
                    wind = current["wind"]
                    windSpeed = current["windSpeed"]
                    weatherCond = current["weather"]
                    
                    output = (
                        f"【{city}今天天气】：{all_day_weather_cond}，吹{all_day_wind_speed}的{all_day_wind}，"
                        f"最高{all_day_temp}摄氏度，最低{data['tempn']}摄氏度。\n"
                        f"【实时天气】：{weatherCond}，{temp}摄氏度，空气湿度{humidity}%，吹{windSpeed}的{wind}。\n"
                        f"\n【生活指数】：\n"
                    )
                    for index_info in living:
                        output += f"{index_info['name']}：{index_info['index']}，{index_info['tips']}\n"
                    return output
                else:
                    return f"获取天气信息失败：{weather['text']}"
            else:
                return f"请求天气信息时发生错误，状态码: {res.status_code}"
        except requests.RequestException as e:
            logging.error(f"请求天气API时发生网络错误: {e}")
            return f"请求天气信息时发生网络错误: {e}"