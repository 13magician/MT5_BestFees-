import MetaTrader5 as mt5
import json
import os
import time
from tabulate import tabulate
from colorama import init, Fore, Style

# 初始化颜色库 (autoreset=True 确保用完颜色自动重置，防止溢出)
init(autoreset=True)

CONFIG_FILE = '手续费配置.json'

def load_config():
    if not os.path.exists(CONFIG_FILE):
        print("错误: 找不到 config.json 文件")
        return None
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def get_broker_data(broker_key, broker_conf, symbol_list):
    print(f"正在连接: {broker_conf['name']} ...")
    
    if not mt5.initialize(path=broker_conf['path']):
        print(f"初始化失败: {mt5.last_error()}, 路径: {broker_conf['path']}")
        return None

    # 等待连接
    time.sleep(1) 

    data_store = {}
    
    for base_symbol in symbol_list:
        real_symbol = base_symbol + broker_conf['suffix']
        
        if not mt5.symbol_select(real_symbol, True):
            print(f"警告: 无法在 {broker_conf['name']} 找到品种 {real_symbol}")
            continue

        info = mt5.symbol_info(real_symbol)
        tick = mt5.symbol_info_tick(real_symbol)

        if info and tick:
            # 自动获取该品种的 1点(Point) 到底值多少 USD
            point_value_usd = info.trade_tick_value
            spread_points = info.spread
            
            # 计算点差的 USD 成本
            spread_cost = spread_points * point_value_usd
            
            data_store[base_symbol] = {
                'bid': tick.bid,
                'ask': tick.ask,
                'spread_points': spread_points,
                'spread_cost': spread_cost,
                'swap_long': info.swap_long,
                'swap_short': info.swap_short,
                'commission': broker_conf['commission']
            }

    mt5.shutdown()
    print(f"{broker_conf['name']} 数据获取完毕。\n")
    return data_store

def main():
    config = load_config()
    if not config: return

    symbols = config['symbols']
    
    # 1. 获取数据
    star_data = get_broker_data("StarTrader", config['brokers']['StarTrader'], symbols)
    exness_data = get_broker_data("Exness", config['brokers']['Exness'], symbols)

    if not star_data or not exness_data:
        print("数据获取不完整，无法对比。")
        return

    # 2. 生成表格
    print(f"========== 💰 实时成本对比 (USD/手) ==========\n")
    #print(f"逻辑：{Fore.GREEN}绿色高亮{Style.RESET_ALL} = 更便宜的选择\n")

    headers = ["品种", "平台", "手续费", "点差(pt)", "隔夜(多/空)", "总成本"]
    table_data = []

    for sym in symbols:
        if sym not in star_data or sym not in exness_data:
            continue
            
        s = star_data[sym]
        e = exness_data[sym]

        # 计算各自总成本
        s_total = s['spread_cost'] + s['commission']
        e_total = e['spread_cost'] + e['commission']
        
        # 颜色逻辑：只给赢家(便宜的)上绿色，输家保持默认色
        s_color = Fore.GREEN if s_total < e_total else ""
        e_color = Fore.GREEN if e_total < s_total else ""

        # 构建行数据 (带颜色的字符串)
        # 星途行
        row_star = [
            f"{sym}", 
            "Star", 
            f"${s['commission']}", 
            s['spread_points'], 
            f"{s['swap_long']} / {s['swap_short']}",
            f"{s_color}${s_total:.2f}{Style.RESET_ALL}"
        ]
        
        # Exness行
        row_exness = [
            "", 
            "Exness", 
            f"${e['commission']}", 
            e['spread_points'], 
            f"{e['swap_long']} / {e['swap_short']}",
            f"{e_color}${e_total:.2f}{Style.RESET_ALL}"
        ]

        table_data.append(row_star)
        table_data.append(row_exness)

    # 输出表格
    table_str = tabulate(table_data, headers=headers, tablefmt="simple")

    # 后处理：手动插入整行无空格的分隔符
    lines = table_str.splitlines()
    if len(lines) > 2:
        width = len(lines[1])
        full_sep = " " * width

        new_output = lines[:2]
        data_rows = lines[2:]

        for i in range(0, len(data_rows), 2):
            new_output.extend(data_rows[i:i+2])
            if i + 2 < len(data_rows):
                new_output.append(full_sep)

        print("\n".join(new_output))
    else:
        print(table_str)

if __name__ == "__main__":
    main()