#!/usr/bin/env python3
"""Build enhanced knowledge graph HTML with sidebar entity list."""

import json, os
from collections import defaultdict
from pyvis.network import Network

# ── Load NER data ──────────────────────────────────────────────
with open('data/nlp_processed/all_ner_results.json', encoding='utf-8') as f:
    ner_results = json.load(f)

VALID_TYPES = {'PERSON', 'ORG', 'GPE', 'LOC', 'EVENT', 'WORK', 'FAC'}
TYPE_COLORS = {
    'PERSON': '#4169E1', 'ORG': '#2CA02C', 'GPE': '#FF7F0E',
    'EVENT': '#9467BD', 'LOC': '#FF6347', 'WORK': '#17BECF', 'FAC': '#8C564B',
}

def infer_predicate(t1, t2, sent_text):
    text = sent_text.lower()
    if t1 == 'PERSON' and t2 == 'ORG':
        if any(w in text for w in ['work', 'employ']): return 'workedAt', 0.8
        if any(w in text for w in ['study', 'graduat', 'PhD']): return 'studiedAt', 0.8
        return 'relatedTo', 0.5
    if t1 == 'ORG' and t2 == 'PERSON':
        if any(w in text for w in ['work', 'employ']): return 'employs', 0.8
        return 'relatedTo', 0.5
    if t1 == 'PERSON' and t2 in ('GPE', 'LOC'):
        if 'born' in text: return 'bornIn', 0.9
        if 'die' in text: return 'diedIn', 0.9
        return 'locatedIn', 0.6
    if t1 in ('GPE', 'LOC') and t2 == 'PERSON':
        return 'locationOf', 0.6
    if t1 == 'ORG' and t2 in ('GPE', 'LOC'):
        return 'locatedIn', 0.7
    if t1 == 'PERSON' and t2 == 'PERSON':
        if any(w in text for w in ['colleague', 'friend', 'collaborat']): return 'collaboratedWith', 0.7
        if any(w in text for w in ['advisor', 'supervis', 'mentor']): return 'supervisedBy', 0.8
        return 'relatedTo', 0.3
    return 'relatedTo', 0.3

triples = []
for doc in ner_results:
    for chunk in doc.get('chunks', []):
        for sent in chunk.get('sentences', []):
            sent_text = sent['text'].strip()
            if len(sent_text) < 10:
                continue
            sent_ents = []
            for ent in chunk.get('entities', []):
                es, ee = ent['start'], ent['end']
                if es >= sent['start_char'] and ee <= sent['end_char']:
                    name = ent['text'].strip()
                    etype = ent['label']
                    if len(name) > 1 and etype in VALID_TYPES:
                        sent_ents.append((name, etype))
            for i in range(len(sent_ents)):
                for j in range(i + 1, len(sent_ents)):
                    e1, t1 = sent_ents[i]
                    e2, t2 = sent_ents[j]
                    if e1 == e2:
                        continue
                    pred, conf = infer_predicate(t1, t2, sent_text)
                    triples.append((e1, t1, e2, t2, pred, conf, doc.get('title', ''), sent_text[:120]))

# Dedupe triples
seen = {}
for e1, t1, e2, t2, pred, conf, src, ctx in triples:
    k = (e1.lower(), e2.lower())
    if k not in seen or conf > seen[k][1]:
        seen[k] = ((e1, t1, e2, t2, pred, conf, src, ctx), conf)

unique_triples = sorted([v[0] for v in seen.values()], key=lambda x: -x[5])[:300]

# Build entity id map
entity_id_map = {}
id_counter = 0
for e1, t1, e2, t2, pred, conf, src, ctx in unique_triples:
    for name in [e1, e2]:
        if name not in entity_id_map:
            entity_id_map[name] = str(id_counter)
            id_counter += 1

# Build entity type lookup
entity_type_map = {}
for name, nid in entity_id_map.items():
    for e1, t1, e2, t2, *_ in unique_triples:
        if name == e1 and name not in entity_type_map:
            entity_type_map[name] = t1; break
        if name == e2 and name not in entity_type_map:
            entity_type_map[name] = t2; break

# ── Build pyvis network ─────────────────────────────────────────
net = Network(height='100vh', width='calc(100vw - 260px)', directed=True, cdn_resources='local', neighborhood_highlight=True)

for name, nid in entity_id_map.items():
    etype = entity_type_map.get(name, 'UNKNOWN')
    color = TYPE_COLORS.get(etype, '#999999')
    net.add_node(nid, label=name[:20], title=name, color=color, size=16, font={'size': 11})

for e1, t1, e2, t2, pred, conf, src, ctx in unique_triples:
    color = '#27AE60' if conf >= 0.7 else '#F39C12'
    width = 2 if conf >= 0.7 else 1
    tip = f'{pred} ({int(conf*100)}%)\nDoc: {src}\n"{ctx[:80]}..."'
    net.add_edge(entity_id_map[e1], entity_id_map[e2], title=tip, label=pred, color=color, width=width, font={'size': 9})

