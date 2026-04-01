"""
数据保存模块
将知识图谱数据保存为各种格式的文件
"""

import json
import csv
import os
from datetime import datetime


def save_jsonld(data, output_path="turing_knowledge_graph.json", indent=2):
    """
    保存JSON-LD格式的数据

    Args:
        data: JSON-LD字典
        output_path: 输出文件路径
        indent: JSON缩进
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        print(f"[OK] JSON-LD数据已保存到: {output_path}")
        print(f"  文件大小: {os.path.getsize(output_path) / 1024:.2f} KB")
        return True
    except Exception as e:
        print(f"[ERROR] 保存JSON-LD数据失败: {str(e)}")
        return False


def save_triples_as_csv(triples, output_path="turing_triples.csv"):
    """
    将三元组保存为CSV格式

    Args:
        triples: 三元组列表
        output_path: 输出文件路径
    """
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=["subject", "predicate", "predicateLabel", "object", "objectLabel", "category"])
            writer.writeheader()
            writer.writerows(triples)
        print(f"[OK] 三元组CSV已保存到: {output_path}")
        print(f"  共保存 {len(triples)} 条三元组")
        return True
    except Exception as e:
        print(f"[ERROR] 保存CSV失败: {str(e)}")
        return False


def save_simple_json(data, output_path="turing_knowledge_graph_simple.json", indent=2):
    """
    保存简化的JSON格式（按属性分组）

    Args:
        data: 简化JSON字典
        output_path: 输出文件路径
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        print(f"[OK] 简化JSON已保存到: {output_path}")
        return True
    except Exception as e:
        print(f"[ERROR] 保存简化JSON失败: {str(e)}")
        return False


def save_statistics_report(stats, output_path="turing_kg_statistics.txt"):
    """
    保存统计报告

    Args:
        stats: 统计信息字典
        output_path: 输出文件路径
    """
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("图灵知识图谱统计报告\n")
            f.write("=" * 60 + "\n\n")

            f.write(f"主体: {stats.get('subjectLabel', 'Unknown')}\n")
            f.write(f"Wikidata ID: {stats.get('subject', 'Unknown')}\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总三元组数量: {stats.get('totalTriples', 0)}\n")
            f.write(f"唯一属性数量: {stats.get('uniqueProperties', 0)}\n\n")

            f.write("类别统计:\n")
            f.write("-" * 60 + "\n")
            for category, count in stats.get('categoryStats', {}).items():
                f.write(f"  {category:30s}: {count:4d}\n")

            f.write("\n" + "=" * 60 + "\n")

        print(f"[OK] 统计报告已保存到: {output_path}")
        return True
    except Exception as e:
        print(f"[ERROR] 保存统计报告失败: {str(e)}")
        return False


def save_all_formats(jsonld_data, triples, output_dir="."):
    """
    保存所有格式的文件

    Args:
        jsonld_data: JSON-LD数据
        triples: 三元组列表
        output_dir: 输出目录

    Returns:
        bool: 是否全部保存成功
    """
    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 构建输出路径
    base_path = os.path.join(output_dir, "turing_knowledge_graph")
    csv_path = os.path.join(output_dir, "turing_triples.csv")
    stats_path = os.path.join(output_dir, "turing_kg_statistics.txt")

    print("\n" + "=" * 60)
    print("正在保存数据文件...")
    print("=" * 60)

    # 保存各种格式
    success = True

    # 1. JSON-LD (主文件)
    jsonld_path = base_path + ".json"
    success &= save_jsonld(jsonld_data, jsonld_path)

    # 2. CSV格式的三元组
    success &= save_triples_as_csv(triples, csv_path)

    # 3. 统计报告
    success &= save_statistics_report(jsonld_data.get("@metadata", {}), stats_path)

    print("\n" + "=" * 60)
    if success:
        print("[OK] 所有文件保存完成！")
    else:
        print("[WARNING] 部分文件保存失败")
    print("=" * 60)

    return success


if __name__ == "__main__":
    # 测试保存功能
    print("测试数据保存:")

    # 模拟数据
    test_data = {
        "@context": {"@vocab": "http://www.wikidata.org/entity/"},
        "@graph": [
            {
                "@id": "wd:Q7251",
                "@type": "wd:Q5",
                "rdfs:label": "Alan Turing",
                "name": "Alan Turing"
            }
        ],
        "@metadata": {
            "subject": "wd:Q7251",
            "subjectLabel": "Alan Turing",
            "totalTriples": 100,
            "uniqueProperties": 50,
            "categories": ["basic_info"],
            "categoryStats": {"basic_info": 100}
        }
    }

    test_triples = [
        {
            "subject": "wd:Q7251",
            "predicate": "wdt:P31",
            "predicateLabel": "instance of",
            "value": "wd:Q5",
            "valueLabel": "human",
            "category": "basic_info"
        }
    ]

    save_all_formats(test_data, test_triples)
