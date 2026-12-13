from collections import defaultdict
import networkx as nx

def build_graph(tables):
    graph=nx.MultiGraph(); joins=nx.Graph(); lookup={t.table_id:i for i,t in enumerate(tables)}
    graph.add_nodes_from(range(len(tables))); joins.add_nodes_from(range(len(tables)))
    groups=defaultdict(list)
    for i,t in enumerate(tables):
        for fk in t.foreign_keys:
            if fk.get('table') not in lookup:continue
            j=lookup[fk['table']];target=tables[j]
            source_columns=fk.get('columns',[fk.get('column')])
            target_columns=fk.get('reference_columns',[fk.get('reference_column')])
            source_map={c.physical_column_name:c for c in t.columns}
            target_map={c.physical_column_name:c for c in target.columns}
            if len(source_columns)!=len(target_columns) or not source_columns:continue
            if not all(c in source_map for c in source_columns) or not all(c in target_map for c in target_columns):continue
            if any(source_map[a].data_type.upper()!=target_map[b].data_type.upper() for a,b in zip(source_columns,target_columns)):continue
            # A subset of a composite PK is not unique. Legacy scalar FKs remain valid.
            unique=set(target.primary_keys) or {c.physical_column_name for c in target.columns if c.is_primary_key}
            if set(target_columns)!=unique:continue
            cardinality=fk.get('cardinality','many_to_one')
            if cardinality not in ['many_to_one','one_to_one']:continue
            graph.add_edge(i,j,kind='fk',weight=1.,confidence=fk.get('confidence',1))
            joins.add_edge(i,j,**{**fk,'cardinality':cardinality,'validated':True})
        for tid in t.upstream_tables:
            if tid in lookup:graph.add_edge(i,lookup[tid],kind='lineage',weight=.6,confidence=.7)
        groups[t.table_family].append(i)
    # Sparse stars avoid quadratic edge growth for large same-family groups.
    for ids in groups.values():
        for j in ids[1:]:graph.add_edge(ids[0],j,kind='family',weight=.2,confidence=.3)
    return graph,joins

def expand(ids,intent,tables,join_graph,allowed,depth=1,limit=8):
    needed=set(intent.entity);out=list(ids);extra=[];allowed=set(allowed)
    if not needed or depth==0:return out,extra
    for seed in ids:
        for j,d in nx.single_source_shortest_path_length(join_graph,seed,cutoff=depth).items():
            if j in out or j not in allowed or len(extra)>=limit:continue
            if any(any(e in c.semantic_type for c in tables[j].columns) for e in needed):
                path=nx.shortest_path(join_graph,seed,j)
                if all(x in allowed for x in path):
                    additions=[x for x in path if x not in out]
                    if len(extra)+len(additions)<=limit:
                        out.extend(additions);extra.extend(additions)
    return out,extra
