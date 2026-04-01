"""
数据验证模块
验证生成的知识图谱数据的完整性和质量
"""

import json
import os


def verify_json_file(filepath):
    """
    验证JSON-LD文件

    Args:
        filepath: 文件路径

    Returns:
        dict: 验证结果和统计信息
    """
    print(f"\n验证文件: {filepath}")
    print("-" * 60)

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 检查基本结构
        checks = {
            "has_context": "@context" in data,
            "has_graph": "@graph" in data,
            "has_metadata": "@metadata" in data,
            "is_jsonld": isinstance(data, dict)
        }

        print("[OK] 文件加载成功")
        print(f"  文件大小: {os.path.getsize(filepath) / 1024:.2f} KB")

        # 检查GRAPH
        if checks["has_graph"]:
            graph = data["@graph"]
            print(f"\n[GRAPH] 图结构统计:")
            print(f"  总节点数: {len(graph)}")

            # 统计节点类型
            node_types = {}
            for node in graph:
                node_type = node.get("@type", "Unknown")
                if isinstance(node_type, list):
                    for t in node_type:
                        node_types[t] = node_types.get(t, 0) + 1
                else:
                    node_types[node_type] = node_types.get(node_type, 0) + 1

            print(f"  节点类型数: {len(node_types)}")
            print("  主要类型:")
            for nt, count in sorted(node_types.items(), key=lambda x: x[1], reverse=True)[:5]:
                print(f"    {nt}: {count}")

            # 查找主体节点
            subject_nodes = [n for n in graph if n.get("@id") == data.get("@metadata", {}).get("subject")]
            if subject_nodes:
                subject = subject_nodes[0]
                print(f"\n[SUBJECT] 主体节点:")
                print(f"  ID: {subject.get('@id')}")
                print(f"  类型: {subject.get('@type')}")
                print(f"  标签: {subject.get('rdfs:label') or subject.get('name')}")
                print(f"  属性数: {len(subject) - 2}")  # 减去@id和@type

        # 检查元数据
        if checks["has_metadata"]:
            metadata = data["@metadata"]
            print(f"\n[METADATA] 元数据统计:")
            print(f"  三元组总数: {metadata.get('totalTriples', 0)}")
            print(f"  唯一属性数: {metadata.get('uniqueProperties', 0)}")
            print(f"  类别数: {len(metadata.get('categories', []))}")
            print(f"  类别分布:")
            for cat, count in metadata.get('categoryStats', {}).items():
                print(f"    {cat}: {count}")

        # 检查上下文
        if checks["has_context"]:
            context = data["@context"]
            print(f"\n[CONTEXT] JSON-LD上下文:")
            print(f"  预设词汇数: {len(context)}")
            if "wd" in context:
                print(f"  Wikidata URI: {context['wd']}")

        # 所有检查结果
        print("\n[CHECK] 验证检查:")
        all_passed = True
        for check, passed in checks.items():
            status = "[OK]" if passed else "[FAIL]"
            print(f"  {status} {check}")
            if not passed:
                all_passed = False

        return {
            "valid": all_passed,
            "checks": checks,
            "stats": {
                "file_size_kb": os.path.getsize(filepath) / 1024,
                "total_nodes": len(graph) if "has_graph" in checks and checks["has_graph"] else 0,
                "triples": metadata.get("totalTriples", 0) if "has_metadata" in checks and checks["has_metadata"] else 0
            }
        }

    except FileNotFoundError:
        print(f"[ERROR] 文件不存在: {filepath}")
        return {"valid": False, "error": "file_not_found"}
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON解析失败: {str(e)}")
        return {"valid": False, "error": "invalid_json"}
    except Exception as e:
        print(f"[ERROR] 验证失败: {str(e)}")
        return {"valid": False, "error": str(e)}


def verify_csv_file(filepath):
    """
    验证CSV三元组文件

    Args:
        filepath: 文件路径

    Returns:
        dict: 验证结果
    """
    print(f"\n验证文件: {filepath}")
    print("-" * 60)

    try:
        import csv

        with open(filepath, 'r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        print("[OK] CSV文件加载成功")
        print(f"  文件大小: {os.path.getsize(filepath) / 1024:.2f} KB")
        print(f"  三元组数量: {len(rows)}")
        print(f"  列数: {len(reader.fieldnames)}")
        print(f"  列名: {', '.join(reader.fieldnames)}")

        # 统计category分布
        categories = {}
        for row in rows:
            cat = row.get('category', 'unknown')
            categories[cat] = categories.get(cat, 0) + 1

        print(f"\n[STAT] 类别分布:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"  {cat}: {count}")

        return {
            "valid": True,
            "stats": {
                "file_size_kb": os.path.getsize(filepath) / 1024,
                "triples": len(rows),
                "categories": categories
            }
        }

    except FileNotFoundError:
        print(f"[ERROR] 文件不存在: {filepath}")
        return {"valid": False, "error": "file_not_found"}
    except Exception as e:
        print(f"[ERROR] 验证失败: {str(e)}")
        return {"valid": False, "error": str(e)}


def verify_all_files(base_path="."):
    """
    验证所有生成的文件

    Args:
        base_path: 基础目录路径

    Returns:
        dict: 所有文件的验证结果
    """
    print("\n" + "=" * 70)
    print("  知识图谱数据验证")
    print("=" * 70)

    files_to_check = [
        ("turing_knowledge_graph.json", "json-ld"),
        ("turing_triples.csv", "csv"),
        ("turing_kg_statistics.txt", "text"),
        ("turing_knowledge_graph_simple.json", "json"),
        ("turing_entities.json", "json")
    ]

    results = {}

    for filename, file_type in files_to_check:
        filepath = os.path.join(base_path, filename)

        if not os.path.exists(filepath):
            print(f"\n[WARNING] 文件不存在，跳过: {filename}")
            continue

        if file_type == "json-ld":
            result = verify_json_file(filepath)
        elif file_type == "csv":
            result = verify_csv_file(filepath)
        elif file_type == "text":
            # 检查统计报告
            print(f"\n验证文件: {filepath}")
            print("-" * 60)
            print(f"[OK] 文件存在")
            print(f"  文件大小: {os.path.getsize(filepath) / 1024:.2f} KB")
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                    lines = content.split('\n')
                    print(f"  行数: {len(lines)}")
                result = {"valid": True}
            except Exception as e:
                print(f"[ERROR] 读取失败: {str(e)}")
                result = {"valid": False, "error": str(e)}
        else:
            # 普通JSON文件
            print(f"\n验证文件: {filepath}")
            print("-" * 60)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                print(f"[OK] 文件有效")
                print(f"  文件大小: {os.path.getsize(filepath) / 1024:.2f} KB")
                if isinstance(data, dict):
                    print(f"  键: {list(data.keys())}")
                result = {"valid": True}
            except Exception as e:
                print(f"[ERROR] 验证失败: {str(e)}")
                result = {"valid": False, "error": str(e)}

        results[filename] = result

    # 总结
    print("\n" + "=" * 70)
    print("  验证总结")
    print("=" * 70)
    valid_count = sum(1 for r in results.values() if r.get("valid", False))
    total_count = len(results)
    print(f"\n通过验证: {valid_count}/{total_count} 文件")

    for filename, result in results.items():
        status = "[OK]" if result.get("valid", False) else "[FAIL]"
        print(f"  {status} {filename}")

    print("\n" + "=" * 70 + "\n")

    return results


if __name__ == "__main__":
    verify_all_files()
