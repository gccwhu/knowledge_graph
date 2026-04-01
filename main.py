"""
图灵知识图谱构建主程序
协调所有模块，完成数据获取、转换和保存
"""

import sys
from fetch_turing_data import fetch_all_turing_data
from data_converter import convert_to_jsonld, convert_to_simple_json, extract_unique_entities
from save_data import save_all_formats


def main():
    """
    主执行流程
    """
    print("\n" + "=" * 70)
    print("  图灵知识图谱构建工具")
    print("  Alan Turing Knowledge Graph Builder")
    print("=" * 70 + "\n")

    try:
        # 阶段1: 获取原始数据
        print("[阶段 1/3] 从Wikidata获取数据...\n")
        raw_data = fetch_all_turing_data()

        if raw_data["total_triples"] == 0:
            print("\n⚠ 警告: 未获取到任何三元组数据！")
            print("请检查网络连接或SPARQL查询是否正确。")
            return 1

        # 阶段2: 数据转换
        print("\n" + "=" * 70)
        print("[阶段 2/3] 转换数据格式...\n")

        # 转换为JSON-LD
        jsonld_data = convert_to_jsonld(raw_data)
        print("[OK] JSON-LD转换完成")
        print(f"  图节点数: {len(jsonld_data['@graph'])}")
        print(f"  主体: {jsonld_data['@metadata']['subjectLabel']}")
        print(f"  总三元组: {jsonld_data['@metadata']['totalTriples']}")
        print(f"  唯一属性: {jsonld_data['@metadata']['uniqueProperties']}")

        # 转换为简化JSON
        simple_json = convert_to_simple_json(raw_data)
        print("[OK] 简化JSON转换完成")

        # 提取唯一实体
        entities = extract_unique_entities(raw_data["triples"])
        print(f"[OK] 提取到 {len(entities)} 个唯一实体")

        # 阶段3: 保存数据
        print("\n" + "=" * 70)
        print("[阶段 3/3] 保存数据文件...\n")

        # 保存所有格式
        success = save_all_formats(jsonld_data, raw_data["triples"])

        # 额外保存简化JSON
        try:
            import os
            simple_json_path = os.path.join(".", "turing_knowledge_graph_simple.json")
            with open(simple_json_path, 'w', encoding='utf-8') as f:
                import json
                json.dump(simple_json, f, ensure_ascii=False, indent=2)
            print("[OK] 简化JSON已保存到: turing_knowledge_graph_simple.json")
        except Exception as e:
            print(f"[ERROR] 保存简化JSON失败: {str(e)}")

        # 保存实体列表
        try:
            entities_path = os.path.join(".", "turing_entities.json")
            with open(entities_path, 'w', encoding='utf-8') as f:
                json.dump(entities, f, ensure_ascii=False, indent=2, sort_keys=True)
            print("[OK] 实体列表已保存到: turing_entities.json")
        except Exception as e:
            print(f"[ERROR] 保存实体列表失败: {str(e)}")

        # 完成总结
        print("\n" + "=" * 70)
        print("  构建完成！")
        print("=" * 70)
        print("\n生成的文件:")
        print("  - turing_knowledge_graph.json        (JSON-LD格式，主文件)")
        print("  - turing_knowledge_graph_simple.json (简化JSON，按属性分组)")
        print("  - turing_triples.csv                 (三元组CSV格式)")
        print("  - turing_entities.json               (唯一实体列表)")
        print("  - turing_kg_statistics.txt           (统计报告)")
        print("\n可以进一步处理这些数据进行:")
        print("  - 知识图谱可视化（使用Gephi、Cytoscape等工具）")
        print("  - 导入图数据库（Neo4j、GraphDB等）")
        print("  - 进一步的SPARQL查询和分析")
        print("\n" + "=" * 70 + "\n")

        return 0 if success else 1

    except KeyboardInterrupt:
        print("\n[WARNING] 程序被用户中断")
        return 130
    except Exception as e:
        print(f"\n[ERROR] 程序执行失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
