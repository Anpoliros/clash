//! 从最新代理图规划 Selector 切换路径，避免使用订阅刷新前的组成员缓存。
//! 修改时间：2026-12-06 00:30:00 +08:00

use super::models::ProxyItem;
use anyhow::{bail, Result};
use std::collections::{HashMap, HashSet, VecDeque};

pub fn plan(
    proxies: &HashMap<String, ProxyItem>,
    root: &str,
    node: &str,
) -> Result<Vec<(String, String)>> {
    let mut queue = VecDeque::from([(root.to_string(), Vec::new())]);
    let mut visited = HashSet::new();
    while let Some((name, path)) = queue.pop_front() {
        if !visited.insert(name.clone()) {
            continue;
        }
        let Some(group) = proxies.get(&name) else {
            continue;
        };
        if group.kind != "Selector" {
            continue;
        }
        if group.all.iter().any(|member| member == node) {
            let mut result = path;
            result.push((name, node.to_string()));
            result.reverse();
            return Ok(result);
        }
        let mut children = group.all.clone();
        children.sort_by_key(|child| (child != "全部节点", child.clone()));
        for child in children {
            if proxies
                .get(&child)
                .is_some_and(|item| item.kind == "Selector")
            {
                let mut next = path.clone();
                next.push((name.clone(), child.clone()));
                queue.push_back((child, next));
            }
        }
    }
    bail!("节点不在当前可用的手动选择路径中：{root} -> {node}；请刷新订阅后重试")
}

#[cfg(test)]
mod tests {
    use super::*;
    fn group(kind: &str, members: &[&str]) -> ProxyItem {
        ProxyItem {
            kind: kind.into(),
            all: members.iter().map(|s| (*s).into()).collect(),
            ..ProxyItem::default()
        }
    }
    #[test]
    fn follows_current_membership_and_never_selects_an_unrelated_cached_group() {
        let proxies = HashMap::from([
            ("root".into(), group("Selector", &["auto", "new-manual"])),
            ("auto".into(), group("URLTest", &["node"])),
            ("new-manual".into(), group("Selector", &["node"])),
            ("全部节点".into(), group("Selector", &["old-node"])),
        ]);
        assert_eq!(
            plan(&proxies, "root", "node").unwrap(),
            vec![
                ("new-manual".into(), "node".into()),
                ("root".into(), "new-manual".into())
            ]
        );
        assert!(plan(&proxies, "root", "old-node").is_err());
    }
    #[test]
    fn rejects_auto_only_paths_and_handles_selector_cycles() {
        let proxies = HashMap::from([
            ("root".into(), group("Selector", &["loop", "auto"])),
            ("loop".into(), group("Selector", &["root"])),
            ("auto".into(), group("URLTest", &["node"])),
        ]);
        assert!(plan(&proxies, "root", "node").is_err());
    }
}