net.set_options('''
{"physics":{"forceAtlas2Based":{"gravitationalConstant":-100,"centralGravity":0.012,"springLength":80,"springConstant":0.08},"maxVelocity":50,"solver":"forceAtlas2Based","timestep":0.35,"stabilization":{"iterations":200,"fit":true}},"interaction":{"hover":true,"tooltipDelay":100,"navigationButtons":true,"keyboard":true}}
''')

html_content = net.generate_html()

# ── Inject sidebar ──────────────────────────────────────────────
entity_list_html = ''
entities_by_type = defaultdict(list)
for name, nid in entity_id_map.items():
    etype = entity_type_map.get(name, 'UNKNOWN')
    entities_by_type[etype].append(name)

for etype in ['PERSON', 'ORG', 'GPE', 'LOC', 'EVENT', 'WORK', 'FAC']:
    for name in sorted(entities_by_type.get(etype, [])):
        color = TYPE_COLORS.get(etype, '#999')
        entity_list_html += (
            f'<div class="entity-item" data-name="{name}" data-type="{etype}" onclick="focusNode(this)">'
            f'<div class="entity-dot" style="background:{color}"></div>'
            f'<div class="entity-name" title="{name}">{name}</div>'
            f'<div class="entity-type">{etype}</div>'
            f'</div>'
        )

legend_html = ''.join(
    f'<div class="legend-item"><div class="legend-dot" style="background:{TYPE_COLORS[e]}"></div>{e}</div>'
    for e in ['PERSON', 'ORG', 'GPE', 'LOC', 'EVENT', 'WORK', 'FAC'] if e in entities_by_type
)

sidebar_html = f'''
<div id="sidebar">
  <div id="sidebar-header">
    <h2>KNOWLEDGE GRAPH</h2>
    <p>Entity-Relationship Explorer</p>
  </div>
  <div id="search-box">
    <input type="text" id="search-input" placeholder="Search entities..." oninput="filterEntities(this.value)">
  </div>
  <div class="type-filter">
    <button class="filter-btn active" data-type="ALL" onclick="toggleFilter(this,'ALL')">ALL</button>
    <button class="filter-btn" data-type="PERSON" onclick="toggleFilter(this,'PERSON')">Person</button>
    <button class="filter-btn" data-type="ORG" onclick="toggleFilter(this,'ORG')">Org</button>
    <button class="filter-btn" data-type="GPE" onclick="toggleFilter(this,'GPE')">Place</button>
    <button class="filter-btn" data-type="EVENT" onclick="toggleFilter(this,'EVENT')">Event</button>
  </div>
  <div class="legend">{legend_html}</div>
  <div id="entity-list">{entity_list_html}</div>
  <div class="stats-bar">Nodes: <span>{len(entity_id_map)}</span> &nbsp;|&nbsp; Edges: <span>{len(unique_triples)}</span></div>
</div>
'''

css = '''
<style>
  *, *::before, *::after { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; height: 100%; overflow: hidden; }
  body { display: flex; font-family: 'Segoe UI', Arial, sans-serif; background: #1a1a2e; color: #eee; }
  #sidebar { width: 260px; min-width: 260px; background: #16213e; border-right: 1px solid #0f3460; display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
  #sidebar-header { padding: 14px 16px; background: #0f3460; border-bottom: 1px solid #1a4a7a; flex-shrink: 0; }
  #sidebar-header h2 { margin: 0 0 4px 0; font-size: 14px; color: #e94560; letter-spacing: 2px; font-weight: 600; }
  #sidebar-header p { margin: 0; font-size: 11px; color: #888; }
  #search-box { padding: 10px; border-bottom: 1px solid #0f3460; flex-shrink: 0; }
  #search-input { width: 100%; padding: 8px 10px; border: 1px solid #0f3460; border-radius: 6px; background: #1a1a2e; color: #eee; font-size: 13px; outline: none; }
  #search-input:focus { border-color: #e94560; }
  .type-filter { padding: 8px 10px; display: flex; gap: 5px; flex-wrap: wrap; border-bottom: 1px solid #0f3460; flex-shrink: 0; }
  .filter-btn { font-size: 11px; padding: 3px 9px; border-radius: 12px; border: 1px solid #0f3460; background: transparent; color: #888; cursor: pointer; transition: all 0.15s; }
  .filter-btn:hover { border-color: #e94560; color: #e94560; }
  .filter-btn.active { background: #e94560; border-color: #e94560; color: #fff; }
  .legend { padding: 8px 14px; display: flex; flex-wrap: wrap; gap: 10px; border-bottom: 1px solid #0f3460; flex-shrink: 0; }
  .legend-item { display: flex; align-items: center; gap: 5px; font-size: 11px; color: #aaa; }
  .legend-dot { width: 8px; height: 8px; border-radius: 50%; }
  #entity-list { flex: 1; overflow-y: auto; padding: 4px 0; }
  #entity-list::-webkit-scrollbar { width: 4px; }
  #entity-list::-webkit-scrollbar-thumb { background: #0f3460; border-radius: 2px; }
  .entity-item { padding: 6px 14px; cursor: pointer; border-left: 3px solid transparent; display: flex; align-items: center; gap: 8px; transition: background 0.12s, border-color 0.12s; }
  .entity-item:hover { background: #1a2a4e; border-left-color: #e94560; }
  .entity-item.selected { background: #1a2a4e; border-left-color: #e94560; }
  .entity-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
  .entity-name { font-size: 12px; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #ddd; }
  .entity-type { font-size: 9px; color: #888; padding: 1px 5px; border-radius: 3px; background: #0f3460; flex-shrink: 0; }
  .stats-bar { padding: 8px 14px; font-size: 11px; color: #555; border-top: 1px solid #0f3460; background: #0f3460; flex-shrink: 0; }
  .stats-bar span { color: #e94560; font-weight: bold; }
  /* Graph wrapper: fills remaining space */
  #graph-wrapper { flex: 1; height: 100vh; overflow: hidden; display: flex; flex-direction: column; }
  /* Override pyvis fixed-height container — force full height */
  #graph-wrapper .vis { height: 100vh !important; width: 100% !important; }
  #graph-wrapper .vis > div:first-child { height: 100vh !important; width: 100% !important; }
</style>
'''

