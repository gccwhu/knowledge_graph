"""
知识图谱可视化模块
使用pyvis库创建交互式网络图
"""

import json
from pyvis.network import Network
from collections import defaultdict


def load_triples_from_csv(csv_path="turing_triples.csv"):
    """
    从CSV文件加载三元组

    Args:
        csv_path: CSV文件路径

    Returns:
        list: 三元组列表
    """
    import csv
    triples = []
    try:
        with open(csv_path, 'r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                triples.append(row)
        print(f"[OK] 从 {csv_path} 加载了 {len(triples)} 个三元组")
        return triples
    except Exception as e:
        print(f"[ERROR] 加载CSV失败: {str(e)}")
        return []


def load_triples_from_json(json_path="turing_knowledge_graph_simple.json"):
    """
    从JSON文件加载三元组

    Args:
        json_path: JSON文件路径

    Returns:
        list: 三元组列表
    """
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 从简化JSON中提取三元组
        triples = []
        metadata = data.get("metadata", {})
        subject = metadata.get("subject", "wd:Q7251")
        subject_label = metadata.get("subjectLabel", "Alan Turing")

        properties = data.get("properties", {})
        for prop, triple_list in properties.items():
            for triple in triple_list:
                triples.append({
                    "subject": subject,
                    "predicate": prop,
                    "predicateLabel": triple.get("propertyLabel", prop),
                    "object": triple.get("value", ""),
                    "objectLabel": triple.get("valueLabel", ""),
                    "category": triple.get("category", "")
                })

        print(f"[OK] 从 {json_path} 加载了 {len(triples)} 个三元组")
        return triples
    except Exception as e:
        print(f"[ERROR] 加载JSON失败: {str(e)}")
        return []


def create_network_graph(triples, output_path="turing_knowledge_graph.html",
                        height="800px", width="100%", bgcolor="#ffffff",
                        font_color="#000000", layout=None):
    """
    从三元组创建交互式知识图谱网络图

    Args:
        triples: 三元组列表
        output_path: 输出HTML文件路径
        height: 画布高度
        width: 画布宽度
        bgcolor: 背景颜色
        font_color: 字体颜色
        layout: 布局算法（如 'barnes_hut', 'force_atlas_2d', 'hierarchical'等）
    """
    if not triples:
        print("[ERROR] 没有三元组数据来生成网络图")
        return False

    # 创建PyVis网络
    net = Network(height=height, width=width, bgcolor=bgcolor, font_color=font_color, directed=True)

    # 统计信息
    node_count = 0
    edge_count = 0
    subject_name = "Alan Turing"

    # 添加节点和边
    for triple in triples:
        subject = triple.get("subject", "")
        predicate = triple.get("predicateLabel", "related to")
        obj = triple.get("object", "")
        object_label = triple.get("objectLabel", obj)
        category = triple.get("category", "")

        # 确定节点标签
        subject_label = subject_name
        if subject and "Q7251" in subject:
            subject_label = subject_name

        # 添加主语节点（图灵）
        if subject and subject not in net.nodes:
            net.add_node(subject, label=subject_label, title=f"Subject: {subject_label}",
                        shape="box", color="#ff7f0e", size=25)
            node_count += 1

        # 添加宾语节点
        if obj and obj not in net.nodes:
            # 根据节点类型决定形状和颜色
            node_shape = "ellipse"
            node_color = "#1f77b4"
            node_size = 15

            # 如果对象是Wikidata实体(QID)，使用圆形
            if obj.startswith("Q"):
                node_shape = "circle"
                node_color = "#2ca02c"
            # 如果是字面量（日期等），使用菱形
            if obj.startswith("http") or obj.startswith("+") or obj.startswith("-"):
                node_shape = "diamond"
                node_color = "#d62728"

            net.add_node(obj, label=object_label[:30], title=f"{object_label}\n{obj}",
                        shape=node_shape, color=node_color, size=node_size)
            node_count += 1

        # 添加边
        if subject and obj:
            edge_title = f"{predicate}"
            net.add_edge(subject, obj, title=edge_title, label=predicate[:20],
                        arrowStrikethrough=False)
            edge_count += 1

    print(f"[OK] 创建了知识图谱网络:")
    print(f"  节点数: {node_count}")
    print(f"  边数: {edge_count}")

    # 设置物理布局
    if layout == 'hierarchical':
        net.set_options("""
        var options = {
          "layout": {
            "hierarchical": {
              "enabled": true,
              "direction": "UD",
              "sortMethod": "directed"
            }
          },
          "physics": {
            "hierarchicalRepulsion": {
              "nodeDistance": 120
            }
          }
        }
        """)
    elif layout == 'force':
        net.set_options("""
        var options = {
          "physics": {
            "forceAtlas2Based": {
              "gravitationalConstant": -50,
              "centralGravity": 0.01,
              "springLength": 100,
              "springConstant": 0.08
            },
            "maxVelocity": 50,
            "solver": "forceAtlas2Based",
            "timestep": 0.35,
            "stabilization": {
              "iterations": 150
            }
          }
        }
        """)
    else:
        # 默认Barnes Hut布局
        net.set_options("""
        var options = {
          "physics": {
            "barnesHut": {
              "gravitationalConstant": -2000,
              "centralGravity": 0.3,
              "springLength": 95,
              "springConstant": 0.04
            },
            "maxVelocity": 50,
            "solver": "barnesHut",
            "timestep": 0.35,
            "stabilization": {
              "iterations": 150
            }
          }
        }
        """)

    # 保存HTML文件
    try:
        net.save_graph(output_path)
        print(f"[OK] 交互式知识图谱已保存到: {output_path}")
        print(f"  文件大小: {os.path.getsize(output_path) / 1024:.2f} KB")
        print(f"  请在浏览器中打开查看")
        return True
    except Exception as e:
        print(f"[ERROR] 保存网络图失败: {str(e)}")
        return False


def create_category_subgraphs(triples, output_dir="."):
    """
    为每个类别创建单独的子图可视化

    Args:
        triples: 三元组列表
        output_dir: 输出目录
    """
    import os

    # 按类别分组
    category_triples = defaultdict(list)
    for triple in triples:
        category = triple.get("category", "uncategorized")
        category_triples[category].append(triple)

    print(f"\n为 {len(category_triples)} 个类别创建子图...")

    for category, triples_list in category_triples.items():
        if len(triples_list) == 0:
            continue

        output_path = os.path.join(output_dir, f"turing_kg_{category}.html")
        print(f"\n创建子图 '{category}' ({len(triples_list)} 个三元组)...")
        create_network_graph(triples_list, output_path=output_path,
                           height="600px", width="100%", layout='force')


def create_summary_visualization(csv_path="turing_triples.csv", output_path="turing_knowledge_graph.html"):
    """
    创建汇总可视化（主函数）

    Args:
        csv_path: 三元组CSV文件路径
        output_path: 输出HTML文件路径
    """
    print("\n" + "=" * 70)
    print("  知识图谱可视化")
    print("=" * 70)

    # 加载三元组
    triples = load_triples_from_csv(csv_path)

    if not triples:
        print("[WARNING] 无法加载三元组数据，尝试从JSON加载...")
        triples = load_triples_from_json()

    if not triples:
        print("[ERROR] 无法加载任何三元组数据，可视化失败")
        return False

    # 创建主网络图
    print("\n创建主知识图谱...")
    success = create_network_graph(triples, output_path=output_path, layout='force')

    # 创建类别子图
    create_category_subgraphs(triples)

    print("\n" + "=" * 70)
    print("  可视化完成！")
    print("=" * 70)
    print(f"\n生成的文件:")
    print(f"  - {output_path} (主知识图谱)")
    print(f"  - turing_kg_*_*.html (按类别划分的子图)")
    print("\n请在浏览器中打开HTML文件查看交互式知识图谱。\n")

    return success


if __name__ == "__main__":
    import os

    print("图灵知识图谱可视化工具")
    print("=" * 70)

    # 检查是否有CSV文件
    if os.path.exists("turing_triples.csv"):
        create_summary_visualization()
    else:
        print("[ERROR] 未找到 turing_triples.csv 文件")
        print("请先运行 main.py 生成数据文件")
