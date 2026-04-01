"""
Wikidata数据获取模块
使用SPARQLWrapper查询Wikidata端点，获取Alan Turing的实体关系数据
"""

import time
from SPARQLWrapper import SPARQLWrapper, JSON
from sparql_queries import get_all_queries, WIKIDATA_SPARQL_ENDPOINT, ALAN_TURING_QID


def query_sparql(sparql_query, max_retries=3, delay=5):
    """
    执行单个SPARQL查询并返回结果（带重试机制）

    Args:
        sparql_query: SPARQL查询字符串
        max_retries: 最大重试次数
        delay: 基础延迟时间（秒）

    Returns:
        查询结果字典列表，每个字典包含property, propertyLabel, value, valueLabel
    """
    from time import sleep
    sparql = SPARQLWrapper(WIKIDATA_SPARQL_ENDPOINT)
    sparql.setQuery(sparql_query)
    sparql.setReturnFormat(JSON)

    for attempt in range(max_retries):
        try:
            results = sparql.query().convert()
            bindings = results["results"]["bindings"]

            # 转换为更易处理的格式
            formatted_results = []
            for binding in bindings:
                # 提取property的P编号
                property_uri = binding.get("property", {}).get("value", "")
                property_id = property_uri.split("/")[-1] if property_uri else ""

                # 提取value：可能是实体(QID)或字面量
                value_uri = binding.get("value", {}).get("value", "")
                value_id = value_uri
                if "/entity/" in value_uri:
                    value_id = value_uri.split("/entity/")[-1]
                elif value_uri.startswith("http"):
                    value_id = value_uri

                formatted_results.append({
                    "subject": f"wd:{ALAN_TURING_QID}",
                    "predicate": property_id,
                    "predicateLabel": binding.get("propertyLabel", {}).get("value", ""),
                    "object": value_id,
                    "objectLabel": binding.get("valueLabel", {}).get("value", ""),
                    "category": ""  # 稍后在fetch_all_turing_data中填充
                })

            return formatted_results
        except Exception as e:
            error_msg = str(e)
            if "429" in error_msg or "Too Many Requests" in error_msg:
                if attempt < max_retries - 1:
                    wait_time = delay * (attempt + 1)
                    print(f"  遇到速率限制，等待 {wait_time} 秒后重试...")
                    sleep(wait_time)
                    continue
                else:
                    print(f"  达到最大重试次数，跳过此查询")
            else:
                print(f"查询失败: {error_msg}")
            return []


def fetch_all_turing_data():
    """
    获取图灵的所有多维数据

    Returns:
        dict: 包含所有三元组和元数据的字典
    """
    all_triples = []
    category_stats = {}

    print(f"开始查询Alan Turing (QID: {ALAN_TURING_QID}) 的数据...")
    print("=" * 60)

    # 执行所有查询
    queries = get_all_queries()

    for category, query in queries:
        print(f"\n正在查询: {category}...")
        results = query_sparql(query)

        # 添加类别标记
        for result in results:
            result["category"] = category

        all_triples.extend(results)
        category_stats[category] = len(results)

        print(f"  找到 {len(results)} 个三元组")

        # 添加延迟，避免请求过快被限制（最后一个查询除外）
        if category != queries[-1][0]:
            delay_time = 3  # 增加到3秒
            print(f"  等待 {delay_time} 秒...")
            time.sleep(delay_time)

    print("\n" + "=" * 60)
    print(f"查询完成！总计获取 {len(all_triples)} 个三元组")
    print("\n各类别统计:")
    for category, count in category_stats.items():
        print(f"  {category}: {count}")

    return {
        "subject": f"wd:{ALAN_TURING_QID}",
        "subjectLabel": "Alan Turing",
        "total_triples": len(all_triples),
        "category_stats": category_stats,
        "triples": all_triples
    }


def fetch_specific_query(query_name):
    """
    执行特定的查询

    Args:
        query_name: 查询名称（如 'basic_info', 'academic_achievements' 等）

    Returns:
        查询结果列表
    """
    queries = dict(get_all_queries())
    if query_name not in queries:
        print(f"错误: 查询 '{query_name}' 不存在")
        print(f"可用查询: {list(queries.keys())}")
        return []

    query = queries[query_name]
    print(f"执行查询: {query_name}")
    results = query_sparql(query)

    print(f"找到 {len(results)} 个结果")
    return results


if __name__ == "__main__":
    # 测试单个查询
    print("测试基本查询:")
    basic_info = fetch_specific_query("basic_info")
    for triple in basic_info[:5]:
        print(f"  {triple['property']} ({triple['propertyLabel']}) -> {triple['value']} ({triple['valueLabel']})")

    print("\n" + "="*60)

    # 测试完整查询
    data = fetch_all_turing_data()
