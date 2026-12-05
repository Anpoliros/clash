#!/usr/bin/env python3
"""将已导出的 Shadowrocket 规则整理为 base/my × proxy/direct 四组。

four_groups(rules, boundary='126.net') 返回 rules、rule-providers、files。
个人代理先于个人直连，基础代理保留较具体的早期直连例外。
修改时间：2026-12-06 00:30:00 +08:00
"""


def domain_overlap(direct: list[str], proxy: list[str]) -> bool:
    """查找域名规则中显式重叠的直连例外。"""
    dt, dv = direct[:2]
    pt, pv = proxy[:2]
    if dt not in {'DOMAIN', 'DOMAIN-SUFFIX'}:
        return False
    if pt == 'DOMAIN':
        return pv == dv or dt == 'DOMAIN-SUFFIX' and pv.endswith('.' + dv)
    if pt == 'DOMAIN-SUFFIX':
        return dv == pv or dv.endswith('.' + pv) or dt == 'DOMAIN-SUFFIX' and pv.endswith('.' + dv)
    return pt == 'DOMAIN-KEYWORD' and pv in dv


def four_groups(rules: list[str], boundary: str = '126.net') -> dict:
    start = next((i for i, r in enumerate(rules) if r.split(',')[:2] == ['DOMAIN-SUFFIX', boundary]), None)
    if start is None or not rules[-1].startswith('MATCH,'):
        raise ValueError('未找到基础规则边界或末尾 MATCH')
    names = ['my-proxy', 'my-direct', 'base-proxy', 'base-direct']
    files = {name + '.yaml': {'payload': []} for name in names}
    targets = {}
    earlier_direct = []
    exclusions = 0
    for index, rule in enumerate(rules[:-1]):
        parts = rule.split(',')
        if len(parts) not in (3, 4) or parts[0] in {'AND', 'OR', 'NOT', 'RULE-SET'}:
            raise ValueError('四组整理仅接受导出的普通规则')
        kind, value, target = parts[:3]
        direct = target == 'DIRECT'
        name = ('my' if index < start else 'base') + ('-direct' if direct else '-proxy')
        if name in targets and targets[name] != target:
            raise ValueError(f"分组 {name} 包含不同策略，不能合并")
        targets[name] = target
        predicate = ','.join(parts[:2] + parts[3:])
        if index >= start:
            if direct:
                earlier_direct.append(parts)
            else:
                exceptions = list(dict.fromkeys(','.join(d[:2]) for d in earlier_direct if domain_overlap(d, parts)))
                if exceptions:
                    # NOT 使用原来的直连条件；绕过例外后由 base-direct 处理。
                    conditions = [f'({predicate})'] + [f'(NOT,(({entry})))' for entry in exceptions]
                    predicate = 'AND,(' + ','.join(conditions) + ')'
                    exclusions += len(exceptions)
        files[name + '.yaml']['payload'].append(predicate)
    providers = {name: dict(type='file', path=f'./rules/{name}.yaml', behavior='classical', format='yaml') for name in names}
    refs = [f'RULE-SET,{name},{targets.get(name, "DIRECT" if name.endswith("direct") else "节点选择")}' for name in names]
    return {'rules': refs + [rules[-1]], 'rule-providers': providers, 'files': files, 'exception_count': exclusions}
