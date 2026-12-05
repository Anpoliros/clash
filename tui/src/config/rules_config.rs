//! .rules 分组是规则来源；按 priority 降序、名字升序翻译到 mihomo rules。
//! 修改时间：2026-12-06 02:00:00 +08:00
use super::rules_text;
use anyhow::{bail, Context, Result};
use serde_yaml::Value;
use std::{
    fs,
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};
#[derive(Clone, Debug, Default)]
pub struct RulesConfig {
    pub groups: Vec<RuleGroup>,
}
#[derive(Clone, Debug)]
pub struct RuleGroup {
    pub name: String,
    pub target: String,
    pub priority: u32,
    pub active: bool,
    pub expanded: bool,
    pub path: PathBuf,
    pub rules: Vec<String>,
}
pub fn sort(groups: &mut [RuleGroup]) {
    groups.sort_by(|a, b| b.priority.cmp(&a.priority).then(a.name.cmp(&b.name)));
}
pub fn load(_config: &Path, work: &Path) -> Result<RulesConfig> {
    let mut groups = Vec::new();
    let dir = work.join("rules");
    if dir.exists() {
        for entry in fs::read_dir(dir)? {
            let path = entry?.path();
            if path.extension().and_then(|s| s.to_str()) != Some("rules") {
                continue;
            }
            let name = path.file_stem().unwrap().to_string_lossy().to_string();
            let (priority, active, rules) = rules_text::read(&path)?;
            groups.push(RuleGroup {
                name,
                target: "mixed".into(),
                priority,
                active,
                expanded: false,
                path,
                rules,
            });
        }
    }
    sort(&mut groups);
    Ok(RulesConfig { groups })
}
pub fn save(config: &Path, _work: &Path, state: &RulesConfig, backup: bool) -> Result<()> {
    let mut doc: Value = serde_yaml::from_str(&fs::read_to_string(config)?)?;
    let mut groups = state.groups.clone();
    sort(&mut groups);
    let root = doc.as_mapping_mut().context("配置必须为对象")?;
    let proxy = root
        .get(Value::from("proxy-groups"))
        .and_then(Value::as_sequence)
        .and_then(|groups| {
            groups.iter().find_map(|g| {
                let name = g.get("name")?.as_str()?;
                (name == "节点选择" || name == "Proxy").then(|| name.to_string())
            })
        })
        .unwrap_or_else(|| "PROXY".into());
    // 未命中的流量始终进入代理出口，包括没有任何启用规则时。
    let fallback = format!("MATCH,{proxy}");
    root.insert(Value::from("mode"), Value::from("rule"));
    let mut compiled = Vec::new();
    for group in &groups {
        for (index, line) in group.rules.iter().enumerate() {
            let rule = rules_text::compile(line, &proxy)
                .with_context(|| format!("{}:{}", group.path.display(), index + 1))?;
            if group.active {
                compiled.push(Value::from(rule));
            }
        }
    }
    compiled.push(Value::from(fallback));
    root.insert(Value::from("rules"), Value::Sequence(compiled));
    let output = serde_yaml::to_string(&doc)?;
    // 先校验整个生成配置，失败时不修改源文件或运行配置。
    let candidate = config.with_extension("rules-check.yaml");
    fs::write(&candidate, &output)?;
    let kernel = [
        "mihomo-darwin-arm64",
        "mihomo-darwin-amd64",
        "mihomo-linux-amd64-v1",
        "mihomo-linux-arm64",
    ]
    .iter()
    .map(|name| _work.join(name))
    .find(|p| p.is_file());
    if let Some(kernel) = kernel {
        let result = std::process::Command::new(kernel)
            .args(["-t", "-d"])
            .arg(_work)
            .arg("-f")
            .arg(&candidate)
            .output();
        fs::remove_file(&candidate)?;
        let result = result?;
        if !result.status.success() {
            bail!(
                "内核配置校验失败：{}",
                String::from_utf8_lossy(&result.stderr)
            );
        }
    } else {
        fs::remove_file(&candidate)?;
    }
    if backup {
        fs::copy(
            config,
            config.with_extension(format!("yaml.bak.{}", timestamp())),
        )?;
    }
    for group in &groups {
        fs::create_dir_all(group.path.parent().unwrap())?;
        // 保留普通注释，规范化 metadata；规则的显示顺序就是执行顺序。
        let comments = fs::read_to_string(&group.path)
            .unwrap_or_default()
            .lines()
            .filter(|l| {
                l.trim().starts_with('#')
                    && !l.trim().starts_with("# priority:")
                    && !l.trim().starts_with("# enabled:")
            })
            .map(|s| format!("{s}\n"))
            .collect::<String>();
        fs::write(
            &group.path,
            format!(
                "# priority: {}\n# enabled: {}\n{}{}\n",
                group.priority,
                group.active,
                comments,
                group.rules.join("\n")
            ),
        )?;
    }
    let pending = config.with_extension("rules-pending.yaml");
    fs::write(&pending, output)?;
    fs::rename(pending, config)?;
    Ok(())
}
pub fn create_group(work: &Path, name: &str) -> Result<RuleGroup> {
    validate_group_name(name)?;
    Ok(RuleGroup {
        name: name.into(),
        target: "mixed".into(),
        priority: 0,
        active: true,
        expanded: false,
        path: work.join("rules").join(format!("{name}.rules")),
        rules: vec![],
    })
}
pub fn validate_group_name(name: &str) -> Result<()> {
    if name.is_empty()
        || !name
            .chars()
            .all(|c| c.is_alphanumeric() || matches!(c, '-' | '_' | '.'))
        || name == "."
        || name == ".."
    {
        bail!("非法分组名");
    }
    Ok(())
}
pub fn backup_rule_file(group: &RuleGroup) -> Result<()> {
    if group.path.exists() {
        fs::rename(
            &group.path,
            group
                .path
                .with_extension(format!("rules.bak.{}", timestamp())),
        )?;
    }
    Ok(())
}
fn timestamp() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn ordering_persistence_compilation_and_empty_fallback() {
        let work = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join(format!("../shell/tests/rules-{}", std::process::id()));
        fs::create_dir_all(work.join("rules")).unwrap();
        let config = work.join("config.yaml");
        fs::write(&config,"mode: direct\nproxy-groups:\n  - name: Proxy\n    type: select\n    proxies: [DIRECT]\nrules: [MATCH,DIRECT]\n").unwrap();
        fs::write(
            work.join("rules/z.rules"),
            "# priority: 100\nx DOMAIN PROXY\ny DOMAIN DIRECT\n",
        )
        .unwrap();
        fs::write(
            work.join("rules/a.rules"),
            "# priority: 100\na DOMAIN DIRECT\n",
        )
        .unwrap();
        fs::write(work.join("rules/base.rules"), "b DOMAIN PROXY\n").unwrap();
        let mut state = load(&config, &work).unwrap();
        assert_eq!(
            state
                .groups
                .iter()
                .map(|g| g.name.as_str())
                .collect::<Vec<_>>(),
            ["a", "z", "base"]
        );
        save(&config, &work, &state, false).unwrap();
        let doc: Value = serde_yaml::from_str(&fs::read_to_string(&config).unwrap()).unwrap();
        assert_eq!(doc["rules"][0].as_str(), Some("DOMAIN,a,DIRECT"));
        assert_eq!(doc["rules"][1].as_str(), Some("DOMAIN,x,Proxy"));
        state.groups[0].priority = 200;
        save(&config, &work, &state, false).unwrap();
        assert_eq!(load(&config, &work).unwrap().groups[0].priority, 200);
        for group in &mut state.groups {
            group.active = false;
        }
        for state in [state, RulesConfig::default()] {
            save(&config, &work, &state, false).unwrap();
            let doc: Value = serde_yaml::from_str(&fs::read_to_string(&config).unwrap()).unwrap();
            assert_eq!(doc["mode"].as_str(), Some("rule"));
            assert_eq!(doc["rules"].as_sequence().unwrap().len(), 1);
            assert_eq!(doc["rules"][0].as_str(), Some("MATCH,Proxy"));
        }
        let before = fs::read_to_string(&config).unwrap();
        let mut bad = create_group(&work, "bad").unwrap();
        bad.rules = vec!["broken".into()];
        assert!(save(&config, &work, &RulesConfig { groups: vec![bad] }, false).is_err());
        assert_eq!(fs::read_to_string(&config).unwrap(), before);
        fs::remove_dir_all(work).unwrap();
    }
}