js = f'''
<script>
var entityIdMap = {json.dumps(entity_id_map)};
var activeFilter = 'ALL';

function focusNode(el) {{
  document.querySelectorAll('.entity-item.selected').forEach(function(i) {{ i.classList.remove('selected'); }});
  el.classList.add('selected');
  var name = el.dataset.name;
  var nodeId = entityIdMap[name];
  if (nodeId && window.network) {{
    try {{
      network.focus(nodeId, {{scale: 1.8, animation: {{duration: 600, easingFunction: 'easeInOutQuad'}}}});
      network.selectNodes([nodeId]);
    }} catch(e) {{}}
  }}
}}

function filterEntities(query) {{
  query = query.toLowerCase();
  document.querySelectorAll('.entity-item').forEach(function(el) {{
    var name = el.dataset.name.toLowerCase();
    var matchQuery = name.includes(query);
    var matchType = activeFilter === 'ALL' || el.dataset.type === activeFilter;
    el.style.display = (matchQuery && matchType) ? '' : 'none';
  }});
}}

function toggleFilter(btn, type) {{
  document.querySelectorAll('.filter-btn').forEach(function(b) {{ b.classList.remove('active'); }});
  btn.classList.add('active');
  activeFilter = type;
  filterEntities(document.getElementById('search-input').value);
}}

window.addEventListener('DOMContentLoaded', function() {{
  if (window.network) {{
    network.on('click', function(params) {{
      if (params.nodes.length > 0) {{
        document.querySelectorAll('.entity-item.selected').forEach(function(i) {{ i.classList.remove('selected'); }});
        var nid = params.nodes[0];
        for (var name in entityIdMap) {{
          if (entityIdMap[name] === nid) {{
            var el = document.querySelector('.entity-item[data-name="' + name + '"]');
            if (el) el.classList.add('selected');
            break;
          }}
        }}
      }}
    }});
  }}
}});
</script>
'''

# Insert sidebar CSS at start of <head>
head_end = html_content.find('</head>')
if head_end == -1:
    print('Could not find </head>'); exit(1)
html_modified = html_content[:head_end] + '\n' + css + '\n' + html_content[head_end:]

# Insert sidebar + graph-container at start of <body>
body_match = html_modified.find('<body>')
body_content_start = body_match + len('<body>')
html_modified = (
    html_modified[:body_content_start]
    + '\n' + sidebar_html + '\n<div id="graph-wrapper">\n'
    + html_modified[body_content_start:]
)

# Close graph-container before </body>
body_end = html_modified.rfind('</body>')
html_modified = html_modified[:body_end] + '\n</div>\n' + js + '\n</body>'

# Expose network globally
html_modified = html_modified.replace(
    'var network = new vis.Network(',
    'window.network = new vis.Network('
)

with open('knowledge_graph.html', 'w', encoding='utf-8') as f:
    f.write(html_modified)

size = os.path.getsize('knowledge_graph.html') // 1024
print(f'Done! knowledge_graph.html ({size} KB)')
print(f'Entities (nodes): {len(entity_id_map)} | Relationships (edges): {len(unique_triples)}')
